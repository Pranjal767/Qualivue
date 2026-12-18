import re
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

import httpx
from pydantic import ValidationError

from .schemas import CategorySlug, LabelInput, MarketEvidence, NutritionPanel, ProductSnapshot

CATEGORIES = {
    "cereals": ("Breakfast cereals", "en:breakfast-cereals"),
    "biscuits": ("Biscuits", "en:biscuits-and-cakes"),
    "snacks": ("Savoury snacks", "en:salty-snacks"),
    "beverages": ("Beverages", "en:beverages"),
}
FIELDS = ",".join((
    "code", "product_name", "product_name_en", "brands", "quantity", "categories_tags", "countries_tags",
    "image_front_small_url", "ingredients_text", "ingredients_text_en",
    "allergens", "allergens_tags", "nutriments", "serving_size", "serving_quantity",
    "serving_quantity_unit",
))
NUTRIENTS = {
    "energy": "energy-kcal", "protein": "proteins", "carbohydrate": "carbohydrates",
    "total_sugars": "sugars", "added_sugars": "added-sugars", "total_fat": "fat",
    "saturated_fat": "saturated-fat", "trans_fat": "trans-fat",
    "fibre": "fiber", "sodium": "sodium",
}
BASE_URL = "https://world.openfoodfacts.org"
BARCODE = re.compile(r"\d{8,14}$")


def product_id(source: str, key: str):
    return uuid5(NAMESPACE_URL, f"https://qualivue.app/catalog/{source}/{key}")


def read_text(data: dict, key: str, limit: int = 160) -> str | None:
    value = data.get(key)
    return value.strip()[:limit] or None if isinstance(value, str) else None


def number(value, multiplier: float = 1):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        parsed = float(value) * multiplier
    except ValueError:
        return None
    return round(parsed, 6) if 0 <= parsed < float("inf") else None


def normalize(raw: dict, category_hint: CategorySlug | None) -> ProductSnapshot | None:
    code = str(raw.get("code", ""))
    name = read_text(raw, "product_name_en") or read_text(raw, "product_name")
    if not name or not BARCODE.fullmatch(code):
        return None

    tags = raw.get("categories_tags") or []
    category = next((slug for slug, (_, tag) in CATEGORIES.items() if tag in tags), category_hint)
    values = raw.get("nutriments") or {}
    nutrition = []
    if isinstance(values, dict):
        bases = [("per_serving", "serving")]
        if category:
            basis = "per_100_ml" if category == "beverages" else "per_100_g"
            bases.insert(0, (basis, "100g"))
        elif raw.get("serving_quantity_unit") in ("g", "ml"):
            unit = raw["serving_quantity_unit"]
            bases.insert(0, ("per_100_ml" if unit == "ml" else "per_100_g", "100g"))
        serving_quantity = number(raw.get("serving_quantity"))
        serving_unit = raw.get("serving_quantity_unit")
        serving_size = (
            {"value": serving_quantity, "unit": serving_unit}
            if serving_quantity and serving_unit in ("g", "ml") else None
        )
        for basis, suffix in bases:
            mapped = {
                nutrient: number(values.get(f"{field}_{suffix}"), 1000 if nutrient == "sodium" else 1)
                for nutrient, field in NUTRIENTS.items()
            }
            if any(value is not None for value in mapped.values()):
                try:
                    nutrition.append(NutritionPanel(
                        basis=basis, values=mapped,
                        serving_size=serving_size if basis == "per_serving" else None,
                    ))
                except ValidationError:
                    # Upstream records can contain impossible measurements. Keep other label data.
                    continue

    label = LabelInput(
        name=name, category=category, nutrition=nutrition,
        ingredients_text=read_text(raw, "ingredients_text_en", 6000) or read_text(raw, "ingredients_text", 6000),
        allergens_text=read_text(raw, "allergens", 1000),
    )
    image_url = read_text(raw, "image_front_small_url", 1000)
    source_url = f"{BASE_URL}/product/{code}"
    fetched_at = datetime.now(timezone.utc)
    raw_countries = raw.get("countries_tags")
    country_tags = sorted({
        tag for tag in raw_countries
        if isinstance(tag, str) and re.fullmatch(r"en:[a-z0-9][a-z0-9-]*", tag)
        and tag not in ("en:world", "en:unknown")
    }) if isinstance(raw_countries, list) else []
    market = MarketEvidence(
        country_tags=country_tags, source="open_food_facts", verification_status="source_reported",
        source_url=source_url, observed_at=fetched_at,
    ) if country_tags else None
    return ProductSnapshot(
        id=product_id("open_food_facts", code), source="open_food_facts", source_key=code,
        barcode=code, name=name, brand=read_text(raw, "brands"), variant=read_text(raw, "quantity"),
        category=category, image_url=image_url if image_url and image_url.startswith("https://images.openfoodfacts.org/") else None,
        source_url=source_url, label=label, fetched_at=fetched_at, market=market,
    )


async def search(
    client: httpx.AsyncClient, q: str, category: CategorySlug | None, brand: str, page: int, page_size: int,
    *, india_only: bool = False,
):
    params = {"fields": FIELDS}
    if BARCODE.fullmatch(q):
        response = await client.get(f"{BASE_URL}/api/v2/product/{q}.json", params=params)
        if response.status_code == 404:
            return [], False
        response.raise_for_status()
        raw_product = response.json().get("product")
        records = [raw_product] if isinstance(raw_product, dict) and page == 1 else []
        has_more = False
    else:
        params.update({"page": page, "page_size": page_size})
        tag_filters = []
        if category:
            tag_filters.append(("categories", CATEGORIES[category][1]))
        if brand:
            tag_filters.append(("brands", brand))
        if india_only:
            tag_filters.append(("countries", "en:india"))

        endpoint = "/api/v2/search"
        if q:
            # The v2 endpoint handles structured filters but not keyword search.
            endpoint = "/cgi/search.pl"
            params.update({"search_terms": q, "search_simple": 1, "action": "process", "json": 1})
            for index, (key, value) in enumerate(tag_filters):
                params.update({f"tagtype_{index}": key, f"tag_contains_{index}": "contains", f"tag_{index}": value})
        else:
            params.update({f"{key}_tags": value for key, value in tag_filters})
        response = await client.get(f"{BASE_URL}{endpoint}", params=params)
        response.raise_for_status()
        payload = response.json()
        records = payload.get("products") or []
        count = number(payload.get("count"))
        has_more = page * page_size < count if count is not None else len(records) == page_size

    snapshots = {}
    for raw in records:
        if not isinstance(raw, dict):
            continue
        snapshot = normalize(raw, None if BARCODE.fullmatch(q) else category)
        if snapshot is None or (category and snapshot.category != category):
            continue
        if brand and (snapshot.brand or "").casefold() != brand.casefold():
            continue
        previous = snapshots.get(snapshot.id)
        if previous is None or (snapshot.in_india_market and not previous.in_india_market):
            snapshots[snapshot.id] = snapshot
    return list(snapshots.values()), has_more
