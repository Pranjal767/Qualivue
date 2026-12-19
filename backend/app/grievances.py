import base64
import hashlib
import io
import os
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from PIL import Image, ImageOps
from postgrest import APIError
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, ValidationError, model_validator
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                response = await handler(request)
            except HTTPException as exc:
                raise HTTPException(exc.status_code, exc.detail,
                                    {**(exc.headers or {}), "Cache-Control": "no-store"}) from None
            response.headers["Cache-Control"] = "no-store"
            return response

        return handle


router = APIRouter(prefix="/api/v1/watch", route_class=PrivateRoute)
bearer = HTTPBearer(auto_error=False)
MAX_FILE = 5 * 1024 * 1024
MAX_FIELDS = 32 * 1024
Role = Literal["public", "reviewer", "administrator"]
Kind = Literal["Local vendor", "Packaged brand"]
Place = Literal["Indiranagar, Bengaluru", "Domlur, Bengaluru", "Koramangala, Bengaluru",
                "Jayanagar, Bengaluru", "Bandra, Mumbai", "Dadar, Mumbai"]
Status = Literal["Submitted", "Under Review", "More Evidence Required", "Verified Evidence",
                 "Company Notified", "Response Received", "No Response Received", "Published", "Closed"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(StrictModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
    password: SecretStr = Field(min_length=1, max_length=256)


class Token(BaseModel):
    access_token: str
    expires_in: int


class Profile(BaseModel):
    id: UUID
    role: Role


class RoleChange(StrictModel):
    role: Literal["public", "reviewer"]


class Submission(StrictModel):
    kind: Kind
    product: Literal["Milk", "Turmeric Powder", "Honey", "Mustard Oil", "Other"]
    product_name: Short | None = None
    party: Short
    batch: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    place: Place
    date: date
    observation: Note

    @model_validator(mode="after")
    def check_context(self):
        if self.date > datetime.now(timezone(timedelta(hours=5, minutes=30))).date():
            raise ValueError("Purchase date cannot be in the future")
        if self.batch and self.kind != "Packaged brand":
            raise ValueError("Batch information applies to packaged brands")
        return self


class Decision(StrictModel):
    status: Status
    version: int = Field(ge=1)
    note: Note
    deadline: date | None = None
    reference: Short | None = None
    reply: Note | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if (self.status == "Company Notified") != bool(self.deadline and self.reference):
            raise ValueError("Recording a notification requires a deadline and reference")
        if (self.status == "Response Received") != bool(self.reply):
            raise ValueError("Recording a response requires its text")
        return self


class Receipt(BaseModel):
    id: UUID


class Version(BaseModel):
    version: int


class Summary(Receipt):
    kind: Kind
    product: str
    place: Place
    date: date
    created_at: datetime
    status: Status
    verification: Literal["unreviewed", "more_evidence_required", "verified_evidence"]
    finding_type: Literal["allegation"] = "allegation"


class Attachment(Receipt):
    name: str
    purpose: Literal["submission", "response"]
    created_at: datetime
    digest: str


class History(BaseModel):
    version: int
    actor: UUID
    at: datetime
    status: Status
    note: str


class Notification(BaseModel):
    at: datetime
    actor: UUID
    deadline: date
    reference: str


class CompanyResponse(BaseModel):
    at: datetime
    actor: UUID
    response: str


class Detail(Summary):
    owner: UUID
    party: str
    batch: str | None
    observation: str
    version: int
    history: list[History]
    notification: Notification | None
    response: CompanyResponse | None
    attachments: list[Attachment]


async def rpc(request: Request, operation: str, **args):
    database = getattr(request.app.state, "watch_database", None)
    if database is None:
        raise HTTPException(503, "Food Watch storage is unavailable.")
    try:
        result = await run_in_threadpool(lambda: database.client.rpc("watch_" + operation, args).execute())
        return result.data
    except APIError as exc:
        status = {"42501": 403, "P0002": 404, "PT409": 409}.get(exc.code)
        if status:
            raise HTTPException(status, exc.message) from None
        raise HTTPException(503, "Food Watch storage is unavailable.") from None
    except httpx.HTTPError:
        raise HTTPException(503, "Food Watch storage is unavailable.") from None


async def identity(request: Request, method: str, path: str, *, token=None, credentials=None):
    key = os.getenv("SUPABASE_AUTH_KEY", "").strip()
    url = os.getenv("SUPABASE_URL", "").strip()
    if not key or not url or getattr(request.app.state, "watch_database", None) is None:
        raise HTTPException(503, "Food Watch sign-in is unavailable.")
    headers = {"apikey": key}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        response = await request.app.state.http.request(
            method, url.rstrip("/") + "/auth/v1/" + path, headers=headers,
            json=credentials, follow_redirects=False,
        )
    except httpx.HTTPError:
        raise HTTPException(503, "Food Watch sign-in is unavailable.") from None
    if response.status_code == 429:
        raise HTTPException(429, "Too many authentication requests. Try again later.")
    if response.status_code in (400, 401, 403, 422):
        raise HTTPException(401, "Sign-in failed. Check your credentials or sign in again.",
                            {"WWW-Authenticate": "Bearer"})
    if not response.is_success:
        raise HTTPException(503, "Food Watch sign-in is unavailable.")
    try:
        return response.json()
    except ValueError:
        raise HTTPException(503, "Food Watch sign-in is unavailable.") from None


async def account(request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None or len(credentials.credentials) > 8192:
        raise HTTPException(401, "Sign in to continue.", {"WWW-Authenticate": "Bearer"})
    user = await identity(request, "GET", "user", token=credentials.credentials)
    if not user.get("email_confirmed_at") or user.get("is_anonymous"):
        raise HTTPException(403, "A confirmed email account is required.")
    actor = UUID(user["id"])
    return Profile(id=actor, role=await rpc(request, "profile", actor_id=str(actor)))


User = Annotated[Profile, Depends(account)]


def require(user: Profile, *roles: Role):
    if user.role not in roles:
        raise HTTPException(403, "Your account does not have permission for this action.")


def sanitize(contents: bytes, mime: str, name: str) -> dict:
    formats = {"image/jpeg": "JPEG", "image/png": "PNG"}
    if mime not in formats:
        raise HTTPException(415, "Choose a JPEG or PNG attachment.")
    if not contents or len(contents) > MAX_FILE:
        raise HTTPException(413, "Choose a nonempty image of at most 5 MiB.")
    try:
        with Image.open(io.BytesIO(contents), formats=[formats[mime]]) as image:
            if image.width * image.height > 12_000_000 or getattr(image, "n_frames", 1) != 1:
                raise HTTPException(413, "Choose a single image of at most 12 megapixels.")
            image.load()
            output = io.BytesIO()
            # Rebuild from pixels to discard original metadata, thumbnails and trailing data.
            pixels = ImageOps.exif_transpose(image).convert("RGB")
            clean = Image.new("RGB", pixels.size)
            clean.paste(pixels)
            clean.save(output, "JPEG", quality=92)
            safe = output.getvalue()
    except (OSError, ValueError, SyntaxError, OverflowError, Image.DecompressionBombError):
        raise HTTPException(415, "The attachment does not decode as the declared image type.") from None
    if len(safe) > MAX_FILE:
        raise HTTPException(413, "The processed image exceeds 5 MiB.")
    return {"name": "".join(c for c in name.replace("\\", "/").split("/")[-1] if c.isprintable())[:150],
            "source_digest": hashlib.sha256(contents).hexdigest(), "digest": hashlib.sha256(safe).hexdigest(),
            "content": base64.b64encode(safe).decode("ascii")}


class UploadLimit(MultiPartException):
    pass


async def multipart(request: Request, model):
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise HTTPException(415, "Expected multipart form data.")

    async def bounded():
        total = 0
        async for block in request.stream():
            total += len(block)
            if total > MAX_FILE + MAX_FIELDS + 16_384:
                raise UploadLimit("Request exceeds the upload limit.")
            yield block

    parser = MultiPartParser(request.headers, bounded(), max_fields=1, max_files=1, max_part_size=MAX_FIELDS)
    try:
        form = await parser.parse()
    except UploadLimit:
        raise HTTPException(413, "Request exceeds the upload limit.") from None
    except (MultiPartException, MultipartParseError):
        raise HTTPException(422, "The multipart form is invalid.") from None
    try:
        try:
            value = model.model_validate_json(form.get("record"))
        except ValidationError as exc:
            fields = ", ".join(str(issue["loc"][0]) if issue["loc"] else "record" for issue in exc.errors())
            raise HTTPException(422, f"Check the submitted fields. {fields}") from None
        file = form.get("file")
        if any(key not in ("record", "file") for key in form) or ("file" in form and not isinstance(file, UploadFile)):
            raise HTTPException(422, "Provide one record and at most one image.")
        if isinstance(file, UploadFile):
            if isinstance(value, Decision) and value.status != "Response Received":
                raise HTTPException(422, "A response image requires a company response.")
            contents = await file.read(MAX_FILE + 1)
            slots = getattr(request.app.state, "watch_upload_slots", None)
            if slots is None or slots.locked():
                raise HTTPException(503, "Image processing is temporarily unavailable. Try again shortly.")
            async with slots:
                return value, await run_in_threadpool(
                    sanitize, contents, file.content_type or "", file.filename or "Evidence",
                )
        return value, None
    finally:
        await form.close()


@router.post("/auth/login", response_model=Token)
async def login(request: Request, body: Credentials):
    return await identity(request, "POST", "token?grant_type=password",
                          credentials={"email": body.email, "password": body.password.get_secret_value()})


@router.post("/auth/signup", status_code=204)
async def signup(request: Request, body: Credentials):
    password = body.password.get_secret_value()
    if len(password) < 12:
        raise HTTPException(422, "Use a password of at least 12 characters.")
    await identity(request, "POST", "signup", credentials={"email": body.email, "password": password})
    return Response(status_code=204)


@router.get("/auth/me", response_model=Profile)
async def me(user: User):
    return user


@router.post("/admin/users/{target}/role", response_model=RoleChange)
async def change_role(target: UUID, request: Request, body: RoleChange, user: User):
    require(user, "administrator")
    return {"role": await rpc(request, "role", actor_id=str(user.id), target_id=str(target), new_role=body.role)}


Page = Annotated[int, Query(ge=1, le=1000)]


async def read(request, mode, user=None, case_id=None, page=1, filters=None):
    return await rpc(request, "read", mode=mode, actor_id=str(user.id) if user else None,
                     case_id=str(case_id) if case_id else None, page_no=page, filters=filters or {})


@router.get("/grievances", response_model=list[Summary])
async def public_list(
    request: Request, page: Page = 1, product: Annotated[str | None, Query(max_length=120)] = None,
    place: Annotated[list[Place] | None, Query(max_length=6)] = None, kind: Kind | None = None,
    verification: Literal["unreviewed", "more_evidence_required", "verified_evidence"] | None = None,
    start: date | None = None, end: date | None = None,
):
    if start and end and start > end:
        raise HTTPException(422, "Check the date range.")
    filters = {key: value for key, value in {
        "product": product, "place": place, "kind": kind, "verification": verification,
        "start": start.isoformat() if start else None, "end": end.isoformat() if end else None,
    }.items() if value is not None}
    return await read(request, "public", page=page, filters=filters)


@router.get("/grievances/mine", response_model=list[Summary])
async def mine(request: Request, user: User, page: Page = 1):
    return await read(request, "mine", user, page=page)


@router.get("/review", response_model=list[Summary])
async def queue(request: Request, user: User, page: Page = 1):
    require(user, "reviewer", "administrator")
    return await read(request, "review", user, page=page)


Multipart = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["record"], "properties": {
        "record": {"type": "string", "description": "JSON-encoded grievance or review decision"},
        "file": {"type": "string", "format": "binary"},
    },
}}}}}


