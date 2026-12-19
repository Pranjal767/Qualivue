from __future__ import annotations

import json
import sys
import tempfile
import types
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import httpx

from tools.research_pipeline.catalogue import Product, load_catalogue
from tools.research_pipeline.documents import (
    DocumentCache,
    DocumentFetcher,
    FetchResult,
    canonicalize_url,
    extract_html,
    extract_pdf,
)
from tools.research_pipeline.pipeline import (
    ResearchPipeline,
    _package_product,
    _review_bundle,
    select_products,
)
from tools.research_pipeline.providers import BingWebSearchProvider, SearchResult
from tools.research_pipeline.quality import (
    assess_evidence_quality,
    match_product,
    source_record,
)
from tools.research_pipeline.queries import generate_queries


ROOT = Path(__file__).resolve().parents[3]
CATALOGUE = ROOT / "docs" / "research" / "PRODUCT-CATALOGUE.md"


class CatalogueAndQueryTests(unittest.TestCase):
    def test_curated_catalogue_has_exact_ids_order_and_batch_assignments(self):
        products = load_catalogue(CATALOGUE)
        self.assertEqual(len(products), 40)
        self.assertEqual(products[0].id, "TF-P001")
        self.assertEqual(products[9].id, "TF-P010")
        self.assertEqual(products[10].id, "TF-P011")
        self.assertEqual(products[-1].id, "TF-P040")
        self.assertEqual(
            [product.name for product in products[:5]],
            ["Paneer", "Milk", "Ghee", "Honey", "Turmeric powder"],
        )
        self.assertEqual(
            [products[index].batch for index in (0, 4, 5, 9, 10, 19, 20, 39)],
            [1, 1, 2, 2, 3, 3, 4, 5],
        )

    def test_query_generation_retains_topics_and_indian_synonyms(self):
        turmeric = load_catalogue(CATALOGUE)[4]
        queries = generate_queries(turmeric)
        self.assertEqual(len(queries), 9)
        self.assertIn("FSSAI standard", queries[0].query)
        self.assertIn('"haldi"', queries[0].query)
        self.assertEqual(queries[0].product_id, "TF-P005")

    def test_product_and_batch_selection_rejects_unknown_scope(self):
        self.assertEqual(
            select_products(CATALOGUE, product_id="TF-P001")[0].name, "Paneer"
        )
        self.assertEqual(len(select_products(CATALOGUE, batch_number=3)), 10)
        with self.assertRaises(ValueError):
            select_products(CATALOGUE, product_id="DEMO-1")


