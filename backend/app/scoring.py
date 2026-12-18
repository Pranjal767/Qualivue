import re

from .schemas import (
    Assessment, ChildGuidance, IngredientFinding, Ingredients, LabelInput,
    NutritionPanel, Provenance, Rating, Reason, Reference,
)

VERSION = "qualivue-1"
NIN = Reference(
    id="nin-15", title="ICMR–NIN Dietary Guidelines for Indians",
    url="https://www.nin.res.in/dietaryguidelines/pdfjs/locale/DGI24thJune2024fin.pdf",
    locator="Guideline 15, nutrients of concern",
)
FSSAI = Reference(
    id="fssai-label", title="FSSAI Labelling and Display Regulations",
    url="https://fssai.gov.in/food-law/regulations/amendments/labelling-display",
    locator="Labelling and Display Regulations and amendments",
)
# Talk4Food comparison bands. They are product heuristics, separate from NIN guidance.
BANDS = {
    "per_100_g": {"total_sugars": (5, 15), "saturated_fat": (1.5, 5), "sodium": (120, 500)},
    "per_100_ml": {"total_sugars": (2.5, 7.5), "saturated_fat": (0.75, 2.5), "sodium": (60, 200)},
}
NAMES = {
    "total_sugars": ("Total sugars", "g"),
    "saturated_fat": ("Saturated fat", "g"),
    "sodium": ("Sodium", "mg"),
}


def scoring_panel(label: LabelInput) -> NutritionPanel | None:
    if label.category is None:
        return None
    basis = "per_100_ml" if label.category == "beverages" else "per_100_g"
    direct = next((panel for panel in label.nutrition if panel.basis == basis), None)
    if direct is not None:
        return direct

    unit = "ml" if basis == "per_100_ml" else "g"
    for panel in label.nutrition:
        size = panel.serving_size
        if panel.basis == "per_serving" and size and size.unit == unit:
            return NutritionPanel.model_construct(
                basis=basis, serving_size=None,
                values={
                    key: value * 100 / size.value if value is not None else None
                    for key, value in panel.values.items()
                },
            )
    return None


def ingredient_analysis(label: LabelInput) -> Ingredients:
    text = label.ingredients_text
    findings = []
    if text and re.search(r"\b(sugar|glucose syrup|invert syrup|jaggery|honey|dextrose)\b", text, re.I):
        findings.append(IngredientFinding(
            code="sweetening_ingredient", label="Sweetening ingredient listed",
            explanation="A sweetening ingredient appears in the list. Use the nutrition panel to check the declared quantity.",
            reference_ids=[FSSAI.id],
        ))
    if text and re.search(r"\b(preservative|preservatives|emulsifier|emulsifiers|colours?|colors?|stabili[sz]ers?)\b", text, re.I):
        findings.append(IngredientFinding(
            code="additive_class", label="Additive class listed",
            explanation="The label names an additive class. Check the package for the specific additive and its declared purpose.",
            reference_ids=[FSSAI.id],
        ))
    return Ingredients(text=text, allergens_text=label.allergens_text, findings=findings)


def assess(label: LabelInput, provenance: Provenance) -> Assessment:
    panel = scoring_panel(label)
    missing = []
    reasons = []
    points = 0
    elevated = False

    if label.category is None:
        missing.append("category")
    if panel is None:
        missing.append("standardized_nutrition")
    else:
        basis_label = "100 mL" if panel.basis == "per_100_ml" else "100 g"
        for nutrient, (lower, upper) in BANDS[panel.basis].items():
            value = panel.values.get(nutrient)
            if value is None:
                missing.append(nutrient)
                continue
            penalty = 2 if value >= upper else int(value > lower)
            points += penalty
            elevated |= penalty == 2
            name, unit = NAMES[nutrient]
            band = ("lower", "middle", "upper")[penalty]
            reasons.append(Reason(
                code=nutrient, message=f"{name}: {value:.3g} {unit} per {basis_label}. Talk4Food {band} band.",
                reference_ids=[],
            ))

    if missing:
        rating = Rating(status="insufficient_data", rubric_version=VERSION, reasons=reasons)
        guidance = ChildGuidance(
            status="insufficient_data", summary="More label information is needed for a child nutrition note.",
            reasons=[],
        )
    else:
        stars = (5, 4, 4, 3, 2, 2, 1)[points]
        rating = Rating(status="rated", stars=stars, rubric_version=VERSION, reasons=reasons)
        summary = (
            "Consider this an occasional option. At least one measured nutrient falls in the upper Talk4Food band."
            if elevated else
            "The measured nutrients fall below the upper Talk4Food bands. Check the portion and allergen declaration for your family."
        )
        guidance = ChildGuidance(
            status="limit_frequency" if elevated else "general_guidance",
            scope="General guidance for school-age children",
            summary=summary,
            reasons=[Reason(
                code="dietary_context",
                message="ICMR–NIN recommends minimizing foods high in fat, sugar and salt.",
                reference_ids=[NIN.id],
            )],
        )

    panels = list(label.nutrition)
    if panel is not None and all(item.basis != panel.basis for item in panels):
        panels.append(panel)

    return Assessment(
        nutrition=panels, ingredients=ingredient_analysis(label), rating=rating,
        child_guidance=guidance, missing_fields=missing, provenance=[provenance],
        references=[NIN, FSSAI],
    )
