import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class LaboratoryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", {"SUPABASE_URL": "", "SUPABASE_SECRET_KEY": "", "OFF_ENABLED": "false"}))
        self.client = self.enterContext(TestClient(app))

    def submit(self, attachment=None, **overrides):
        record = {
            "product": "Test fixture", "batch": "TEST-1", "laboratory": "Test fixture",
            "report_date": "2026-12-01", "category": "rolled_flaked_oats", "parameter": "Moisture",
            "value": "12.0", "unit": "% by mass", "method": "Loss on drying moisture method",
            "source": "Fixture report",
        }
        files = {"record": (None, json.dumps(record | overrides))}
        if attachment:
            files["attachment"] = attachment
        return self.client.post("/api/v1/laboratory/compare", files=files)

    def test_inclusive_limit_and_source(self):
        response = self.submit()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        result = response.json()
        self.assertEqual(result["outcome"], "within_limit")
        self.assertEqual(result["limit"], "12.0")
        self.assertEqual(result["record"]["batch"], "TEST-1")
        self.assertEqual(result["verification_status"], "unverified_user_submission")
        self.assertIn("fssai.gov.in", result["standard"]["url"])

    def test_above_limit_uses_full_precision(self):
        self.assertEqual(self.submit(value="12.0001").json()["outcome"], "above_limit")

    def test_common_moisture_unit_formatting_is_accepted(self):
        for unit in ("% by mass", "%w/w", "% m/m", "g/100g", "g / 100 g", "percent by weight"):
            with self.subTest(unit=unit):
                self.assertEqual(self.submit(unit=unit).json()["outcome"], "within_limit")

    def test_wrong_category_parameter_or_basis_stays_inconclusive(self):
        for override in (
            {"category": "other_or_unknown"}, {"parameter": "Protein"},
            {"unit": "% dry basis"}, {"unit": "%"}, {"value": "101"},
            {"method": "Protein by Kjeldahl"},
        ):
            with self.subTest(override=override):
                self.assertEqual(self.submit(**override).json()["outcome"], "insufficient_evidence")

    def test_parameter_aliases_are_matched_safely(self):
        for parameter in ("Moisture", "Moisture content", "Water content"):
            with self.subTest(parameter=parameter):
                self.assertEqual(self.submit(parameter=parameter).json()["outcome"], "within_limit")
        self.assertEqual(
            self.submit(parameter="Ash").json()["outcome"],
            "insufficient_evidence",
        )

    def test_source_url_is_preserved_and_attachment_is_not_verified(self):
        result = self.submit(
            source=None,
            source_url="https://example.org/reports/fixture",
            attachment=("report.pdf", b"%PDF-1.4\nfixture", "application/pdf"),
        ).json()
        self.assertEqual(result["record"]["source_url"], "https://example.org/reports/fixture")
        self.assertEqual(result["attachment_name"], "report.pdf")
        self.assertEqual(result["verification_status"], "unverified_user_submission")

    def test_invalid_dates_placeholder_fields_and_source_urls_are_rejected(self):
        for override in (
            {"report_date": "2999-12-31"},
            {"report_date": "1899-12-31"},
            {"laboratory": "Unknown"},
            {"method": "N/A"},
            {"parameter": "   "},
            {"source_url": "not-a-url"},
        ):
            with self.subTest(override=override):
                self.assertEqual(self.submit(**override).status_code, 422)

    def test_attachment_is_recorded_but_not_verified(self):
        result = self.submit(
            source=None, attachment=("report.pdf", b"%PDF-1.4\nfixture", "application/pdf"),
        ).json()
        self.assertEqual(result["attachment_name"], "report.pdf")
        self.assertEqual(result["verification_status"], "unverified_user_submission")

    def test_rejects_invalid_or_missing_evidence(self):
        self.assertEqual(self.submit(source=None).status_code, 422)
        self.assertEqual(self.submit(verification_status="verified_report").status_code, 422)
        self.assertEqual(self.submit(value="NaN").status_code, 422)
        self.assertEqual(self.submit(attachment=("report.pdf", b"wrong bytes", "application/pdf")).status_code, 415)
        self.assertEqual(self.submit(attachment=("report.pdf", b"%PDF-" + b"x" * (5 * 1024 * 1024), "application/pdf")).status_code, 413)
