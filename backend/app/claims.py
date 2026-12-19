import re
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from .ingredient_checks import IngredientReview, ingredient_entries, normalize, scan_ingredients
from .schemas import LabelInput, Reference

FSSAI = Reference(
    id="fssai-non-addition-of-sugars",
    title="FSSAI Advertising and Claims Regulations",
    url="https://www.fssai.gov.in/upload/uploadfiles/files/Compendium_Advertising_Claims_Regulations_14_12_2022.pdf#page=4",
    locator="Regulation 6(1), non-addition of sugars",
)
ADDITIVES_REFERENCE = FSSAI.model_copy(update={
    "id": "fssai-non-addition-of-additives",
    "url": FSSAI.url.replace("#page=4", "#page=5"),
    "locator": "Regulation 6(3), non-addition of additives",
})
PROTEIN_REFERENCE = FSSAI.model_copy(update={
    "id": "fssai-high-protein",
    "url": FSSAI.url.replace("#page=4", "#page=9"),
    "locator": "Schedule I, protein rich/high",
})
PROTEIN_CLAIMS = {"high protein", "high in protein", "rich in protein", "protein rich"}
PRESERVATIVE_CLAIMS = {"no preservatives", "no added preservatives", "preservative free", "without preservatives"}
COLOUR_CLAIMS = {
    f"{wording} {spelling}"
    for wording in ("no artificial", "no added artificial", "without artificial", "no synthetic")
    for spelling in ("colours", "colors")
}
PRESERVATIVE = re.compile(
    r"\b(?:preservatives?|sodium benzoate|potassium sorbate|sorbic acid|(?:ins\s*|e[ -]?)(?:200|202|211))\b", re.I,
)
ARTIFICIAL_COLOUR = re.compile(
    r"\b(?:(?:artificial|synthetic) (?:food )?colou?rs?(?:ing)?|tartrazine|sunset yellow(?: fcf)?|"
    r"(?:ins\s*|e[ -]?)(?:102|110))\b", re.I,
)
UNRESOLVED_ADDITIVE = re.compile(
    r"\b(?:additives?|flavou?rings?|seasoning|premix|blend|colou?r(?:s|ing)?|sul(?:ph|f)ites?|"
    r"(?:ins\s*|e[ -]?)\d{3}[a-z]?|\d{3}[a-z]?)\b|…|\.\.\.", re.I,
)
NEGATED_ADDITIVE = re.compile(
    r"\b(?:(?:no|without|free from|free of) (?:added )?(?:preservatives?|(?:artificial|synthetic) (?:food )?colou?r(?:s|ing)?)|"
    r"preservative[- ]free)\b", re.I,
)
NATURAL_COLOUR = re.compile(r"\bnatural (?:food )?colou?r(?:s|ing)?\b", re.I)
RDA_SOURCE = "https://fssai.gov.in/upload/advisories/2023/07/64ae49674ddb3Direction%20_regarding_extension%20of%20time-period%20for%20the%20compliance%20of%20RDA%202020_organized.pdf#page=9"
ADULT_RDA_LOW = Decimal("46")
ADULT_RDA_HIGH = Decimal("54")

SUGAR_CLAIMS = {"no added sugar", "no added sugars", "zero added sugar", "zero added sugars", "without added sugar", "without added sugars"}
SUGAR_INGREDIENT = re.compile(
    r"\b(?:sugar|sucrose|glucose|dextrose|fructose|maltose|honey|molasses|jaggery|gur|"
    r"corn syrup|rice syrup|maple syrup|agave syrup)\b"
)
SUGAR_CONTEXT = re.compile(r"\b(?:concentrated (?:fruit |[a-z]+ )?juice|(?:fruit |[a-z]+ )?juice concentrates?|fruit concentrates?|dried fruit paste|date paste|sweetened)\b")
NON_INGREDIENT_PHRASE = re.compile(
    r"\b(?:no|without|zero) added sugars?\b|\b(?:with )?no sugars?\b|"
    r"\b(?:sugars?[- ]free|free (?:from|of) sugars?|(?:naturally occurring|total|added) sugars?|sugar alcohols?)\b"
)
BASIS = {"per_100_g": "per 100 g", "per_100_ml": "per 100 mL", "per_serving": "per serving"}
ProductForm = Literal["solid", "liquid"]
FortificationMarking = Literal["both_present", "missing_required_marking"]