class ExtractionAndUrlTests(unittest.TestCase):
    def test_html_extracts_title_metadata_table_and_links(self):
        html = b"""
        <html><head><title>Turmeric Results</title>
        <meta name="publication_date" content="2024-01-02"></head>
        <body><p>Lead measurement</p>
        <table><tr><th>Parameter</th><th>Value</th></tr>
        <tr><td>Lead</td><td>0.1 mg/kg</td></tr></table>
        <a href="/report.pdf">Original report</a></body></html>
        """
        document = extract_html(html, "https://example.test/page")
        self.assertEqual(document.title, "Turmeric Results")
        self.assertEqual(document.metadata["publication_date"], "2024-01-02")
        self.assertIn("Lead measurement", document.text)
        self.assertEqual(document.tables[0][1], ["Lead", "0.1 mg/kg"])
        self.assertEqual(document.links[0]["url"], "https://example.test/report.pdf")
        self.assertEqual(document.links[0]["text"], "Original report")

    def test_canonical_url_removes_tracking_but_preserves_meaningful_query(self):
        self.assertEqual(
            canonicalize_url(
                "HTTPS://Example.Test/a/?utm_source=feed&id=7#section"
            ),
            "https://example.test/a?id=7",
        )
        with self.assertRaises(ValueError):
            canonicalize_url("file:///C:/private/report.pdf")
        with self.assertRaises(ValueError):
            canonicalize_url("https://user:pass@example.test/report")

    def test_cache_avoids_repeat_network_and_fetch_rejects_unsupported_content(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = DocumentCache(Path(temp) / "cache.sqlite3")
            calls = Mock()
            response = httpx.Response(
                200,
                headers={"content-type": "text/plain"},
                content=b"public report text",
                request=httpx.Request("GET", "https://example.test/report"),
            )
            def response_handler(_request):
                calls(_request.url)
                return response

            client = httpx.Client(transport=httpx.MockTransport(response_handler))
            fetcher = DocumentFetcher(
                cache, minimum_interval=0, client=client, retries=0
            )
            first = fetcher.fetch("https://example.test/report")
            second = fetcher.fetch("https://example.test/report")
            self.assertFalse(first.from_cache)
            self.assertTrue(second.from_cache)
            self.assertEqual(calls.call_count, 1)

            bad_response = httpx.Response(
                200,
                headers={"content-type": "application/x-msdownload"},
                content=b"MZ",
                request=httpx.Request("GET", "https://example.test/file.exe"),
            )
            def bad_response_handler(request):
                if request.url.path == "/file.exe":
                    return bad_response
                raise AssertionError(f"Unexpected request URL: {request.url}")

            bad_client = httpx.Client(
                transport=httpx.MockTransport(bad_response_handler)
            )
            bad_fetcher = DocumentFetcher(
                cache, minimum_interval=0, client=bad_client, retries=0
            )
            with self.assertRaisesRegex(RuntimeError, "unsupported content type"):
                bad_fetcher.fetch("https://example.test/file.exe")
            client.close()
            bad_client.close()

    def test_pdf_tables_keep_page_numbers_separate_from_table_data(self):
        from unittest.mock import patch

        class FakePage:
            def extract_text(self):
                return "Lead results"

            def extract_tables(self):
                return [[["Parameter", "Value"], ["Lead", "0.1 mg/kg"]]]

        class FakePdf:
            pages = [FakePage()]
            metadata = {"Title": "Laboratory report"}

        pdfplumber = types.SimpleNamespace(
            open=Mock(return_value=nullcontext(FakePdf()))
        )
        with patch.dict(sys.modules, {"pdfplumber": pdfplumber}):
            document = extract_pdf(b"%PDF-1.4 fixture")
        self.assertEqual(document.tables[0][0], ["Parameter", "Value"])
        self.assertEqual(document.table_pages, [1])
        self.assertEqual(document.page_count, 1)


class QualityAndOutputTests(unittest.TestCase):
    def setUp(self):
        self.product = Product(
            id="TF-P005",
            name="Turmeric powder",
            category="Spices",
            aliases=("haldi",),
            ordinal=5,
            batch=1,
        )

    def test_matcher_is_conservative_and_quality_keeps_unknown_fields(self):
        matched = SearchResult(
            provider="fixture",
            product_id=self.product.id,
            query="fixture query",
            topic="laboratory_report",
            title="Turmeric powder test report",
            url="https://example.test/report",
            snippet="Retail sample analysis",
        )
        confidence, _ = match_product(matched, self.product)
        self.assertEqual(confidence, "high")
        quality = assess_evidence_quality(matched)
        self.assertFalse(quality["sample_identified"])
        self.assertFalse(quality["laboratory_identified"])
        self.assertFalse(quality["applicable_standard_verified"])
        self.assertIsNone(quality["historical_test"])

        unrelated = SearchResult(
            provider="fixture",
            product_id=self.product.id,
            query="fixture query",
            topic="scientific_study",
            title="General food chemistry",
            url="https://example.test/paper",
        )
        self.assertEqual(match_product(unrelated, self.product)[0], "low")

    def test_sources_remain_unverified_and_unit_text_is_not_normalized(self):
        result = SearchResult(
            provider="fixture",
            product_id=self.product.id,
            query="Turmeric powder contaminants",
            topic="scientific_study",
            title="Turmeric powder measurement",
            url="https://example.test/paper",
            snippet="Lead 0.1 mg/kg by ISO 1234.",
        )
        record = source_record(
            result,
            "high",
            "Exact product term appears in title.",
            "2026-01-01T00:00:00+00:00",
        )
        self.assertEqual(
            record["source_verification_status"], "SOURCE_FOUND_NOT_FULLY_VERIFIED"
        )
        self.assertEqual(
            record["evidence_verification_status"], "SOURCE_FOUND_NOT_FULLY_VERIFIED"
        )
        self.assertEqual(record["publication_status"], "not_published")
        self.assertTrue(record["quality_review"]["measurement_unit_present_in_text"])

    def test_package_writes_review_files_without_touching_canonical_research(self):
        with tempfile.TemporaryDirectory() as temp:
            canonical = Path(temp) / "docs" / "research" / "batch-01" / "turmeric"
            canonical.mkdir(parents=True)
            original = canonical / "sources.json"
            original.write_text('[{"id":"existing"}]\n', encoding="utf-8")
            before = original.read_bytes()

            product = self.product
            bundle = _review_bundle(product, "2026-01-01T00:00:00Z", [], [], [])
            run_root = Path(temp) / "run"
            _package_product(run_root, bundle)
            self.assertEqual(original.read_bytes(), before)
            generated = list((run_root / "review-package").rglob("*"))
            self.assertTrue(any(item.name == "evidence.json" for item in generated))
            standards = json.loads(
                next(item for item in generated if item.name == "standards.json")
                .read_text(encoding="utf-8")
            )
            self.assertEqual(standards, [])

    def test_bing_provider_skips_cleanly_without_credentials(self):
        provider = BingWebSearchProvider(api_key="")
        self.assertFalse(provider.available)


class PipelineFailureTests(unittest.TestCase):
    def test_per_product_search_failure_is_checkpointed(self):
        class FailingEuropePmc:
            name = "europe_pmc"

            def search(self, product, limit=8):
                _ = product, limit
                raise httpx.TimeoutException("synthetic timeout")

        class NoBing:
            name = "bing_web_search"
            available = False

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            product = Product(
                id="TF-P001",
                name="Paneer",
                category="Dairy",
                aliases=("chhena",),
                ordinal=1,
                batch=1,
            )
            pipeline = ResearchPipeline(
                catalogue_path=CATALOGUE,
                output_root=root / "runs",
                cache_path=root / "cache.sqlite3",
                europe_pmc=FailingEuropePmc(),
                bing=NoBing(),
                fetcher=Mock(),
            )
            run_root = pipeline.run([product], "fixture-run")
            report = json.loads(
                (run_root / "execution-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["products"]["TF-P001"]["source_candidates"], 0)
            self.assertEqual(report["products"]["TF-P001"]["provider_errors"], 1)
            self.assertTrue(
                (run_root / "review-package" / "batch-01" / "TF-P001-paneer").exists()
            )

    def test_seed_crawl_finds_and_extracts_matching_one_hop_link(self):
        class NoResults:
            name = "europe_pmc"

            def search(self, product, limit=8):
                if not product.id or limit < 1:
                    raise AssertionError("Unexpected search arguments.")
                return "query", []

        class NoBing:
            name = "bing_web_search"
            available = False

        seed_url = "https://fssai.gov.in/standards"
        report_url = "https://fssai.gov.in/turmeric-powder-standard"
        seed_html = (
            '<html><title>Food standards</title><a href="/turmeric-powder-standard">'
            "Turmeric powder standard</a></html>"
        ).encode()
        report_html = b"<html><title>Turmeric standard</title><p>Official clause text</p></html>"
        page_contents = {seed_url: seed_html, report_url: report_html}

        class FakeFetcher:
            refresh_requests = 0

            def fetch(self, url, refresh=False):
                if refresh:
                    self.refresh_requests += 1
                if url not in page_contents:
                    raise AssertionError(f"Unexpected document URL: {url}")
                return FetchResult(
                    url=url,
                    canonical_url=url,
                    status_code=200,
                    media_type="text/html",
                    content=page_contents[url],
                    content_sha256="fixture-hash",
                    retrieved_at="2026-01-01T00:00:00+00:00",
                )

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pipeline = ResearchPipeline(
                catalogue_path=CATALOGUE,
                output_root=root / "runs",
                cache_path=root / "cache.sqlite3",
                europe_pmc=NoResults(),
                bing=NoBing(),
                fetcher=FakeFetcher(),
                seed_urls=[seed_url],
            )
            product = load_catalogue(CATALOGUE)[4]
            run_root = pipeline.run([product], "seed-run")
            sources = json.loads(
                next((run_root / "review-package").rglob("sources.json"))
                .read_text(encoding="utf-8")
            )
            report = json.loads(
                (run_root / "execution-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(sources), 1)
            self.assertEqual(sources[0]["provider"], "configured_seed_crawl")
            self.assertIn("Official clause text", sources[0]["retrieval"]["text_excerpt"])
            self.assertEqual(report["products"]["TF-P005"]["provider_errors"], 0)

    def test_resume_preserves_totals_and_rejects_a_different_selection(self):
        class OneResult:
            name = "europe_pmc"

            def search(self, product, limit=8):
                return "query", [
                    SearchResult(
                        provider=self.name,
                        product_id=product.id,
                        query="query",
                        topic="scientific_study",
                        title=f"{product.name} study",
                        url=f"https://example.test/{product.id}",
                        source_type="peer_reviewed_research",
                    )
                ][:limit]

        class NoBing:
            name = "bing_web_search"
            available = False

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pipeline = ResearchPipeline(
                catalogue_path=CATALOGUE,
                output_root=root / "runs",
                cache_path=root / "cache.sqlite3",
                europe_pmc=OneResult(),
                bing=NoBing(),
                fetcher=Mock(),
            )
            products = load_catalogue(CATALOGUE)
            run_root = pipeline.run([products[0]], "resume-run")
            resumed_root = pipeline.run([products[0]], "resume-run", resume=True)
            report = json.loads(
                (resumed_root / "execution-report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["totals"]["source_candidates"], 1)
            self.assertEqual(report["totals"]["source_candidates_by_type"], {
                "peer_reviewed_research": 1
            })
            self.assertEqual(run_root, resumed_root)
            with self.assertRaisesRegex(ValueError, "same product selection"):
                pipeline.run([products[1]], "resume-run", resume=True)


if __name__ == "__main__":
    unittest.main()
