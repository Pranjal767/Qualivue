import unittest
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from pydantic import ValidationError

from app.research_schemas import (
    Batch, Brand, Category, Finding, FindingEvidence, LaboratoryReport, LaboratoryResult,
    Manufacturer, Product, RegulatoryAction, RegulatoryActionTarget, Sample, SourceDocument,
    Standard, StandardLimit, TestMethod,
)


class ResearchContractTests(unittest.TestCase):
    def test_identity_contracts_preserve_leading_zeros_and_unknowns(self):
        category = Category(name="Synthetic category")
        manufacturer = Manufacturer(name="Synthetic manufacturer")
        brand = Brand(name="Synthetic brand", manufacturer_id=manufacturer.id)
        product = Product(name="Synthetic product", category_id=category.id, brand_id=brand.id, gtin="00000017")
        batch = Batch(product_id=product.id, code="0001-A")
        self.assertEqual(product.gtin, "00000017")
        self.assertEqual(batch.code, "0001-A")
        self.assertIsNone(Product(name="Unidentified product").gtin)
        Sample(product_id=product.id, batch_id=batch.id)
        with self.assertRaises(ValidationError):
            Sample(batch_id=batch.id)
        for gtin in ("00000018", "00000000", "１２３４５６７８", 12345678):
            with self.subTest(gtin=gtin), self.assertRaises(ValidationError):
                Product(name="Invalid identifier", gtin=gtin)

    def test_original_lab_values_and_unknown_are_distinct_from_normalized_zero(self):
        source = SourceDocument(kind="laboratory_report", title="Synthetic contract fixture")
        report = LaboratoryReport(source_document_id=source.id)
        fields = dict(report_id=report.id, source_document_id=source.id, analyte="Synthetic analyte")
        unknown = LaboratoryResult(**fields, result_status="unavailable")
        self.assertIsNone(unknown.reported_value)
        self.assertIsNone(unknown.normalized_value)
        observed = LaboratoryResult(
            **fields, result_status="reported", reported_value=" 0.000 ", reported_unit="mg / kg",
            reported_basis="As received", normalized_value="0.000", normalized_unit="mg/kg",
            normalized_basis="as received", normalized_operator="eq", normalization_note="Synthetic parse",
        )
        restored = LaboratoryResult.model_validate_json(observed.model_dump_json())
        self.assertEqual(restored.reported_value, " 0.000 ")
        self.assertEqual(restored.reported_unit, "mg / kg")
        self.assertEqual(restored.reported_basis, "As received")
        self.assertEqual(restored.normalized_value, Decimal("0"))
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                LaboratoryResult.model_validate({**observed.model_dump(), "normalized_value": value})
        with self.assertRaises(ValidationError):
            LaboratoryResult(**fields, normalized_value=0)

    def test_limits_require_explicit_basis_applicability_and_valid_dates(self):
        standard = Standard(source_document_id=uuid4(), title="Synthetic test fixture", jurisdiction="Test")
        method = TestMethod(name="Synthetic method")
        fields = dict(standard_id=standard.id, source_document_id=standard.source_document_id,
                      analyte="Synthetic analyte", unit="mg/kg", measurement_basis="dry mass",
                      comparison="lte", limit_value="0.100", clause_locator="Synthetic clause")
        limit = StandardLimit(**fields, category_id=uuid4(), method_id=method.id,
                              effective_from="2020-01-01", effective_until="2021-01-01")
        self.assertEqual(limit.limit_value, Decimal("0.100"))
        self.assertEqual(limit.measurement_basis, "dry mass")
        StandardLimit(**fields, applicability_note="Applicability not supplied")
        for invalid in ({}, {"category_id": uuid4(), "product_id": uuid4()},
                        {"category_id": uuid4(), "effective_from": "2020-01-01", "effective_until": "2020-01-01"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                StandardLimit(**fields, **invalid)

    def test_actions_can_record_exact_sample_or_batch_or_leave_target_unresolved(self):
        action = RegulatoryAction(source_document_id=uuid4(), kind="recall", authority="Synthetic authority")
        fields = dict(action_id=action.id, reported_identifier="0001-A", source_locator="Synthetic notice row")
        RegulatoryActionTarget(**fields, batch_id=uuid4())
        RegulatoryActionTarget(**fields, sample_id=uuid4())
        with self.assertRaises(ValidationError):
            RegulatoryActionTarget(**fields, batch_id=uuid4(), sample_id=uuid4())

    def test_evidence_targets_and_publication_shape(self):
        finding = Finding(kind="laboratory", summary="Synthetic finding")
        source_id = uuid4()
        fields = dict(finding_id=finding.id, provenance_id=source_id)
        evidence = FindingEvidence(**fields, laboratory_result_id=uuid4())
        for invalid in ({}, {"document_id": uuid4()}, {"document_id": source_id, "laboratory_result_id": uuid4()}):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                FindingEvidence(**fields, **invalid)
        with self.assertRaises(ValidationError):
            Finding(kind="laboratory", summary="Synthetic finding", status="published")
        published = Finding(kind="laboratory", summary="Synthetic finding", status="published",
                            published_at=datetime.now(timezone.utc), publication_evidence_id=evidence.id)
        self.assertEqual(published.publication_evidence_id, evidence.id)

    def test_approval_requires_attributed_available_source(self):
        fields = dict(kind="other", title="Synthetic source", review_status="approved",
                      reviewed_at=datetime.now(timezone.utc), reviewer_reference="Synthetic reviewer",
                      external_reference="Synthetic fixture")
        with self.assertRaises(ValidationError):
            SourceDocument(**fields)
        self.assertEqual(SourceDocument(**fields, availability="available").review_status, "approved")
        with self.assertRaises(ValidationError):
            SourceDocument(**{**fields, "reviewed_at": "2020-01-01T00:00:00"}, availability="available")
