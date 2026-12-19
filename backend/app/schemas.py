from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

Basis = Literal["per_100_g", "per_100_ml", "per_serving"]
CategorySlug = Literal["cereals", "biscuits", "snacks", "beverages"]
RESEARCH_CATEGORY_NAMES = {
    "fruits": "Fruits",
    "dairy": "Dairy",
    "sweeteners": "Sweeteners",
    "spices": "Spices",
    "edible-oils": "Edible oils",
    "grains": "Grains",
    "pulses-and-flours": "Pulses and flours",
    "beverages": "Beverages",
    "grains-and-flours": "Grains and flours",
    "pulses": "Pulses",
    "staples": "Staples",
    "bakery": "Bakery",
    "packaged-foods": "Packaged foods",
    "animal-products": "Animal products",
}
CatalogCategorySlug = Literal[
    "fruits",
    "cereals", "biscuits", "snacks", "beverages", "dairy", "sweeteners", "spices",
    "edible-oils", "grains", "pulses-and-flours", "grains-and-flours", "pulses",
    "staples", "bakery", "packaged-foods", "animal-products",
]
ProductSource = Literal["demo", "open_food_facts", "talk4food_research"]
LabelSource = Literal["manual_label", "confirmed_ocr"]
Nutrient = Literal[
    "energy", "protein", "carbohydrate", "total_sugars", "added_sugars",
    "total_fat", "saturated_fat", "trans_fat", "fibre", "sodium",
]
Amount = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Stars = Annotated[int, Field(ge=1, le=5)]


class Category(BaseModel):
    slug: CatalogCategorySlug
    name: str


class ServingSize(BaseModel):
    value: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    unit: Literal["g", "ml"]