@router.post("/grievances", response_model=Receipt, status_code=201, openapi_extra=Multipart)
async def submit(request: Request, user: User):
    value, file = await multipart(request, Submission)
    return {"id": await rpc(request, "submit", actor_id=str(user.id), draft=value.model_dump(mode="json"), file_data=file)}


@router.get("/grievances/{case_id}", response_model=Detail)
async def detail(case_id: UUID, request: Request, user: User):
    return await read(request, "detail", user, case_id)


@router.post("/review/{case_id}/decision", response_model=Version, openapi_extra=Multipart)
async def decide(case_id: UUID, request: Request, user: User):
    require(user, "reviewer", "administrator")
    value, file = await multipart(request, Decision)
    return {"version": await rpc(request, "transition", actor_id=str(user.id), case_id=str(case_id),
                                 command=value.model_dump(mode="json"), file_data=file)}


@router.get("/grievances/{case_id}/attachments/{file_id}", response_class=Response,
            responses={200: {"content": {"image/jpeg": {}}}})
async def download(case_id: UUID, file_id: UUID, request: Request, user: User):
    payload = await rpc(request, "download", actor_id=str(user.id), case_id=str(case_id), file_id=str(file_id))
    return Response(base64.b64decode(payload), media_type="image/jpeg", headers={
        "Content-Disposition": 'attachment; filename="evidence.jpg"',
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
    })
