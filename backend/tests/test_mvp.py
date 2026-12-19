import io
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.ocr import OcrError, prepare_image
from app.open_food_facts import normalize


class Talk4FoodApiTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {
            "OFF_ENABLED": "false", "SUPABASE_URL": "", "SUPABASE_SECRET_KEY": "", "GEMINI_API_KEY": "",
        })
        environment.start()
        self.addCleanup(environment.stop)
        self.client = self.enterContext(TestClient(app))

    def test_catalog_variant_and_recommendations(self):
        response = self.client.get("/api/v1/archive/products", params={"q": "maple oat", "catalog": "demo"})
        self.assertEqual(response.status_code, 200)
        page = response.json()
        self.assertEqual(page["catalog_mode"], "cached")
        self.assertEqual(len(page["items"]), 1)
        product = page["items"][0]
        self.assertEqual(product["name"], "Maple Oat Crunch")

        detail = self.client.get(f'/api/v1/archive/products/{product["id"]}').json()["assessment"]
        self.assertEqual(detail["rating"]["stars"], 2)
        self.assertEqual(detail["child_guidance"]["status"], "limit_frequency")
        self.assertEqual(detail["alternatives"][0]["product"]["name"], "Plain Rolled Oats")
        self.assertEqual(detail["recipes"][0]["slug"], "apple-cinnamon-oats")
        self.assertEqual(detail["provenance"][0]["source"], "demo")

    def test_brand_filter_and_pagination(self):
        params = {"category": "biscuits", "brand": "biscuit bench", "page_size": 1}
        first = self.client.get("/api/v1/archive/products", params=params).json()
        second = self.client.get("/api/v1/archive/products", params={**params, "page": 2}).json()
        self.assertTrue(first["has_more"])
        self.assertFalse(second["has_more"])
        self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])

    def test_manual_review_uses_same_rubric(self):
        result = self.client.post("/api/v1/labels/analyze", json={
            "source": "manual_label",
            "label": {"category": "cereals", "nutrition": [{
                "basis": "per_serving", "serving_size": {"value": 50, "unit": "g"},
                "values": {"total_sugars": 10.5, "saturated_fat": 1.5, "sodium": 140},
            }]},
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        body = result.json()
        self.assertEqual(body["rating"]["stars"], 2)
        self.assertEqual(body["nutrition"][1]["values"]["sodium"], 280)
        self.assertEqual(body["alternatives"], [])

    def test_unknown_and_zero_stay_distinct(self):
        result = self.client.post("/api/v1/labels/analyze", json={
            "source": "confirmed_ocr",
            "label": {"category": "beverages", "nutrition": [{
                "basis": "per_100_ml", "values": {"total_sugars": 0, "sodium": 0},
            }]},
        }).json()
        self.assertIsNone(result["rating"]["stars"])
        self.assertEqual(result["missing_fields"], ["saturated_fat"])
        self.assertEqual(result["nutrition"][0]["values"]["total_sugars"], 0)

    def test_incompatible_serving_unit_does_not_get_converted(self):
        result = self.client.post("/api/v1/labels/analyze", json={
            "source": "manual_label",
            "label": {"category": "beverages", "nutrition": [{
                "basis": "per_serving", "serving_size": {"value": 25, "unit": "g"},
                "values": {"total_sugars": 5, "saturated_fat": 1, "sodium": 40},
            }]},
        }).json()
        self.assertIsNone(result["rating"]["stars"])
        self.assertIn("standardized_nutrition", result["missing_fields"])

    def test_duplicate_basis_and_negative_numbers_are_rejected(self):
        first = {"basis": "per_100_g", "values": {"sodium": 10}}
        for panels in [[first, first], [{"basis": "per_100_g", "values": {"sodium": -1}}]]:
            with self.subTest(panels=panels):
                response = self.client.post("/api/v1/labels/analyze", json={
                    "source": "manual_label", "label": {"nutrition": panels},
                })
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "invalid_input")

    def test_disabled_ocr_offers_manual_entry(self):
        response = self.client.post("/api/v1/labels/extract", files={"image": ("label.jpg", b"sample", "image/jpeg")})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "ocr_disabled")

    def test_provider_failure_uses_demo_and_reports_unavailable_for_unknown_query(self):
        app.state.catalog.live_enabled = True
        with patch("app.open_food_facts.search", side_effect=httpx.ConnectError("offline")):
            response = self.client.get("/api/v1/archive/products", params={"category": "cereals"})
            self.assertEqual(response.json()["catalog_mode"], "cached")
            self.assertTrue(response.json()["items"])
            unavailable = self.client.get("/api/v1/archive/products", params={"q": "absent matching product"})
            self.assertEqual(unavailable.status_code, 503)

    def test_live_import_keeps_a_deep_link_and_normalizes_sodium(self):
        record = normalize({
            "code": "8901234567890", "product_name": "Test flakes", "brands": "Provider Brand",
            "categories_tags": ["en:breakfast-cereals"],
            "nutriments": {"sodium_100g": 0.3, "sugars_100g": 12, "saturated-fat_100g": 2},
        }, None)
        self.assertIsNotNone(record)
        app.state.catalog.live_enabled = True
        with patch("app.open_food_facts.search", return_value=([record], False)):
            response = self.client.get("/api/v1/archive/products", params={"q": "test flakes"})
            self.assertEqual(response.json()["catalog_mode"], "live")
            self.assertNotIn("label", response.json()["items"][0])
            detail = self.client.get(f"/api/v1/archive/products/{record.id}").json()
            self.assertEqual(detail["assessment"]["nutrition"][0]["values"]["sodium"], 300)


class ImageValidationTests(unittest.TestCase):
    def test_image_signature_is_checked(self):
        payload = io.BytesIO()
        Image.new("RGB", (80, 80)).save(payload, "PNG")
        with self.assertRaises(OcrError) as error:
            prepare_image(payload.getvalue(), "image/jpeg")
        self.assertEqual(error.exception.status, 415)
        self.assertTrue(prepare_image(payload.getvalue(), "image/png").startswith(b"\xff\xd8"))