class NutritionPanel(BaseModel):
    basis: Basis
    serving_size: ServingSize | None = None
    values: dict[Nutrient, Amount | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_measurements(self):
        for nutrient, value in self.values.items():
            if value is None:
                continue
            if nutrient == "energy":
                maximum = 900
            elif nutrient == "sodium":
                maximum = 100_000
            else:
                maximum = 100
            if self.basis == "per_serving":
                if self.serving_size is None:
                    continue
                maximum *= self.serving_size.value / 100
            # A volume basis does not imply that 100 mL weighs 100 g.
            if self.basis != "per_100_ml" and value > maximum:
                raise ValueError(f"{nutrient} exceeds the possible amount for this basis.")
        return self


class LabelInput(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    category: CategorySlug | None = None
    nutrition: list[NutritionPanel] = Field(default_factory=list, max_length=3)
    ingredients_text: str | None = Field(default=None, max_length=6000)
    allergens_text: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_unique_bases(self):
        if len({panel.basis for panel in self.nutrition}) != len(self.nutrition):
            raise ValueError("Provide only one nutrition panel per measurement basis.")
        return self


class LabelRequest(BaseModel):
    label: LabelInput
    source: LabelSource


class LabelWarning(BaseModel):
    field: str
    message: str


class LabelDetails(BaseModel):
    brand: str | None = Field(default=None, max_length=160)
    net_quantity: str | None = Field(default=None, max_length=80)
    serving_description: str | None = Field(default=None, max_length=160)
    servings_per_container: str | None = Field(default=None, max_length=80)


class LabelDraft(BaseModel):
    label: LabelInput
    details: LabelDetails = Field(default_factory=LabelDetails)
    extraction_status: Literal["complete", "partial"]
    warnings: list[LabelWarning]


class MarketEvidence(BaseModel):
    country_tags: list[str]
    source: Literal["open_food_facts"]
    verification_status: Literal["source_reported"]
    source_url: str
    observed_at: datetime


class ResearchSource(BaseModel):
    id: str | None = None
    title: str | None = None
    source_type: str | None = None
    url: str | None = None
    publication_date: str | None = None
    retrieved_at: str | None = None
    source_verification_status: str | None = None
    evidence_verification_status: str | None = None
    publication_status: str | None = None
    raw: dict[str, Any]


class ResearchStandard(BaseModel):
    id: str | None = None
    issuer: str | None = None
    title: str | None = None
    section: str | None = None
    source_revision_ids: list[str] = Field(default_factory=list)
    source_verification_status: str | None = None
    evidence_verification_status: str | None = None
    publication_status: str | None = None
    raw: dict[str, Any]


class ResearchEvidence(BaseModel):
    id: str | None = None
    evidence_type: str | None = None
    subject: str | None = None
    source_revision_ids: list[str] = Field(default_factory=list)
    report_date: str | None = None
    laboratory: str | None = None
    source_verification_status: str | None = None
    evidence_verification_status: str | None = None
    publication_status: str | None = None
    finding: str | None = None
    interpretation: str | None = None
    raw: dict[str, Any]


class ProductResearch(BaseModel):
    standards: list[ResearchStandard] = Field(default_factory=list)
    evidence: list[ResearchEvidence] = Field(default_factory=list)
    sources: list[ResearchSource] = Field(default_factory=list)


class ProductSummary(BaseModel):
    id: UUID
    name: str
    product_code: str | None = None
    brand: str | None = None
    variant: str | None = None
    barcode: str | None = None
    category: CatalogCategorySlug | None = None
    category_name: str | None = None
    image_url: str | None = None
    source: ProductSource
    source_url: str | None = None
    market: MarketEvidence | None = None

    @property
    def in_india_market(self) -> bool:
        return self.market is not None and "en:india" in self.market.country_tags


class ProductSnapshot(ProductSummary):
    source_key: str
    label: LabelInput
    fetched_at: datetime
    research_data: ProductResearch = Field(default_factory=ProductResearch)

    @model_validator(mode="after")
    def validate_research_identity(self):
        if self.source == "talk4food_research":
            if self.product_code is None or self.category is None or self.category_name is None:
                raise ValueError("Curated research products require their code and category.")
            if self.product_code != self.source_key:
                raise ValueError("Curated research product code must match its source key.")
        elif self.product_code is not None or self.category_name is not None or self.research_data != ProductResearch():
            raise ValueError("Research metadata is only valid for curated research products.")
        return self


class CatalogItem(ProductSummary):
    standard_count: int | None = None
    evidence_count: int | None = None

    @model_validator(mode="before")
    @classmethod
    def summarize(cls, value):
        if isinstance(value, ProductSummary):
            fields = {name: getattr(value, name) for name in ProductSummary.model_fields}
            if isinstance(value, ProductSnapshot) and value.source == "talk4food_research":
                fields.update(standard_count=len(value.research_data.standards),
                              evidence_count=len(value.research_data.evidence))
            return fields
        return value


class ProductPage(BaseModel):
    items: list[CatalogItem]
    page: int
    page_size: int
    has_more: bool
    catalog_mode: Literal["live", "cached"]
    india_search_available: bool | None = None


class Reference(BaseModel):
    id: str
    title: str
    url: str
    locator: str


class Reason(BaseModel):
    code: str
    message: str
    reference_ids: list[str]


class IngredientFinding(BaseModel):
    code: str
    label: str
    explanation: str
    reference_ids: list[str]


class Ingredients(BaseModel):
    text: str | None
    allergens_text: str | None
    findings: list[IngredientFinding]


class Rating(BaseModel):
    status: Literal["rated", "insufficient_data"]
    stars: Stars | None = None
    rubric_version: str
    reasons: list[Reason]


class ChildGuidance(BaseModel):
    status: Literal["general_guidance", "limit_frequency", "insufficient_data"]
    scope: str | None = None
    summary: str
    reasons: list[Reason]


class Provenance(BaseModel):
    source: ProductSource | LabelSource
    source_url: str | None = None
    observed_at: datetime


class Alternative(BaseModel):
    product: ProductSummary
    stars: Stars
    rubric_version: str
    comparison_reason: str


class Recipe(BaseModel):
    slug: str
    title: str
    minutes: int
    ingredients: list[str]
    steps: list[str]
    allergens: list[str]


class StandardLimit(BaseModel):
    basis: Literal["per_100_g", "per_100_ml"]
    maximum: float


class StandardValue(BaseModel):
    basis: Basis
    amount: float


class StandardComparison(BaseModel):
    id: str
    name: str
    category: CategorySlug | None
    unit: Literal["g", "mg"]
    limits: list[StandardLimit]
    declared: list[StandardValue]
    status: Literal["meets_criterion", "discrepancy", "insufficient_evidence"]
    explanation: str
    reference: Reference


class Assessment(BaseModel):
    standards: list[StandardComparison] = Field(default_factory=list)
    nutrition: list[NutritionPanel]
    ingredients: Ingredients
    rating: Rating
    child_guidance: ChildGuidance
    missing_fields: list[str]
    provenance: list[Provenance]
    references: list[Reference]
    alternatives: list[Alternative] = Field(default_factory=list)
    recipes: list[Recipe] = Field(default_factory=list)


class ProductDetail(BaseModel):
    product: ProductSummary
    assessment: Assessment
    research: ProductResearch = Field(default_factory=ProductResearch)
