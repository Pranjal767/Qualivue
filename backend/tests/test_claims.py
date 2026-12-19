import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.claims import check_claim
from app.main import app
from app.schemas import LabelInput


class ClaimCheckerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", {
            "SUPABASE_URL": "", "SUPABASE_SECRET_KEY": "", "OFF_ENABLED": "false",
        }))
        self.client = self.enterContext(TestClient(app))

    def check_label(self, ingredients, values, claim="No added sugar"):
        response = self.client.post("/api/v1/labels/check-claim", json={
            "claim": claim, "label_source": "confirmed_ocr",
            "label": {"ingredients_text": ingredients, "nutrition": [{"basis": "per_100_g", "values": values}]},
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_supported_with_explicit_zero_and_nonzero_total_sugars(self):
        result = self.check_label("Whole milk, strawberries", {"added_sugars": 0, "total_sugars": 6})
        self.assertEqual(result["claim"], "No added sugar")
        self.assertEqual(result["status"], "supported")
        self.assertIn({"field": "Added sugars (per 100 g)", "value": "0 g"}, result["evidence"])
        self.assertIn("fssai.gov.in", result["reference"]["url"])

    def test_positive_added_sugars_or_explicit_ingredient_flag_discrepancy(self):
        for ingredients, values in (("Oats", {"added_sugars": 2}), ("Oats, honey", {"added_sugars": 0}), ("Oats, cane sugar", {})):
            with self.subTest(ingredients=ingredients, values=values):
                self.assertEqual(self.check_label(ingredients, values)["status"], "potential_discrepancy")

    def test_missing_or_ambiguous_evidence(self):
        for ingredients, values in (
            ("Whole milk", {"total_sugars": 6}), (None, {"added_sugars": 0}),
            ("Oats, concentrated apple juice, date paste", {"added_sugars": 0}),
        ):
            with self.subTest(ingredients=ingredients, values=values):
                self.assertEqual(self.check_label(ingredients, values)["status"], "insufficient_evidence")

    def test_other_claims_are_not_treated_as_no_added_sugar(self):
        result = self.check_label("Oats", {"added_sugars": 0}, "Sugar-free")
        self.assertEqual(result["claim"], "Sugar-free")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertIn("Schedule I", result["reference"]["locator"])

    def test_content_claim_boundaries_use_total_values_and_matching_basis(self):
        for claim, key, basis, category, maximum in (
            ("Sugar-free", "total_sugars", "per_100_g", "biscuits", 0.5),
            ("Low Fat", "total_fat", "per_100_ml", "beverages", 1.5),
            ("Low Fat", "total_fat", "per_100_g", "snacks", 3),
        ):
            for amount, expected in ((maximum, "supported"), (maximum + 0.001, "potential_discrepancy")):
                with self.subTest(claim=claim, basis=basis, amount=amount):
                    label = LabelInput(category=category, nutrition=[{"basis": basis, "values": {key: amount}}])
                    self.assertEqual(check_claim(claim, label).status, expected)
        label = LabelInput(category="beverages", nutrition=[{"basis": "per_100_g", "values": {"total_sugars": 0}}])
        self.assertEqual(check_claim("Sugar-free", label).status, "insufficient_evidence")

    def test_conditional_claims_use_applicable_references(self):
        composite = LabelInput(ingredients_text="Tomato, salt")
        self.assertEqual(check_claim("Natural", composite).status, "potential_discrepancy")
        self.assertEqual(check_claim("Made from natural ingredients", composite).status, "insufficient_evidence")
        self.assertEqual(check_claim("Organic", composite).reference.id, "fssai-organic")
        self.assertEqual(check_claim("Fortified", composite).status, "insufficient_evidence")
        self.assertEqual(check_claim("Fortified with iron", composite, fortification_marking="missing_required_marking").status,
                         "potential_discrepancy")

    def test_ingredient_only_review_preserves_original_entries(self):
        response = self.client.post("/api/v1/labels/check-claim", json={
            "label_source": "manual_label",
            "label": {"name": "Honey", "ingredients_text": "Honey (50%), sugar (10%), Sucrose (20%), corn syrup, water, water"},
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ingredient_review"]["ingredients"][2],
                         {"declared": "Sucrose (20%)", "normalized": "sugar"})
        issues = response.json()["ingredient_review"]["issues"]
        self.assertEqual({issue["kind"] for issue in issues},
                         {"duplicate", "synonym", "inconsistent_declaration", "category_mismatch"})
        synonym = next(issue for issue in issues if issue["kind"] == "synonym")
        self.assertEqual(synonym["entries"], ["sugar (10%)", "Sucrose (20%)"])

    def test_compound_ingredients_and_missing_text_do_not_flag_duplicates(self):
        result = check_claim(None, LabelInput(name="Honey biscuits", ingredients_text="Chocolate (sugar, cocoa), sugar"))
        self.assertEqual(result.ingredient_review.issues, [])
        self.assertEqual(check_claim(None, LabelInput(ingredients_text="Unavailable")).ingredient_review.status,
                         "insufficient_evidence")

    def test_catalog_check_uses_stored_variant(self):
        page = self.client.get("/api/v1/archive/products", params={"q": "maple oat", "catalog": "demo"}).json()
        response = self.client.post("/api/v1/labels/check-claim", json={
            "claim": "No added sugar", "product_id": page["items"][0]["id"],
        })
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["status"], "potential_discrepancy")
        self.assertIn("maple syrup", result["evidence"][0]["value"])

    def test_requires_a_reviewed_label_source(self):
        response = self.client.post("/api/v1/labels/check-claim", json={
            "claim": "No added sugar", "label": {"ingredients_text": "Oats"},
        })
        self.assertEqual(response.status_code, 422)

    def test_additive_claim_outcomes_and_exact_evidence(self):
        cases = [
            ("No preservatives", "Tomatoes, water, salt", "supported"),
            ("No preservatives", "Tomatoes, Preservative (INS 211)", "potential_discrepancy"),
            ("No preservatives", "Tomatoes, Sodium benzoate", "potential_discrepancy"),
            ("No preservatives", "Tomatoes, seasoning blend", "insufficient_evidence"),
            ("No artificial colours", "Milk, natural colour (turmeric)", "supported"),
            ("No artificial colors", "Milk, Colour (E102)", "potential_discrepancy"),
            ("No artificial colours", "Milk, Sunset Yellow FCF", "potential_discrepancy"),
            ("No artificial colours", "Milk, Colour (INS 160a)", "insufficient_evidence"),
        ]
        for claim, ingredients, expected in cases:
            with self.subTest(claim=claim, ingredients=ingredients):
                result = self.check_label(ingredients, {}, claim)
                self.assertEqual(result["status"], expected)
                self.assertIn({"field": "Ingredients", "value": ingredients}, result["evidence"])
                self.assertIn("6(3)", result["reference"]["locator"])
        for claim in ("No preservatives", "No artificial colours"):
            self.assertEqual(self.check_label(None, {}, claim)["status"], "insufficient_evidence")

    def test_protein_outcomes_respect_units_and_alternative_bases(self):
        cases = [
            ("cereals", [("per_100_g", 10.8, None)], "supported"),
            ("beverages", [("per_100_ml", 5.4, None)], "supported"),
            (None, [("per_serving", 10.8, None)], "supported"),
            ("cereals", [("per_100_g", 8, 100)], "supported"),
            ("cereals", [("per_100_g", 10, None)], "insufficient_evidence"),
            ("cereals", [("per_100_g", 1, None)], "insufficient_evidence"),
            ("beverages", [("per_100_g", 20, None)], "insufficient_evidence"),
            ("cereals", [("per_100_g", 3, 300), ("per_serving", 1, 100)], "potential_discrepancy"),
            ("cereals", [], "insufficient_evidence"),
        ]
        for category, rows, expected in cases:
            with self.subTest(category=category, rows=rows):
                label = LabelInput.model_validate({
                    "category": category,
                    "nutrition": [
                        {"basis": basis, "values": {"protein": protein, "energy": energy}}
                        for basis, protein, energy in rows
                    ],
                })
                result = check_claim("High protein", label)
                self.assertEqual(result.status, expected)
                self.assertIn("Schedule I", result.reference.locator)
                if rows:
                    basis, protein, _ = rows[0]
                    self.assertEqual(result.evidence[0].value, f"{protein:g} g")
