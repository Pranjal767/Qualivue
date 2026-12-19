import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field, HttpUrl

router = APIRouter(prefix="/api/v1/food-safety")


class LookupTerms(BaseModel):
    product: str = Field(default="", max_length=160)
    brand: str = Field(default="", max_length=160)
    manufacturer: str = Field(default="", max_length=160)
    batch: str = Field(default="", max_length=160)


class OfficialRecord(BaseModel):
    id: str
    kind: Literal["import_rejection", "recall", "advisory", "enforcement_notice", "food_alert"]
    product: str
    brand: str | None = None
    manufacturer: str | None = None
    batches: tuple[str, ...] = ()
    published_on: date
    authority: str
    source_url: HttpUrl


class OfficialSource(BaseModel):
    name: str
    url: HttpUrl
    coverage: str


class LookupResult(BaseModel):
    status: Literal["match_found", "no_match", "insufficient_information"]
    records: list[OfficialRecord]
    sources: tuple[OfficialSource, ...]
    explanation: str


@dataclass(frozen=True)
class SourceResult:
    records: tuple[OfficialRecord, ...]
    complete_for_scope: bool


class OfficialSourceAdapter(Protocol):
    """Return official candidates and whether the source's stated scope was fully searched."""

    def search(self, terms: LookupTerms) -> SourceResult: ...


SOURCES = (
    OfficialSource(name="FSSAI FIRA import-rejection alerts", url="https://fira.fssai.gov.in/",
                   coverage="Lookup searches three reviewed FIRA records. The portal has additional alerts and archives."),
    OfficialSource(name="FoSCoS Food Recall", url="https://foscos.fssai.gov.in/food-recall",
                   coverage="Public recall search and export. Check the portal directly for recalls and batch details."),
    OfficialSource(name="FSSAI advisories and orders", url="https://www.fssai.gov.in/food-law/advisories",
                   coverage="Public advisories and directions. Browse or search the official documents directly."),
    OfficialSource(name="FSSAI court orders", url="https://www.fssai.gov.in/court-orders",
                   coverage="Published court and adjudication orders. This is not a product-level enforcement feed."),
)


class ReviewedFiraAdapter:
    # Source fields omitted by the authority remain unknown. Each entry was
    # transcribed from its linked public FIRA detail page on 2026-12-18.
    records = (
        OfficialRecord(id="NCC202400109012", kind="import_rejection", product="DONALD JELLY FRUITY CUP",
                       published_on=date(2024, 11, 14), authority="FSSAI · FIRA",
                       source_url="https://fira.fssai.gov.in/view_details.php?rid=NCC202400109012"),
        OfficialRecord(id="NCC202400000489", kind="import_rejection", product="amino energy orange (Nutrition supplement)",
                       published_on=date(2024, 1, 3), authority="FSSAI · FIRA",
                       source_url="https://fira.fssai.gov.in/view_details.php?rid=NCC202400000489"),
        OfficialRecord(id="NCC202500049373", kind="import_rejection", product="PRAN CHOCO BEAN TOFFEE",
                       published_on=date(2025, 6, 13), authority="FSSAI · FIRA",
                       source_url="https://fira.fssai.gov.in/view_details.php?rid=NCC202500049373"),
    )

    def search(self, terms: LookupTerms) -> SourceResult:
        return SourceResult(self.records, complete_for_scope=True)


def normalize_name(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(char if char.isalnum() else " " for char in folded).split())


def normalize_batch(text: str) -> str:
    return unicodedata.normalize("NFKC", text).strip().casefold()


def match_record(record: OfficialRecord, terms: LookupTerms) -> bool | None:
    """False is a contradiction, None is missing evidence, True matches every supplied field."""
    unknown = False
    for field in ("product", "brand", "manufacturer"):
        expected = normalize_name(getattr(terms, field))
        if expected:
            actual = normalize_name(getattr(record, field) or "")
            if actual and actual != expected:
                return False
            unknown |= not actual
    if batch := normalize_batch(terms.batch):
        if record.batches and batch not in {normalize_batch(value) for value in record.batches}:
            return False
        unknown |= not record.batches
    return None if unknown else True


def lookup(terms: LookupTerms, adapter: OfficialSourceAdapter) -> LookupResult:
    if not any(normalize_name(text) for text in terms.model_dump().values()):
        return LookupResult(status="insufficient_information", records=[], sources=SOURCES,
                            explanation="Enter a product, brand, manufacturer or batch identifier.")
    found = adapter.search(terms)
    matches = []
    unknown = False
    for record in found.records:
        result = match_record(record, terms)
        if result is True:
            matches.append(record)
        unknown |= result is None

    if matches:
        status = "match_found"
        explanation = "An official record matches the supplied fields. A product-name match alone does not identify your batch."
    elif unknown or not found.complete_for_scope:
        status = "insufficient_information"
        explanation = "The searched records lack fields needed for a match, or the source search is incomplete. Check the official portals."
    else:
        status = "no_match"
        explanation = "No match in the reviewed records searched here. Check the official portals for wider coverage and current records."

    return LookupResult(status=status, records=matches, sources=SOURCES, explanation=explanation)


@router.post("/records", response_model=LookupResult)
def find_official_records(response: Response, terms: LookupTerms):
    response.headers["Cache-Control"] = "no-store"
    return lookup(terms, ReviewedFiraAdapter())
