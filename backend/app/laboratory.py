import re
import unicodedata
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, ValidationError, field_validator, model_validator
from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .schemas import Reference

router = APIRouter(prefix="/api/v1/laboratory")
MAX_FILE = 5 * 1024 * 1024
MAX_RECORD = 16 * 1024
SignificantText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
OAT_LIMIT = Decimal("12.0")
OAT_STANDARD = Reference(
    id="fssai-oat-moisture",
    title="FSSAI Food Products Standards and Food Additives Regulations",
    locator="Chapter 2.4, regulation 2.4.12(2), moisture in rolled or flaked oats",
    url="https://www.fssai.gov.in/docs/food-law/regulations/compendium/food-products-standards/Chapter%202_4_Cereals_and_Cereal_products.pdf#page=50",
)
PLACEHOLDER_TEXT = {"unknown", "unavailable", "not available", "not provided", "n/a", "na", "tbd", "none"}
MOISTURE_PARAMETERS = {
    "moisture",
    "moisturecontent",
    "watercontent",
    "percentmoisture",
    "moisturebyweight",
}
MOISTURE_UNIT_ALIASES = {
    "%bymass", "%byweight", "%w/w", "%m/m", "%ww", "%mm",
    "percentbymass", "percentbyweight", "weightpercent", "weight/weight",
    "g/100g", "g/100g", "grams/100grams", "g/100gm",
}
MOISTURE_METHOD_TERMS = (
    "moisture", "oven", "lossondrying", "loss-on-drying", "lod",
    "gravimetric", "drying", "thermogravimetric", "105",
)


def normalize_parameter(parameter: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", parameter.casefold())


def normalize_unit(unit: str) -> str:
    normalized = unicodedata.normalize("NFKC", unit).casefold()
    return re.sub(r"[\s_-]+", "", normalized)


class LaboratoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product: SignificantText
    batch: SignificantText
    laboratory: SignificantText
    report_date: date
    category: Literal["rolled_flaked_oats", "other_or_unknown"]
    parameter: SignificantText
    value: Decimal = Field(ge=0, allow_inf_nan=False, max_digits=16)
    unit: SignificantText
    method: SignificantText
    reported_standard: SignificantText | None = None
    source: SignificantText | None = None
    source_url: HttpUrl | None = None

    @field_validator("report_date")
    @classmethod
    def validate_report_date(cls, value: date) -> date:
        if value.year < 1900:
            raise ValueError("Report date must be in or after 1900.")
        if value > date.today():
            raise ValueError("Report date cannot be in the future.")
        return value

    @model_validator(mode="after")
    def validate_text_fields(self) -> "LaboratoryRecord":
        for field_name in (
            "product", "batch", "laboratory", "parameter", "unit", "method",
            "reported_standard", "source",
        ):
            value = getattr(self, field_name)
            if value is None:
                continue
            if value.casefold().strip() in PLACEHOLDER_TEXT:
                raise ValueError(f"{field_name} must contain a real report value.")
            if any(ord(char) < 32 for char in value):
                raise ValueError(f"{field_name} contains an unsupported control character.")
        return self


class LaboratoryEvidence(BaseModel):
    record: LaboratoryRecord
    verification_status: Literal["unverified_user_submission", "verified_report"]
    attachment_name: str | None
    outcome: Literal["within_limit", "above_limit", "insufficient_evidence"]
    limit: Decimal | None = None
    standard: Reference | None = None
    explanation: str
    limitations: list[str]


def compare_measurement(record: LaboratoryRecord, attachment_name: str | None = None) -> LaboratoryEvidence:
    parameter_matches = normalize_parameter(record.parameter) in MOISTURE_PARAMETERS
    applies = record.category == "rolled_flaked_oats" and parameter_matches
    normalized_unit = normalize_unit(record.unit)
    matches_unit = normalized_unit in MOISTURE_UNIT_ALIASES
    usable = matches_unit and record.value <= 100
    compact_method = normalize_parameter(record.method)
    method_matches = any(term in compact_method for term in MOISTURE_METHOD_TERMS)
    if not applies:
        outcome = "insufficient_evidence"
        explanation = "No verified rule is available here for the selected product category and parameter."
    elif not usable:
        outcome = "insufficient_evidence"
        explanation = "The benchmark requires moisture as percent by mass of the sample. Check the reported value, unit and basis."
    elif not method_matches:
        outcome = "insufficient_evidence"
        explanation = "The submitted test method does not identify a moisture determination method. It cannot be matched to this benchmark safely."
    elif record.value <= OAT_LIMIT:
        outcome = "within_limit"
        explanation = "The submitted moisture value is within the maximum for rolled or flaked oats."
    else:
        outcome = "above_limit"
        explanation = "The submitted moisture value exceeds the maximum for rolled or flaked oats."
    return LaboratoryEvidence(
        record=record, verification_status="unverified_user_submission", attachment_name=attachment_name,
        outcome=outcome, limit=OAT_LIMIT if applies else None, standard=OAT_STANDARD if applies else None,
        explanation=explanation, limitations=[
            "Verify report authenticity, the batch match, and the test method with the issuing laboratory.",
            "Comparison covers this submitted measurement and selected category only. It cannot establish batch safety.",
        ],
    )


class RequestTooLarge(MultiPartException):
    pass


@router.post("/compare", response_model=LaboratoryEvidence)
async def submit_laboratory_evidence(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise HTTPException(415, "Expected a multipart laboratory report submission.")

    async def bounded_stream():
        received = 0
        async for chunk in request.stream():
            received += len(chunk)
            if received > MAX_FILE + MAX_RECORD + 16_384:
                raise RequestTooLarge("Request exceeds the upload limit.")
            yield chunk

    parser = MultiPartParser(request.headers, bounded_stream(), max_files=1, max_fields=1, max_part_size=MAX_RECORD)
    try:
        form = await parser.parse()
    except RequestTooLarge:
        raise HTTPException(413, "The laboratory report upload is too large.") from None
    except (MultiPartException, MultipartParseError):
        raise HTTPException(422, "Submit one record and at most one attachment.") from None
    try:
        try:
            record = LaboratoryRecord.model_validate_json(form.get("record"))
        except ValidationError as exc:
            fields = ", ".join(sorted({str(issue["loc"][0]) for issue in exc.errors() if issue["loc"]}))
            raise HTTPException(422, f"Check the report fields{': ' + fields if fields else ''}.") from None

        attachment = form.get("attachment")
        name = None
        if isinstance(attachment, UploadFile):
            if not attachment.size or attachment.size > MAX_FILE:
                raise HTTPException(413, "Attach a nonempty PDF, JPEG or PNG of at most 5 MiB.")
            header = await attachment.read(8)
            signatures = {"application/pdf": b"%PDF-", "image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}
            signature = signatures.get(attachment.content_type or "")
            if signature is None or not header.startswith(signature):
                raise HTTPException(415, "Attach a PDF, JPEG or PNG that matches its file type.")
            name = (attachment.filename or "Report").replace("\\", "/").rsplit("/", 1)[-1][:160]
        if not record.source and record.source_url is None and not name:
            raise HTTPException(422, "Enter a report source, source URL or attach the report.")
        return compare_measurement(record, name)
    finally:
        await form.close()
