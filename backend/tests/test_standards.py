import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import LabelInput
from app.standards import compare_standards


class StandardsTests(unittest.TestCase):
    def compare(self, category, basis, **values):
        return compare_standards(LabelInput.model_validate({
            "category": category, "nutrition": [{"basis": basis, "values": values}],
        }))

    def test_solid_inclusive_thresholds_and_sodium_units(self):
        sugars, sodium = self.compare("cereals", "per_100_g", total_sugars=5, sodium=120)
        self.assertEqual(sugars.status, "meets_criterion")
        self.assertEqual(sodium.status, "meets_criterion")
        self.assertEqual(sodium.unit, "mg")
        self.assertEqual(sodium.limits[0].maximum, 120)
        self.assertEqual(sodium.category, "cereals")
        self.assertIn("fssai.gov.in", sodium.reference.url)

    def test_liquid_uses_own_limit_and_flags_excess(self):
        sugars, sodium = self.compare("beverages", "per_100_ml", total_sugars=3, sodium=121)
        self.assertEqual(sugars.limits[0].maximum, 2.5)
        self.assertEqual(sugars.limits[0].basis, "per_100_ml")
        self.assertEqual(sugars.declared[0].amount, 3)
        self.assertEqual(sugars.status, "discrepancy")
        self.assertEqual(sodium.status, "discrepancy")

    def test_unknown_category_or_wrong_basis_or_missing_nutrient(self):
        for category, basis, values in [
            (None, "per_100_g", {"total_sugars": 0}),
            ("beverages", "per_100_g", {"total_sugars": 0}),
            ("snacks", "per_serving", {"total_sugars": 0}),
            ("snacks", "per_100_g", {"added_sugars": 0}),
        ]:
            with self.subTest(category=category, basis=basis, values=values):
                sugars, sodium = self.compare(category, basis, **values)
                self.assertEqual(sugars.status, "insufficient_evidence")
                self.assertEqual(sodium.status, "insufficient_evidence")

    def test_zero_and_matching_basis_preserved_when_other_panels_exist(self):
        label = LabelInput.model_validate({"category": "snacks", "nutrition": [
            {"basis": "per_serving", "values": {"sodium": 160}},
            {"basis": "per_100_g", "values": {"sodium": 0}},
        ]})
        _, sodium = compare_standards(label)
        self.assertEqual(sodium.status, "meets_criterion")
        self.assertEqual([(value.basis, value.amount) for value in sodium.declared],
                         [("per_serving", 160), ("per_100_g", 0)])

    def test_product_and_reviewed_label_routes_include_standards_and_rating(self):
        with patch.dict("os.environ", {"SUPABASE_URL": "", "SUPABASE_SECRET_KEY": "", "OFF_ENABLED": "false"}):
            with TestClient(app) as client:
                results = client.get("/api/v1/archive/products", params={"q": "maple oat", "catalog": "demo"}).json()
                product = client.get(f"/api/v1/archive/products/{results['items'][0]['id']}")
                reviewed = client.post("/api/v1/labels/analyze", json={
                    "source": "confirmed_ocr",
                    "label": {"category": "beverages", "nutrition": [
                        {"basis": "per_100_ml", "values": {"total_sugars": 2.5}},
                    ]},
                })
        self.assertEqual(product.status_code, 200)
        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(len(product.json()["assessment"]["standards"]), 2)
        self.assertEqual(reviewed.json()["standards"][0]["status"], "meets_criterion")
        self.assertIn("rating", reviewed.json())
