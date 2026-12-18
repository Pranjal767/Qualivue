from .schemas import Basis, LabelInput, Reference, StandardComparison, StandardLimit, StandardValue

SCHEDULE_I = "https://www.fssai.gov.in/docs/food-law/regulations/Compendium_Advertising_Claims_Regulations_14_12_2022.pdf#page=9"
SOLID_CATEGORIES = {"cereals", "biscuits", "snacks"}

# Schedule I specifies sodium in g. Store its exact equivalent in mg,
# the unit used by the existing label data model.
BENCHMARKS = (
    ("total_sugars", "Low sugars", "g", 5, 2.5, "Schedule I, item 10 (Sugars, Low)"),
    ("sodium", "Low sodium", "mg", 120, 120, "Schedule I, item 13 (Sodium, Low)"),
)


def compare_standards(label: LabelInput) -> list[StandardComparison]:
    basis: Basis | None = None
    if label.category in SOLID_CATEGORIES:
        basis = "per_100_g"
    elif label.category == "beverages":
        basis = "per_100_ml"

    comparisons = []
    for nutrient, name, unit, solid_limit, liquid_limit, locator in BENCHMARKS:
        limits = [
            StandardLimit(basis="per_100_g", maximum=solid_limit),
            StandardLimit(basis="per_100_ml", maximum=liquid_limit),
        ]
        applicable = next((limit for limit in limits if limit.basis == basis), None)
        declared = [
            StandardValue(basis=panel.basis, amount=panel.values[nutrient])
            for panel in label.nutrition
            if panel.values.get(nutrient) is not None
        ]
        matched = next((value for value in declared if value.basis == basis), None)

        if applicable is None:
            status = "insufficient_evidence"
            explanation = "Confirm the product category to select the solid or liquid benchmark."
        elif matched is None:
            status = "insufficient_evidence"
            explanation = "The label does not declare this nutrient on the required basis. Compare per 100 g for solids or per 100 mL for liquids."
        elif matched.amount <= applicable.maximum:
            status = "meets_criterion"
            explanation = "The declared amount meets the stated low-content claim criterion."
        else:
            status = "discrepancy"
            explanation = "The declared amount exceeds the low-content claim threshold. This matters if the pack makes this claim."

        comparisons.append(StandardComparison(
            id=nutrient, name=name, category=label.category, unit=unit,
            limits=[applicable] if applicable else limits, declared=declared,
            status=status, explanation=explanation,
            reference=Reference(id=f"schedule-i-{nutrient}", title="FSSAI Advertising and Claims Regulations",
                                url=SCHEDULE_I, locator=locator),
        ))
    return comparisons
