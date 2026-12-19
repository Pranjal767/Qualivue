import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import LabelInput
from seeds.load import ResearchCatalogConflict, load_research_catalog, seed_research_catalog


class ResearchCatalogDatabase:
    def __init__(self):
        self.products = load_research_catalog()

    def find_products(self, *, category=None, terms=(), brand="", barcode=None, limit):
        matches = []
        for product in self.products:
            if category and product.category != category:
                continue
            if brand and (product.brand or "").casefold() != brand.casefold():
                continue
            if barcode and product.barcode != barcode:
                continue
            searchable = " ".join((product.name, product.category_name or "", product.product_code or "")).casefold()
            if all(term.casefold() in searchable for term in terms):
                matches.append(product)
        return matches[:limit]

    def get_product_by_code(self, product_code):
        return next((item for item in self.products if item.product_code == product_code), None)

    def get_product(self, product_id):
        return next((item for item in self.products if item.id == product_id), None)

    def find_recipes(self, category):
        return []

    def save_products(self, products):
        return None


class SeedDatabase:
    def __init__(self):
        self.products = []

    def find_research_products(self, product_codes):
        return [product for product in self.products if product.product_code in product_codes]

    def insert_products(self, products):
        self.products.extend(products)


class ResearchCatalogDataTests(unittest.TestCase):
    def test_seed_data_preserves_catalogue_ids_and_does_not_import_auto_candidates(self):
        products = load_research_catalog()
        self.assertEqual(len(products), 40)
        self.assertEqual(
            [item.product_code for item in products],
            [f"TF-P{index:03d}" for index in range(1, 41)],
        )
        self.assertEqual(products[0].name, "Paneer")
        self.assertEqual(products[0].category_name, "Dairy")
        self.assertEqual(products[0].category, "dairy")
        self.assertEqual(products[0].label.ingredients_text, None)
        self.assertEqual(products[0].label.nutrition, [])
        self.assertTrue(all(
            not source.id or not source.id.startswith("AUTO-")
            for product in products for source in product.research_data.sources
        ))
        self.assertTrue(all(product.research_data.sources == [] for product in products[10:]))

    def test_seed_inserts_missing_rows_and_preserves_existing_research(self):
        database = SeedDatabase()
        self.assertEqual(seed_research_catalog(database), (40, 0))
        existing_label = LabelInput(name="Paneer", ingredients_text="User-confirmed package text")
        database.products[0] = database.products[0].model_copy(update={"label": existing_label})

        self.assertEqual(seed_research_catalog(database), (0, 40))
        self.assertEqual(database.products[0].label.ingredients_text, "User-confirmed package text")

    def test_seed_stops_on_existing_identity_conflict(self):
        database = SeedDatabase()
        original = load_research_catalog()[0]
        database.products = [original.model_copy(update={"name": "Unexpected existing name"})]

        with self.assertRaises(ResearchCatalogConflict):
            seed_research_catalog(database)
        self.assertEqual(len(database.products), 1)
        self.assertEqual(database.products[0].name, "Unexpected existing name")

    def test_api_search_categories_and_product_code_deep_link(self):
        database = ResearchCatalogDatabase()
        with patch.dict(os.environ, {"OFF_ENABLED": "false"}):
            with patch("app.main.open_catalog_database", return_value=database):
                with TestClient(app) as client:
                    categories = client.get("/api/v1/categories").json()
                    self.assertIn({"slug": "dairy", "name": "Dairy"}, categories)
                    self.assertIn({"slug": "pulses-and-flours", "name": "Pulses and flours"}, categories)

                    filtered = client.get("/api/v1/archive/products", params={"category": "dairy"}).json()
                    self.assertEqual(len(filtered["items"]), 6)
                    self.assertTrue(all(item["category"] == "dairy" for item in filtered["items"]))
                    self.assertEqual(
                        [item["product_code"] for item in filtered["items"]],
                        ["TF-P001", "TF-P002", "TF-P003", "TF-P030", "TF-P031", "TF-P032"],
                    )

                    searched = client.get("/api/v1/archive/products", params={"q": "TF-P001"}).json()
                    self.assertEqual([item["product_code"] for item in searched["items"]], ["TF-P001"])

                    detail_response = client.get("/api/v1/archive/products/TF-P001")
                    self.assertEqual(detail_response.status_code, 200)
                    detail = detail_response.json()
                    self.assertEqual(detail["product"]["product_code"], "TF-P001")
                    self.assertEqual(detail["product"]["name"], "Paneer")
                    self.assertEqual(detail["assessment"]["rating"]["status"], "insufficient_data")
                    self.assertEqual(detail["assessment"]["standards"], [])
                    for field, collection in [("standard_count", "standards"), ("evidence_count", "evidence")]:
                        self.assertEqual(searched["items"][0][field], len(detail["research"][collection]))
                    self.assertEqual(filtered["items"][-1]["evidence_count"], 0)
                    self.assertTrue(detail["research"]["standards"])
                    self.assertTrue(detail["research"]["evidence"])
                    self.assertTrue(all(
                        not revision.startswith("AUTO-")
                        for item in detail["research"]["standards"] + detail["research"]["evidence"]
                        for revision in item["source_revision_ids"]
                    ))

    def test_catalogue_records_keep_separate_verification_and_publication_fields(self):
        paneer = load_research_catalog()[0]
        evidence = paneer.research_data.evidence[0]
        self.assertEqual(evidence.raw["verification_status"], "VERIFIED_PRIMARY_SOURCE")
        self.assertEqual(evidence.raw["publication_status"], "published")
        self.assertEqual(evidence.source_verification_status, None)
        self.assertEqual(evidence.evidence_verification_status, "VERIFIED_PRIMARY_SOURCE")
        self.assertTrue(all(source.source_verification_status for source in paneer.research_data.sources))


if __name__ == "__main__":
    unittest.main()
