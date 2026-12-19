import asyncio
import logging
import os
import ssl
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from uuid import NAMESPACE_URL, uuid5
from .mvp import router as mvp_router, catalogue
from .catalog import Catalog, CatalogUnavailable
from .claims import ClaimRequest, ClaimResult, check_claim
from .database import DatabaseConfigurationError, open_catalog_database
from .food_safety import router as food_safety_router
from .grievances import router as watch_router
from .laboratory import router as laboratory_router
from .ocr import DEFAULT_MODEL, OcrError, extract_label, prepare_image, read_image_upload
from .open_food_facts import CATEGORIES
from .schemas import (
    Assessment, LabelInput, CatalogItem, CatalogCategorySlug, Category, LabelDraft, LabelRequest, ProductDetail,
    ProductPage, ProductSummary, Provenance, RESEARCH_CATEGORY_NAMES,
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
    app.state.watch_database = database
    app.state.watch_upload_slots = asyncio.Semaphore(2)
    app.state.ocr_slots = asyncio.Semaphore(2)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(5, connect=3),
        verify=ssl.create_default_context(),
        follow_redirects=True,
        headers={"User-Agent": "Talk4Food/0.1 (https://github.com/Pranjal767/Qualivue)"},
    ) as client:
        app.state.http = client
        yield


app = FastAPI(title="Talk4Food", version="0.1.0", lifespan=lifespan)
app.include_router(mvp_router)
app.include_router(laboratory_router)
app.include_router(food_safety_router)
app.include_router(watch_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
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
    names = {slug: record[0] for slug, record in CATEGORIES.items()}
    names.update(RESEARCH_CATEGORY_NAMES)
    return sorted(
        [Category(slug=slug, name=name) for slug, name in names.items()],
        key=lambda category: category.name,
    )


def food_summary(food):
    return CatalogItem(
        id=uuid5(NAMESPACE_URL, "talk4food/foods/" + food["code"]),
        product_code=food["code"], name=food["name"], category=food["category"],
        category_name=food["category_name"], source="talk4food_research",
        standard_count=len(food["research"]["standards"]),
        evidence_count=len(food["research"]["evidence"]),
    )


@app.get("/api/v1/catalogue", response_model=list[CatalogItem])
def active_catalogue(request: Request):
    return [food_summary(food) for food in catalogue(request)]


@app.get("/api/v1/products", response_model=ProductPage)
def active_products(request: Request, q: str = "", category: CatalogCategorySlug | None = None,
                    brand: str = "", page: int = Query(1, ge=1, le=100), page_size: int = Query(20, ge=1, le=30)):
    matches = []
    for food in catalogue(request):
        if brand.strip() or (category and category != food["category"]):
            continue
        text = " ".join([food["name"], food["code"], food["category_name"], food["category"],
                         *[v["name"] for v in food["variants"]]]).casefold()
        if all(term in text for term in q.casefold().split()):
            matches.append(food_summary(food))
    end = page * page_size
    return ProductPage(items=matches[end-page_size:end], page=page, page_size=page_size,
                       has_more=end < len(matches), catalog_mode="cached")


@app.get("/api/v1/products/{product_id}", response_model=ProductDetail)
def active_product(request: Request, product_id: str):
    for food in catalogue(request):
        summary = food_summary(food)
        if product_id in (food["code"], str(summary.id)):
            return ProductDetail(product=summary, research=food["research"],
                                 assessment=assess(
                                     LabelInput(name=food["name"]),
                                     Provenance(
                                         source="talk4food_research",
                                         observed_at=datetime.now(timezone.utc),
                                     ),
                                 ))
    raise ApiError(404, "product_not_found", "This product could not be found.")


@app.get("/api/v1/archive/catalogue", response_model=list[CatalogItem])
def curated_catalogue(request: Request):
    return [CatalogItem.model_validate(row) for row in request.app.state.catalog.curated_products()]


@app.get("/api/v1/archive/products", response_model=ProductPage)
async def products(
    request: Request,
    q: Annotated[str, Query(max_length=80)] = "",
    category: CatalogCategorySlug | None = None,
    brand: Annotated[str, Query(max_length=160)] = "",
    page: Annotated[int, Query(ge=1, le=100)] = 1,
    page_size: Annotated[int, Query(ge=1, le=30)] = 20,
    persist: bool = True,
    catalog: Literal["demo"] | None = None,
):
    q = " ".join(q.split())
    brand = brand.strip()
    if (q and len(q) < 2) or not (q or category or brand):
        raise ApiError(422, "invalid_input", "Enter at least two characters or select a catalog filter.")
    return await request.app.state.catalog.search(
        request.app.state.http, q, category, brand, page, page_size,
        demo_only=catalog == "demo", persist=persist,
    )


@app.get("/api/v1/archive/products/{product_id}", response_model=ProductDetail)
def product(request: Request, product_id: str):
    catalog = request.app.state.catalog
    snapshot = catalog.get(product_id)
    if snapshot is None:
        raise ApiError(404, "product_not_found", "This product could not be found.")
    result = assess(snapshot.label, catalog.provenance(snapshot))
    if snapshot.source != "talk4food_research":
        result.standards = compare_standards(snapshot.label)
    return ProductDetail(
        product=ProductSummary.model_validate(snapshot.model_dump()),
        assessment=catalog.with_suggestions(result, snapshot.label.category, snapshot.id),
        research=snapshot.research_data,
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
        return check_claim(body.claim, body.label, body.product_form, body.fortification_marking)
    snapshot = request.app.state.catalog.get(body.product_id)
    if snapshot is None:
        raise ApiError(404, "product_not_found", "This product could not be found.")
    return check_claim(body.claim, snapshot.label, body.product_form, body.fortification_marking)
