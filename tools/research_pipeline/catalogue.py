from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


_CATALOGUE_ROW = re.compile(
    r"^\|\s*(TF-P\d{3})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$"
)

_ALIASES: dict[str, tuple[str, ...]] = {
    "TF-P001": ("chhena", "chhana"),
    "TF-P002": ("doodh",),
    "TF-P003": ("clarified butter",),
    "TF-P004": ("shahad",),
    "TF-P005": ("haldi",),
    "TF-P006": ("lal mirch", "red chili powder"),
    "TF-P007": ("sarson oil", "mustard seed oil"),
    "TF-P008": ("basmati",),
    "TF-P009": ("gram flour", "chickpea flour"),
    "TF-P010": ("fruit juice", "packaged juice"),
    "TF-P011": ("surajmukhi oil",),
    "TF-P012": ("peanut oil", "moongphali oil"),
    "TF-P013": ("nariyal oil",),
    "TF-P014": ("til oil", "sesame seed oil"),
    "TF-P015": ("dhania powder", "coriander powder"),
    "TF-P016": ("jeera", "cumin"),
    "TF-P017": ("kali mirch", "black peppercorn"),
    "TF-P018": ("kesar", "saffron"),
    "TF-P019": ("hing", "asafoetida"),
    "TF-P020": ("atta", "whole wheat flour"),
    "TF-P021": ("non basmati rice",),
    "TF-P022": ("arhar dal", "pigeon pea"),
    "TF-P023": ("split chickpea",),
    "TF-P024": ("moong dal", "mung bean"),
    "TF-P025": ("urad dal", "black gram"),
    "TF-P026": ("masoor dal", "red lentil"),
    "TF-P027": ("table sugar", "sucrose"),
    "TF-P028": ("gur", "unrefined cane sugar"),
    "TF-P029": ("iodized salt", "table salt"),
    "TF-P030": ("dahi", "yogurt"),
    "TF-P031": ("makhan",),
    "TF-P032": ("mawa", "khoya"),
    "TF-P033": ("bread loaf",),
    "TF-P034": ("sweet biscuits", "cookies"),
    "TF-P035": ("instant noodles",),
    "TF-P036": ("potato crisps",),
    "TF-P037": ("chai", "black tea"),
    "TF-P038": ("coffee powder",),
    "TF-P039": ("bottled water", "packaged water"),
    "TF-P040": ("hen eggs",),
}


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    category: str
    aliases: tuple[str, ...]
    ordinal: int
    batch: int

    @property
    def search_terms(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


def _batch_for_ordinal(ordinal: int) -> int:
    if ordinal <= 5:
        return 1
    if ordinal <= 10:
        return 2
    return 3 + (ordinal - 11) // 10


def load_catalogue(path: Path, expected_count: int = 40) -> tuple[Product, ...]:
    """Load the curated Markdown catalogue without consulting the demo catalog."""
    products: list[Product] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _CATALOGUE_ROW.fullmatch(line.strip())
        if not match:
            continue
        product_id, name, category = (value.strip() for value in match.groups())
        ordinal = len(products) + 1
        expected_id = f"TF-P{ordinal:03d}"
        if product_id != expected_id:
            raise ValueError(
                f"Catalogue order mismatch: expected {expected_id}, got {product_id}."
            )
        products.append(
            Product(
                id=product_id,
                name=name,
                category=category,
                aliases=_ALIASES.get(product_id, ()),
                ordinal=ordinal,
                batch=_batch_for_ordinal(ordinal),
            )
        )

    if len(products) != expected_count:
        raise ValueError(
            f"Expected {expected_count} catalogue products, found {len(products)}."
        )
    if len({product.id for product in products}) != len(products):
        raise ValueError("Catalogue contains duplicate product IDs.")
    return tuple(products)


def product_slug(product: Product) -> str:
    value = product.name.casefold().replace("&", " and ")
    value = re.sub(r"[()]", " ", value)
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")
