import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .catalog import Catalog, CatalogUnavailable
from .claims import ClaimRequest, ClaimResult, check_claim
from .database import DatabaseConfigurationError, open_catalog_database
from .ocr import DEFAULT_MODEL, OcrError, extract_label, prepare_image, read_image_upload
from .open_food_facts import CATEGORIES
from .schemas import (
    Assessment, Category, CategorySlug, LabelDraft, LabelRequest, ProductDetail,
    ProductPage, ProductSummary, Provenance,
)
from .scoring import assess
from .standards import compare_standards

load_dotenv()
logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def problem(status, code, message, fields=None):
    response = JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "fields": fields or []}},
        headers={"Cache-Control": "no-store"},
    )
    return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    database_misconfigured = False
    try:
        database = open_catalog_database()
    except DatabaseConfigurationError as exc:
        logger.warning("Supabase configuration failed. %s", exc)
        database = None
        database_misconfigured = True
    app.state.catalog = Catalog(
        database, os.getenv("OFF_ENABLED", "true").lower() == "true",
        database_misconfigured=database_misconfigured,
    )
    app.state.ocr_slots = asyncio.Semaphore(2)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(5, connect=3),
        follow_redirects=True,
        headers={"User-Agent": "Talk4Food/0.1 (https://github.com/Pranjal767/Qualivue)"},
    ) as client:
        app.state.http = client
        yield


app = FastAPI(title="Talk4Food", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(ApiError)
@app.exception_handler(OcrError)
async def api_error(_: Request, exc: ApiError | OcrError):
    response = problem(exc.status, exc.code, exc.message)
    if isinstance(exc, OcrError) and exc.retry_after:
        response.headers["Retry-After"] = exc.retry_after
    return response


@app.exception_handler(CatalogUnavailable)
async def catalog_error(_: Request, _exc: CatalogUnavailable):
    return problem(503, "provider_unavailable", "The catalog is temporarily unavailable. Try again shortly or enter a label.")


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    fields = [{"path": ".".join(map(str, issue["loc"])), "message": issue["msg"]} for issue in exc.errors()]
    return problem(422, "invalid_input", "Review the highlighted fields.", fields)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/v1/categories", response_model=list[Category])
async def categories():
    return sorted(
        [Category(slug=slug, name=record[0]) for slug, record in CATEGORIES.items()],
        key=lambda category: category.name,
    )


@app.get("/api/v1/products", response_model=ProductPage)
async def products(
    request: Request,
    q: Annotated[str, Query(max_length=80)] = "",
    category: CategorySlug | None = None,
    brand: Annotated[str, Query(max_length=160)] = "",
    page: Annotated[int, Query(ge=1, le=100)] = 1,
    page_size: Annotated[int, Query(ge=1, le=30)] = 20,
    catalog: Literal["demo"] | None = None,
):
    q = " ".join(q.split())
    if (q and len(q) < 2) or not (q or category):
        raise ApiError(422, "invalid_input", "Enter at least two characters or select a category.")
    return await request.app.state.catalog.search(
        request.app.state.http, q, category, brand.strip(), page, page_size, demo_only=catalog == "demo",
    )


@app.get("/api/v1/products/{product_id}", response_model=ProductDetail)
def product(request: Request, product_id: UUID):
    catalog = request.app.state.catalog
    snapshot = catalog.get(product_id)
    if snapshot is None:
        raise ApiError(404, "product_not_found", "This product could not be found.")
    result = assess(snapshot.label, catalog.provenance(snapshot))
    result.standards = compare_standards(snapshot.label)
    return ProductDetail(
        product=ProductSummary.model_validate(snapshot.model_dump()),
        assessment=catalog.with_suggestions(result, snapshot.category, snapshot.id),
    )


@app.post(
    "/api/v1/labels/extract",
    response_model=LabelDraft,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["image"],
        "properties": {"image": {"type": "string", "format": "binary"}},
    }}}}},
)
async def labels_extract(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise OcrError(503, "ocr_disabled", "Photo extraction is disabled. Enter the label manually below.")
    if request.app.state.ocr_slots.locked():
        raise OcrError(429, "rate_limited", "Photo extraction is busy. Try again shortly.", retry_after="5")
    async with request.app.state.ocr_slots:
        payload, content_type = await read_image_upload(request)
        image = await run_in_threadpool(prepare_image, payload, content_type)
        model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
        return await extract_label(image, api_key, model)


@app.post("/api/v1/labels/analyze", response_model=Assessment)
def labels_analyze(request: Request, response: Response, body: LabelRequest):
    response.headers["Cache-Control"] = "no-store"
    provenance = Provenance(source=body.source, observed_at=datetime.now(timezone.utc))
    result = assess(body.label, provenance)
    result.standards = compare_standards(body.label)
    return request.app.state.catalog.with_suggestions(result, body.label.category)


@app.post("/api/v1/labels/check-claim", response_model=ClaimResult)
def labels_check_claim(request: Request, response: Response, body: ClaimRequest):
    response.headers["Cache-Control"] = "no-store"
    if body.label is not None:
        return check_claim(body.claim, body.label)
    snapshot = request.app.state.catalog.get(body.product_id)
    if snapshot is None:
        raise ApiError(404, "product_not_found", "This product could not be found.")
    return check_claim(body.claim, snapshot.label)
