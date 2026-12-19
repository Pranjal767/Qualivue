import re
import unicodedata
from collections import defaultdict
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from .schemas import LabelInput, Reference

LABELLING = Reference(
    id="fssai-ingredient-declaration",
    title="FSSAI Labelling and Display Regulations",
    url="https://stg-old.fssai.gov.in/upload/uploadfiles/files/Comp_Labelling%20Display_Version%20VIII_09_09_2025.pdf#page=8",
    locator="Regulation 5(2), list of ingredients",
)
HONEY = Reference(
    id="fssai-honey-added-ingredients",
    title="FSSAI Food Products Standards and Food Additives Regulations",
    url="https://fssai.gov.in/upload/uploadfiles/files/Chapter%202_8%20%28Sweetening%20agents%20including%20Honey%29.pdf#page=4",
    locator="Regulation 2.8.3(1)(IV), honey sold as such",
)
ALIASES = {
    "sucrose": "sugar", "table sugar": "sugar",
    "dextrose": "glucose", "d glucose": "glucose",
    "table salt": "salt", "sodium chloride": "salt",
    "gur": "jaggery", "ghi": "ghee",
}
PLACEHOLDERS = {"unknown", "unavailable", "not available", "not provided", "n a", "none"}
PERCENTAGE = re.compile(r"\s*(?:\(\s*(\d+(?:\.\d+)?)\s*%\s*\)|(\d+(?:\.\d+)?)\s*%)$")


def normalize(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


class IngredientIssue(BaseModel):
    kind: Literal["duplicate", "synonym", "inconsistent_declaration", "category_mismatch"]
    entries: list[str]
    explanation: str
    reference: Reference | None = None


class ReviewedIngredient(BaseModel):
    declared: str
    normalized: str


class IngredientReview(BaseModel):
    ingredients: list[ReviewedIngredient] = Field(default_factory=list)
    status: Literal["reviewed", "insufficient_evidence"]
    issues: list[IngredientIssue] = Field(default_factory=list)


def ingredient_entries(text: str) -> list[str]:
    """Read top-level entries and preserve compound ingredient declarations."""
    text = re.sub(r"^\s*(?:list of )?ingredients?\s*:\s*", "", text, flags=re.I)
    entries = []
    brackets = []
    start = 0
    for index, char in enumerate(text):
        if char in "([":
            brackets.append(")" if char == "(" else "]")
        elif char in ")]":
            if not brackets or brackets.pop() != char:
                return []
        elif char in ",;\n" and not brackets:
            if char == "," and re.match(r"\d,\d", text[max(0, index - 1):index + 2]):
                continue
            entries.append(text[start:index].strip())
            start = index + 1
    if brackets:
        return []
    entries.append(text[start:].strip())
    return [entry for entry in entries if entry and normalize(entry) not in PLACEHOLDERS]


def scan_ingredients(label: LabelInput, entries: list[str]) -> IngredientReview:
    if not entries:
        return IngredientReview(status="insufficient_evidence")
    reviewed = []
    grouped = defaultdict(list)
    quantities = []
    for entry in entries:
        percentage = PERCENTAGE.search(entry)
        name = normalize(entry[:percentage.start()] if percentage else entry)
        canonical = ALIASES.get(name, name)
        amount = Decimal(percentage[1] or percentage[2]) if percentage else None
        reviewed.append(ReviewedIngredient(declared=entry, normalized=canonical))
        grouped[canonical].append((entry, name, amount))
        if amount is not None:
            quantities.append((entry, amount))

    issues = []
    for items in grouped.values():
        if len(items) < 2:
            continue
        originals = [entry for entry, _, _ in items]
        synonymous = len({name for _, name, _ in items}) > 1
        issues.append(IngredientIssue(
            kind="synonym" if synonymous else "duplicate", entries=originals,
            explanation="These entries use equivalent ingredient names." if synonymous else
            "The same ingredient name appears more than once at the top level.",
        ))
        if len({amount for _, _, amount in items if amount is not None}) > 1:
            issues.append(IngredientIssue(
                kind="inconsistent_declaration", entries=originals,
                explanation="These equivalent entries list different percentages. Check how they are grouped on the pack.",
            ))

    # Compare explicit percentages at the same nesting level. Sub-ingredient amounts use a different basis.
    for (first, first_amount), (second, second_amount) in zip(quantities, quantities[1:]):
        if second_amount > first_amount:
            issues.append(IngredientIssue(
                kind="inconsistent_declaration", entries=[first, second], reference=LABELLING,
                explanation="The later ingredient has a higher declared percentage. Check that both amounts use the same basis and that declaration order applies.",
            ))

    if normalize(label.name or "") in {"honey", "pure honey"}:
        additions = [entry for name, items in grouped.items() if name in {
            "sugar", "glucose", "glucose syrup", "corn syrup", "rice syrup", "water", "jaggery",
        } for entry, _, _ in items]
        if additions:
            issues.append(IngredientIssue(
                kind="category_mismatch", entries=additions, reference=HONEY,
                explanation="If this pack is sold as honey, these declared additions warrant review under the honey standard.",
            ))
    return IngredientReview(status="reviewed", issues=issues, ingredients=reviewed)