class ClaimRequest(BaseModel):
    claim: str | None = Field(default=None, min_length=1, max_length=160, pattern=r"\S")
    product_id: UUID | None = None
    label: LabelInput | None = None
    label_source: Literal["manual_label", "confirmed_ocr"] | None = None
    product_form: ProductForm | None = None
    fortification_marking: FortificationMarking | None = None

    @model_validator(mode="after")
    def validate_evidence_source(self) -> Self:
        if self.product_id is not None:
            if self.label is not None or self.label_source is not None:
                raise ValueError("Provide either a catalog product or a reviewed label.")
        elif self.label is None or self.label_source is None:
            raise ValueError("Provide a catalog product or a reviewed label and its source.")
        return self


class ClaimEvidence(BaseModel):
    field: str
    value: str


class ClaimResult(BaseModel):
    claim: str
    status: Literal["supported", "potential_discrepancy", "insufficient_evidence"]
    evidence: list[ClaimEvidence] = Field(default_factory=list)
    explanation: str
    reference: Reference | None = None
    additional_references: list[Reference] = Field(default_factory=list)
    ingredient_review: IngredientReview


NUTRIENT_CLAIMS = {
    "sugar free": ("total_sugars", "Total sugars", Decimal("0.5"), Decimal("0.5"), 9, "10"),
    "low fat": ("total_fat", "Total fat", Decimal("3"), Decimal("1.5"), 8, "2"),
}
NATURAL_REFERENCE = FSSAI.model_copy(update={
    "id": "fssai-natural", "url": FSSAI.url.replace("#page=4", "#page=14"),
    "locator": "Schedule V, item 1 (Natural)",
})
ORGANIC_REFERENCE = Reference(
    id="fssai-organic", title="FSSAI Organic Foods Regulations",
    url="https://jaivikbharat.fssai.gov.in/fssr-regulations.php", locator="Organic Foods Regulations, 2017",
)
FORTIFIED_REFERENCE = Reference(
    id="fssai-fortified-label", title="FSSAI Labelling and Display guidance",
    url="https://fssai.gov.in/upload/uploadfiles/files/FAQ_Labelling_Display_01_11_2023.pdf#page=6",
    locator="Schedule I, fortified food labelling, as explained in the FSSAI FAQ",
)


def check_claim(
    claim: str | None, label: LabelInput, product_form: ProductForm | None = None,
    fortification_marking: FortificationMarking | None = None,
) -> ClaimResult:
    entries = ingredient_entries(label.ingredients_text or "")
    review = scan_ingredients(label, entries)
    wording = " ".join(claim.split()) if claim else "Ingredient declaration"
    if claim is None:
        return ClaimResult(
            claim=wording, ingredient_review=review,
            status="potential_discrepancy" if review.issues else "insufficient_evidence",
            explanation="Review the ingredient findings below." if review.issues else
            "The ingredient screen does not establish compliance.",
        )
    result = evaluate_claim(wording, label, entries, review, product_form, fortification_marking)
    return ClaimResult.model_validate({**result, "ingredient_review": review})


