import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv

from app.catalog import Catalog
from app.database import DatabaseConfigurationError, DatabaseUnavailable, open_catalog_database
from app.schemas import (
    LabelInput, ProductResearch, ProductSnapshot, RESEARCH_CATEGORY_NAMES,
    ResearchEvidence, ResearchSource, ResearchStandard,
)


ROOT = Path(__file__).resolve().parents[2]
RESEARCH_FOLDER_ALIASES = {"Turmeric powder": "turmeric"}


def _read_rows(path: Path, *, required: bool = False) -> list[dict]:
    if not path.exists():
        if required:
            raise FileNotFoundError(f"Required research file is missing: {path}")
        return []
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{path} must contain a JSON array of records.")
    return rows


def _string(value) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _valid_source_url(value) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        _ = parsed.port
    except ValueError:
        return None
    if (
        any(character.isspace() for character in value)
        or parsed.scheme not in ("http", "https")
        or not parsed.hostname or parsed.username or parsed.password
    ):
        return None
    return value


def _revision_ids(row: dict) -> list[str]:
    revisions = row.get("source_revision_ids", row.get("source_revision_id"))
    if isinstance(revisions, str):
        return [revisions]
    if isinstance(revisions, list):
        return [item for item in revisions if isinstance(item, str)]
    return []


def _source_record(row: dict) -> ResearchSource:
    return ResearchSource(
        id=_string(row.get("id")),
        title=_string(row.get("title")),
        source_type=_string(row.get("source_type")),
        url=_valid_source_url(row.get("url")),
        publication_date=_string(row.get("publication_date") or row.get("published_on")),
        retrieved_at=_string(row.get("retrieved_at")),
        source_verification_status=_string(
            row.get("source_verification_status") or row.get("verification_status")
        ),
        evidence_verification_status=_string(row.get("evidence_verification_status")),
        publication_status=_string(row.get("publication_status")),
        raw=row,
    )


def _standard_record(row: dict) -> ResearchStandard:
    return ResearchStandard(
        id=_string(row.get("id")),
        issuer=_string(row.get("issuer")),
        title=_string(row.get("document_title") or row.get("title")),
        section=_string(row.get("section")),
        source_revision_ids=_revision_ids(row),
        source_verification_status=_string(row.get("source_verification_status")),
        evidence_verification_status=_string(
            row.get("evidence_verification_status") or row.get("verification_status")
        ),
        publication_status=_string(row.get("publication_status")),
        raw=row,
    )


def _evidence_record(row: dict) -> ResearchEvidence:
    laboratory = row.get("laboratory")
    if isinstance(laboratory, dict):
        laboratory = laboratory.get("name")
    return ResearchEvidence(
        id=_string(row.get("id")),
        evidence_type=_string(row.get("evidence_type")),
        subject=_string(row.get("subject")),
        source_revision_ids=_revision_ids(row),
        report_date=_string(row.get("report_date")),
        laboratory=_string(laboratory),
        source_verification_status=_string(row.get("source_verification_status")),
        evidence_verification_status=_string(
            row.get("evidence_verification_status") or row.get("verification_status")
        ),
        publication_status=_string(row.get("publication_status")),
        finding=_string(row.get("finding")),
        interpretation=_string(row.get("interpretation")),
        raw=row,
    )


def load_research_catalog() -> list[ProductSnapshot]:
    catalogue = ROOT / "docs" / "research" / "PRODUCT-CATALOGUE.md"
    products = []
    category_slugs = {name: slug for slug, name in RESEARCH_CATEGORY_NAMES.items()}
    for line in catalogue.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"\|\s*(TF-P\d{3})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|", line)
        if not match:
            continue
        code, name, category_name = match.groups()
        category = category_slugs.get(category_name)
        if not category:
            raise ValueError(f"Unknown research category for {code}: {category_name}")
        slug = RESEARCH_FOLDER_ALIASES.get(
            name, re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-"),
        )
        batch_matches = sorted((ROOT / "docs" / "research").glob(f"batch-*/{slug}"))
        legacy_folder = ROOT / "docs" / "research" / slug
        folder = batch_matches[0] if batch_matches else legacy_folder
        if len(batch_matches) > 1:
            raise ValueError(f"Multiple batch folders found for {code}: {slug}")
        if not folder.is_dir():
            raise FileNotFoundError(f"Research directory is missing for {code}: {folder}")

        source_rows = [
            row for row in _read_rows(folder / "sources.json", required=True)
            if not str(row.get("id", "")).startswith("AUTO-")
        ]
        research = ProductResearch(
            standards=[_standard_record(row) for row in _read_rows(folder / "standards.json")],
            evidence=[_evidence_record(row) for row in _read_rows(folder / "evidence.json")],
            sources=[_source_record(row) for row in source_rows],
        )
        products.append(ProductSnapshot(
            id=uuid5(NAMESPACE_URL, f"talk4food:research:{code}"),
            source="talk4food_research",
            source_key=code,
            product_code=code,
            name=name,
            category=category,
            category_name=category_name,
            label=LabelInput(name=name),
            fetched_at=datetime.now(timezone.utc),
            research_data=research,
        ))

    expected_codes = [f"TF-P{index:03d}" for index in range(1, 41)]
    actual_codes = [product.product_code for product in products]
    if actual_codes != expected_codes:
        raise ValueError("The research catalogue must contain TF-P001 through TF-P040 in canonical order.")
    return products


class ResearchCatalogConflict(Exception):
    pass


def seed_research_catalog(database) -> tuple[int, int]:
    products = load_research_catalog()
    expected = {product.product_code: product for product in products}
    existing = database.find_research_products(list(expected))
    conflicts = [
        product.product_code
        for product in existing
        if product.product_code not in expected
        or product.source_key != product.product_code
        or product.name != expected[product.product_code].name
        or product.category != expected[product.product_code].category
        or product.category_name != expected[product.product_code].category_name
    ]
    if conflicts:
        raise ResearchCatalogConflict(
            "Existing research catalogue identity differs for: " + ", ".join(sorted(conflicts))
        )

    existing_codes = {product.product_code for product in existing}
    missing = [product for product in products if product.product_code not in existing_codes]
    database.insert_products(missing)
    return len(missing), len(existing)


def main():
    parser = argparse.ArgumentParser(description="Verify or seed the Supabase catalog.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true", help="Verify catalog reads without changing any data.")
    action.add_argument(
        "--research-catalog", action="store_true",
        help="Idempotently seed the 40-product research catalogue from docs/research/.",
    )
    args = parser.parse_args()
    load_dotenv()
    try:
        database = open_catalog_database()
        if database is None:
            raise DatabaseConfigurationError("Set SUPABASE_URL and SUPABASE_SECRET_KEY in backend/.env.")
        if args.check:
            database.find_products(limit=1)
            database.find_recipes("cereals")
            print("Supabase catalog and recipe reads verified.")
            return

        if args.research_catalog:
            inserted, preserved = seed_research_catalog(database)
            print(f"Inserted {inserted} research catalogue products; preserved {preserved} existing records.")
            return

        catalog = Catalog(None, live_enabled=False)
        products = list(catalog.demo_products.values())
        database.save_products(products)
        database.save_recipes(catalog.demo_recipes)
        print(f"Seeded {len(products)} product variants and {len(catalog.demo_recipes)} recipes.")
    except (DatabaseConfigurationError, DatabaseUnavailable, ResearchCatalogConflict) as exc:
        parser.exit(status=1, message=f"{exc}\n")


if __name__ == "__main__":
    main()
