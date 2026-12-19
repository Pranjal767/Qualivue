from datetime import date
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.food_safety import LookupTerms, OfficialRecord, SourceResult, lookup
from app.main import app


class FoodSafetyTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", {"SUPABASE_URL": "", "SUPABASE_SECRET_KEY": "", "OFF_ENABLED": "false"}))
        self.client = self.enterContext(TestClient(app))

    def search(self, **terms):
        response = self.client.post("/api/v1/food-safety/records", json=terms)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_real_match_displays_official_source_and_preserves_missing_fields(self):
        result = self.search(product="Pran choco bean toffee")
        self.assertEqual(result["status"], "match_found")
        record, = result["records"]
        self.assertEqual(record["id"], "NCC202500049373")
        self.assertEqual(record["published_on"], "2025-06-13")
        self.assertTrue(record["source_url"].startswith("https://fira.fssai.gov.in/"))
        self.assertEqual(record["batches"], [])
        self.assertIsNone(record["manufacturer"])

    def test_no_match_is_scoped_to_reviewed_records(self):
        result = self.search(product="No such product in this index")
        self.assertEqual(result["status"], "no_match")
        self.assertIn("reviewed records", result["explanation"])
        self.assertEqual(result["records"], [])

    def test_missing_or_unpublished_fields_do_not_match(self):
        for terms in ({}, {"brand": "Pran"}, {"manufacturer": "Pran"},
                      {"product": "Pran choco bean toffee", "batch": "001"}):
            with self.subTest(terms=terms):
                self.assertEqual(self.search(**terms)["status"], "insufficient_information")


class AdapterTests(unittest.TestCase):
    def test_complete_match_needs_every_supplied_field(self):
        fixture = OfficialRecord(id="TEST", kind="recall", product="Test Product", brand="Test Brand",
                                 manufacturer="Test Maker", batches=("00-123",), published_on=date(2025, 1, 1),
                                 authority="Test fixture", source_url="https://example.invalid/fixture")

        class TestAdapter:
            def search(self, terms):
                return SourceResult((fixture,), complete_for_scope=True)

        adapter = TestAdapter()
        for terms in (
            LookupTerms(product="Test Product", brand="Test Brand", manufacturer="Test Maker", batch="00-123"),
            LookupTerms(brand="test brand"), LookupTerms(manufacturer="test maker"),
            LookupTerms(batch="00-123"),
        ):
            self.assertEqual(lookup(terms, adapter).status, "match_found")
        self.assertEqual(lookup(LookupTerms(brand="Wrong Brand", batch="00-123"), adapter).status, "no_match")
        self.assertEqual(lookup(LookupTerms(batch="00123"), adapter).status, "no_match")

    def test_incomplete_adapter_result_cannot_report_no_match(self):
        class IncompleteAdapter:
            def search(self, terms):
                return SourceResult((), complete_for_scope=False)

        result = lookup(LookupTerms(product="Test Product"), IncompleteAdapter())
        self.assertEqual(result.status, "insufficient_information")