def evaluate_claim(
    claim: str, label: LabelInput, entries: list[str], review: IngredientReview,
    product_form: ProductForm | None, fortification_marking: FortificationMarking | None,
) -> dict:
    normalized = normalize(claim)
    if normalized in NUTRIENT_CLAIMS:
        return check_content_claim(claim, normalized, label, product_form)
    if normalized in {"natural", "all natural", "100 natural", "made from natural ingredients"}:
        composite = len(entries) > 1 and not any(issue.kind in {"duplicate", "synonym"} for issue in review.issues)
        direct = normalized != "made from natural ingredients"
        return dict(
            claim=claim, reference=NATURAL_REFERENCE,
            status="potential_discrepancy" if direct and composite else "insufficient_evidence",
            evidence=[ClaimEvidence(field="Ingredients", value=label.ingredients_text)] if label.ingredients_text else [],
            explanation=(
                "The declaration lists multiple ingredients. Schedule V restricts describing a composite food itself as natural. Review the exact wording and its placement."
                if direct and composite else
                "Verify ingredient and additive origins, what was added, and the processing method against Schedule V. Review whether the wording describes the whole food, its ingredients, or a brand name."
            ),
        )
    if normalized in {"organic", "certified organic", "100 organic"}:
        return dict(
            claim=claim, status="insufficient_evidence", reference=ORGANIC_REFERENCE,
            explanation="Check the product and operator against the applicable organic certification and labelling requirements, including any exemption. Confirm the certification through the relevant scheme, such as NPOP or PGS-India.",
        )
    if normalized == "fortified" or normalized.startswith("fortified with "):
        markings = {
            "both_present": "Named fortificant and +F logo reported on the package",
            "missing_required_marking": "Named fortificant, +F logo, or both reported absent after reviewing the full pack",
        }
        missing = fortification_marking == "missing_required_marking"
        return dict(
            claim=claim, status="potential_discrepancy" if missing else "insufficient_evidence",
            reference=FORTIFIED_REFERENCE,
            evidence=[ClaimEvidence(field="Package markings", value=markings[fortification_marking])]
            if fortification_marking else [],
            explanation=(
                "If the product is fortified under the FSSAI regulations, review the missing label marking against Schedule I."
                if missing else
                "Check for the named fortificant and +F logo where the fortification regulations apply. Product-specific evidence is needed to assess the applicable standard and fortificant levels."
            ),
        )
    if normalized in PRESERVATIVE_CLAIMS:
        return check_additive(claim, label, PRESERVATIVE, "preservative")
    if normalized in COLOUR_CLAIMS:
        return check_additive(claim, label, ARTIFICIAL_COLOUR, "artificial colour")
    if normalized in PROTEIN_CLAIMS:
        return check_protein(claim, label)
    if normalized not in SUGAR_CLAIMS:
        return dict(
            claim=claim, status="insufficient_evidence",
            explanation="There is no label rule for the wording entered. Pick a claim from the suggestions.",
        )

    ingredients = (label.ingredients_text or "").strip()
    evidence = [ClaimEvidence(field="Ingredients", value=ingredients)] if ingredients else []
    added = []
    for panel in label.nutrition:
        for key, name in (("added_sugars", "Added sugars"), ("total_sugars", "Total sugars")):
            value = panel.values.get(key)
            if value is not None:
                evidence.append(ClaimEvidence(field=f"{name} ({BASIS[panel.basis]})", value=f"{value:g} g"))
                if key == "added_sugars":
                    added.append(value)

    declaration = NON_INGREDIENT_PHRASE.sub(" ", ingredients.casefold())
    match = SUGAR_INGREDIENT.search(declaration)
    if any(value > 0 for value in added):
        status = "potential_discrepancy"
        explanation = "The nutrition panel declares a positive amount of added sugars. Check the claim and panel on the same pack."
    elif match:
        status = "potential_discrepancy"
        explanation = f"The ingredient declaration mentions {match.group()}. Check how it is listed on the pack."
    elif not entries or not added:
        status = "insufficient_evidence"
        explanation = "The check needs both an ingredient list and an explicit added-sugars value. Total sugars alone cannot establish whether sugar was added."
    elif SUGAR_CONTEXT.search(declaration):
        status = "insufficient_evidence"
        explanation = "The label names an ingredient that needs more context to assess whether it was used in place of added sugar."
    else:
        status = "supported"
        explanation = "The label declares 0 g added sugars, and the ingredient list shows no clear added sugar in this check. This is a label-consistency finding."

    return dict(claim=claim, status=status, evidence=evidence, explanation=explanation, reference=FSSAI)


def check_content_claim(claim: str, normalized: str, label: LabelInput, product_form: ProductForm | None) -> dict:
    key, nutrient, solid, liquid, page, item = NUTRIENT_CLAIMS[normalized]
    reference = FSSAI.model_copy(update={
        "id": f"fssai-content-{key}", "url": FSSAI.url.replace("#page=4", f"#page={page}"),
        "locator": f"Schedule I, item {item} ({claim})",
    })
    if product_form is None:
        product_form = {"beverages": "liquid", "cereals": "solid", "biscuits": "solid",
                        "snacks": "solid"}.get(label.category)
    basis = {"solid": "per_100_g", "liquid": "per_100_ml"}.get(product_form)
    evidence = [ClaimEvidence(field=f"{nutrient} ({BASIS[panel.basis]})", value=f"{panel.values[key]:g} g")
                for panel in label.nutrition if panel.values.get(key) is not None]
    value = next((panel.values.get(key) for panel in label.nutrition if panel.basis == basis), None)
    status = "insufficient_evidence"
    explanation = "Confirm the food form and supply a directly declared value on the applicable per-100 g or per-100 mL basis."
    if basis is not None and value is not None:
        maximum = solid if product_form == "solid" else liquid
        status = "supported" if Decimal(str(value)) <= maximum else "potential_discrepancy"
        evidence.append(ClaimEvidence(field="FSSAI criterion", value=f"At most {maximum} g {BASIS[basis]}"))
        explanation = ("The declared amount meets the nutrient-content criterion on this basis." if status == "supported"
                       else "The declared amount exceeds the nutrient-content threshold on this basis.")
    return dict(claim=claim, status=status, evidence=evidence, explanation=explanation, reference=reference)


