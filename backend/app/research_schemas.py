"""Data contracts for the independent research schema."""

import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, StringConstraints,
    field_validator, model_validator,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
OriginalText = Annotated[str, StringConstraints(max_length=4000, pattern=r"\S")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Amount = Annotated[Decimal, Field(allow_inf_nan=False)]
Comparison = Literal["eq", "lt", "lte", "gt", "gte"]
ReviewStatus = Literal["pending", "approved", "rejected"]
Availability = Literal["available", "unavailable", "unknown"]
ResultStatus = Literal["reported", "not_detected", "below_quantification", "unavailable", "unknown"]


class ResearchEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID = Field(default_factory=uuid4)


class Category(ResearchEntity):
    name: Name
    parent_id: UUID | None = None

    @model_validator(mode="after")
    def validate_parent(self):
        if self.parent_id == self.id:
            raise ValueError("A category cannot be its own parent.")
        return self


class Manufacturer(ResearchEntity):
    name: Name


class Brand(ResearchEntity):
    manufacturer_id: UUID | None = None
    name: Name


class Product(ResearchEntity):
    name: Name
    brand_id: UUID | None = None
    category_id: UUID | None = None
    gtin: str | None = None
    variant: Name | None = None

    @field_validator("gtin")
    @classmethod
    def validate_gtin(cls, value):
        if value is None:
            return None
        if len(value) not in (8, 12, 13, 14) or not re.fullmatch(r"[0-9]+", value) or not value.strip("0"):
            raise ValueError("GTIN must be an 8, 12, 13 or 14 digit identifier.")
        checksum = sum(int(digit) * (3 if index % 2 else 1) for index, digit in enumerate(reversed(value)))
        if checksum % 10:
            raise ValueError("GTIN check digit is invalid.")
        return value


class Batch(ResearchEntity):
    product_id: UUID
    code: OriginalText
    produced_on: date | None = None
    expires_on: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.produced_on and self.expires_on and self.expires_on < self.produced_on:
            raise ValueError("Expiry cannot precede production.")
        return self


class SourceDocument(ResearchEntity):
    kind: Literal["laboratory_report", "standard", "regulatory_record", "other"]
    title: Name
    issuer: Name | None = None
    external_reference: OriginalText | None = None
    url: HttpUrl | None = None
    content_sha256: Sha256 | None = None
    published_on: date | None = None
    retrieved_at: AwareDatetime | None = None
    availability: Availability = "unknown"
    review_status: ReviewStatus = "pending"
    reviewed_at: AwareDatetime | None = None
    reviewer_reference: Name | None = None

    @model_validator(mode="after")
    def validate_review(self):
        if self.review_status == "approved" and not (
            self.availability == "available"
            and self.reviewed_at
            and self.reviewer_reference
            and (self.url or self.content_sha256 or self.external_reference)
        ):
            raise ValueError("Approval requires an available, identifiable source and reviewer attribution.")
        return self


class Sample(ResearchEntity):
    product_id: UUID | None = None
    batch_id: UUID | None = None
    identity_source_id: UUID | None = None
    sample_reference: OriginalText | None = None
    collected_on: date | None = None
    location_description: OriginalText | None = None

    @model_validator(mode="after")
    def validate_batch(self):
        if self.batch_id is not None and self.product_id is None:
            raise ValueError("Provide the product when linking a batch.")
        return self


class TestMethod(ResearchEntity):
    name: Name
    code: OriginalText | None = None
    revision: OriginalText | None = None
    source_document_id: UUID | None = None


class LaboratoryReport(ResearchEntity):
    source_document_id: UUID
    laboratory_name: Name | None = None
    report_number: OriginalText | None = None
    issued_on: date | None = None


class LaboratoryResult(ResearchEntity):
    report_id: UUID
    source_document_id: UUID
    sample_id: UUID | None = None
    method_id: UUID | None = None
    analyte: Name
    source_locator: OriginalText | None = None
    reported_method: OriginalText | None = None
    reported_value: OriginalText | None = None
    reported_unit: OriginalText | None = None
    reported_basis: OriginalText | None = None
    reported_detection_limit: OriginalText | None = None
    reported_quantification_limit: OriginalText | None = None
    reported_uncertainty: OriginalText | None = None
    result_status: ResultStatus = "unknown"
    normalized_value: Amount | None = None
    normalized_unit: Name | None = None
    normalized_basis: Name | None = None
    normalized_operator: Comparison | None = None
    normalization_note: OriginalText | None = None

    @model_validator(mode="after")
    def validate_normalization(self):
        fields = (self.normalized_value, self.normalized_unit, self.normalized_basis,
                  self.normalized_operator, self.normalization_note)
        if any(field is not None for field in fields) and not (
            all(field is not None for field in fields)
            and self.reported_value is not None and self.result_status == "reported"
        ):
            raise ValueError("Normalization requires a reported result, amount, unit, basis, operator and note.")
        return self


class Standard(ResearchEntity):
    source_document_id: UUID
    title: Name
    jurisdiction: Name
    revision: OriginalText | None = None


class StandardLimit(ResearchEntity):
    standard_id: UUID
    source_document_id: UUID
    category_id: UUID | None = None
    product_id: UUID | None = None
    applicability_note: OriginalText | None = None
    effective_from: date | None = None
    effective_until: date | None = None
    method_id: UUID | None = None
    reported_method: OriginalText | None = None
    analyte: Name
    unit: Name
    measurement_basis: Name
    comparison: Comparison
    limit_value: Amount
    clause_locator: OriginalText

    @model_validator(mode="after")
    def validate_applicability(self):
        if self.category_id is not None and self.product_id is not None:
            raise ValueError("Choose a product or category applicability reference for each limit.")
        if not (self.category_id or self.product_id or self.applicability_note):
            raise ValueError("Provide applicability, or record why it could not be determined.")
        if self.effective_until and self.effective_from and self.effective_until <= self.effective_from:
            raise ValueError("The exclusive end date must follow the effective start date.")
        return self


class RegulatoryAction(ResearchEntity):
    source_document_id: UUID
    kind: Literal["recall", "import_rejection", "enforcement", "advisory", "other"]
    authority: Name
    action_reference: OriginalText | None = None
    action_on: date | None = None
    reported_scope: OriginalText | None = None


class ResearchSubject(ResearchEntity):
    product_id: UUID | None = None
    batch_id: UUID | None = None
    sample_id: UUID | None = None

    def subject_count(self):
        return sum(value is not None for value in (self.product_id, self.batch_id, self.sample_id))


class RegulatoryActionTarget(ResearchSubject):
    action_id: UUID
    reported_identifier: OriginalText
    source_locator: OriginalText

    @model_validator(mode="after")
    def validate_subject(self):
        if self.subject_count() != 1:
            raise ValueError("Link exactly one product, batch or sample per action target.")
        return self


class Finding(ResearchSubject):
    kind: Literal["laboratory", "regulatory", "claim", "other"]
    summary: OriginalText
    status: Literal["draft", "published", "withdrawn"] = "draft"
    created_at: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    published_at: AwareDatetime | None = None
    publication_evidence_id: UUID | None = None

    @model_validator(mode="after")
    def validate_finding(self):
        if self.subject_count() > 1:
            raise ValueError("Use the most specific known identity for the finding.")
        if self.status == "published":
            if self.published_at is None or self.publication_evidence_id is None:
                raise ValueError("Publication requires a timestamp and an approved evidence link.")
        elif self.publication_evidence_id is not None:
            raise ValueError("A publication evidence link requires published status.")
        return self


class FindingEvidence(ResearchEntity):
    finding_id: UUID
    provenance_id: UUID
    document_id: UUID | None = None
    laboratory_result_id: UUID | None = None
    standard_limit_id: UUID | None = None
    regulatory_action_id: UUID | None = None
    locator: OriginalText | None = None
    review_status: ReviewStatus = "pending"

    @model_validator(mode="after")
    def validate_reference(self):
        references = (self.document_id, self.laboratory_result_id, self.standard_limit_id,
                      self.regulatory_action_id)
        if sum(value is not None for value in references) != 1:
            raise ValueError("Link exactly one evidence reference.")
        if self.document_id is not None and self.document_id != self.provenance_id:
            raise ValueError("A directly cited document must match the provenance document.")
        return self