def check_additive(claim: str, label: LabelInput, pattern: re.Pattern[str], additive: str) -> dict:
    ingredients = (label.ingredients_text or "").strip()
    evidence = [ClaimEvidence(field="Ingredients", value=ingredients)] if ingredients else []
    declaration = NEGATED_ADDITIVE.sub(" ", ingredients)
    match = pattern.search(declaration)
    if match:
        status = "potential_discrepancy"
        explanation = f"The ingredient declaration lists “{match.group()}”, which may conflict with this claim."
    elif not re.search(r"[^\W\d_]", declaration) or declaration.strip().casefold() in {
        "unknown", "unavailable", "not available", "not provided", "n/a", "none",
    }:
        status = "insufficient_evidence"
        explanation = "A readable ingredient declaration is needed to check this claim."
    elif UNRESOLVED_ADDITIVE.search(NATURAL_COLOUR.sub(" ", declaration)):
        status = "insufficient_evidence"
        explanation = "The declaration contains a generic term, incomplete text, or an additive this check cannot classify."
    else:
        status = "supported"
        explanation = f"No declared {additive} was identified in the available ingredient list. The finding is limited to the label."

    return dict(
        claim=claim, status=status, explanation=explanation, evidence=evidence, reference=ADDITIVES_REFERENCE,
    )


def check_protein(claim: str, label: LabelInput) -> dict:
    evidence = []
    comparisons = []
    applicable = {"per_serving", "per_100_kcal"}
    # A weight declaration alone does not establish that the product is a solid.
    if label.category == "beverages":
        applicable.add("per_100_ml")
    elif label.category in ("cereals", "biscuits", "snacks"):
        applicable.add("per_100_g")

    fractions = {
        "per_100_g": Decimal("0.20"),
        "per_100_ml": Decimal("0.10"),
        "per_100_kcal": Decimal("0.10"),
        "per_serving": Decimal("0.20"),
    }
    unit_names = {**BASIS, "per_100_kcal": "per 100 kcal"}
    for panel in label.nutrition:
        protein = panel.values.get("protein")
        energy = panel.values.get("energy")
        basis = panel.basis
        if protein is None:
            continue
        evidence.append(ClaimEvidence(field=f"Declared protein ({BASIS[basis]})", value=f"{protein:g} g"))
        amount = Decimal(str(protein))
        if basis in applicable:
            comparisons.append((basis, amount))
        if energy is not None and energy > 0:
            calories = Decimal(str(energy))
            evidence.append(ClaimEvidence(field=f"Declared energy ({BASIS[basis]})", value=f"{energy:g} kcal"))
            comparisons.append(("per_100_kcal", amount * 100 / calories))

    for basis, amount in comparisons:
        low = ADULT_RDA_LOW * fractions[basis]
        high = ADULT_RDA_HIGH * fractions[basis]
        evidence.append(ClaimEvidence(
            field=f"Comparison {unit_names[basis]}",
            value=f"{amount:.5g} g compared with {low:g} to {high:g} g using the adult RDA references",
        ))

    if any(amount >= ADULT_RDA_HIGH * fractions[basis] for basis, amount in comparisons):
        status = "supported"
        explanation = "At least one declared basis meets the Schedule I high-protein criterion using both adult reference values (46 and 54 g/day)."
    elif label.category is not None and applicable <= {basis for basis, _ in comparisons} and all(
        amount < ADULT_RDA_LOW * fractions[basis] for basis, amount in comparisons
    ):
        status = "potential_discrepancy"
        explanation = "The declared protein falls below the Schedule I high-protein criterion on each applicable basis checked using both adult reference values."
    else:
        status = "insufficient_evidence"
        explanation = "The available values do not settle the claim across the adult reference values. Check for missing protein, serving, energy or product-form information."

    return dict(
        claim=claim, status=status, evidence=evidence, explanation=explanation, reference=PROTEIN_REFERENCE,
        additional_references=[Reference(
            id="icmr-nin-adult-protein", title="ICMR–NIN adult protein RDA", url=RDA_SOURCE, locator="Annexure IA",
        )],
    )
