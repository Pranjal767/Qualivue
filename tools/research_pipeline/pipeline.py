from __future__ import annotations

import json
import logging
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

from .catalogue import Product, load_catalogue, product_slug
from .documents import (
    DocumentCache,
    DocumentFetchError,
    DocumentFetcher,
    ExtractedDocument,
    canonicalize_url,
    extract_document,
)
from .providers import (
    BingWebSearchProvider,
    EuropePmcProvider,
    SearchResult,
)
from .quality import match_product, source_record
from .queries import generate_queries

LOGGER = logging.getLogger("talk4food.research_pipeline")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text.rstrip() + "\n", encoding="utf-8")
    temporary.replace(path)


def _load_existing_source_urls(research_root: Path, product: Product) -> set[str]:
    batch_path = research_root / f"batch-{product.batch:02d}"
    product_slugs = [product_slug(product)]
    if product.name.casefold().endswith(" powder"):
        product_slugs.append(
            product_slug_from_name(product.name[: -len(" powder")])
        )
    source_paths = [
        batch_path / slug / "sources.json"
        for slug in product_slugs
    ]
    source_path = next((path for path in source_paths if path.exists()), None)
    if source_path is None:
        return set()
    try:
        data = json.loads(source_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot inspect existing source file {source_path}: {exc}") from exc
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array in {source_path}.")
    urls: set[str] = set()
    for record in data:
        url = record.get("url") if isinstance(record, dict) else None
        if isinstance(url, str):
            try:
                urls.add(canonicalize_url(url))
            except ValueError:
                continue
    return urls


def _extract_if_configured(
    result: SearchResult,
    fetcher: DocumentFetcher,
    refresh: bool,
) -> tuple[dict[str, object] | None, str | None]:
    document_url = result.content_url
    if not document_url and result.provider in {
        "bing_web_search",
        "configured_seed_crawl",
    }:
        document_url = result.url
    if not document_url:
        return None, None
    try:
        fetched = fetcher.fetch(document_url, refresh=refresh)
        extracted = extract_document(fetched)
        return (
            {
                "url": fetched.url,
                "content_sha256": fetched.content_sha256,
                "media_type": fetched.media_type,
                "retrieved_at": fetched.retrieved_at,
                "from_cache": fetched.from_cache,
                "title": extracted.title,
                "text_excerpt": extracted.text[:5000],
                "tables": extracted.tables[:100],
                "table_pages": extracted.table_pages[:100],
                "page_count": extracted.page_count,
                "metadata": extracted.metadata,
            },
            extracted.text,
        )
    except (DocumentFetchError, RuntimeError, ValueError) as exc:
        LOGGER.warning("Could not retrieve/extract %s: %s", result.url, exc)
        return {"error": str(exc)}, None


def _review_bundle(
    product: Product,
    run_at: str,
    records: list[dict[str, object]],
    provider_notes: list[str],
    provider_errors: list[dict[str, str]],
) -> dict[str, object]:
    return {
        "product": {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "batch": product.batch,
            "aliases": list(product.aliases),
        },
        "generated_at": run_at,
        "review_status": "pending_human_review",
        "provider_notes": provider_notes,
        "provider_errors": provider_errors,
        "source_candidates": records,
        "standards": [],
        "laboratory_evidence": [],
        "publication_status": "not_published",
        "limitations": [
            "Candidate sources are not verified findings.",
            "No missing laboratory, sample, batch, method, unit, or standard fields are inferred.",
            "No safety score, compliance verdict, or brand-wide claim is generated.",
        ],
    }


def _package_product(
    run_root: Path,
    bundle: dict[str, object],
) -> None:
    product = bundle["product"]
    assert isinstance(product, dict)
    product_dir = (
        run_root
        / "review-package"
        / f"batch-{product['batch']:02d}"
        / f"{product['id']}-{product_slug_from_name(str(product['name']))}"
    )
    records = bundle["source_candidates"]
    assert isinstance(records, list)
    _write_json(product_dir / "sources.json", records)
    _write_json(product_dir / "standards.json", [])
    _write_json(product_dir / "evidence.json", [])

    title = f"# Automated research candidates: {product['name']}"
    dossier = "\n".join(
        [
            title,
            "",
            f"**Product ID:** {product['id']}",
            f"**Category:** {product['category']}",
            f"**Batch:** {product['batch']}",
            f"**Generated:** {bundle['generated_at']}",
            "**Status:** Discovery only; human review required.",
            "",
            "This is an isolated review package, not a published product dossier. "
            "Automated search results are leads only. No legal standard, laboratory "
            "result, accreditation, or product safety conclusion is asserted.",
            "",
            f"Source candidates: {len(records)}.",
            "Verified standards extracted: 0.",
            "Brand/batch-specific laboratory reports verified: 0.",
        ]
    )
    _write_text(product_dir / "dossier.md", dossier)

    gaps = [
        "# Automated research gaps",
        "",
        "- Human-review each source candidate and inspect the original source.",
        "- Verify applicable FSSAI clause, Gazette amendment, effective date, unit and basis.",
        "- Locate original sample- and batch-specific laboratory reports where available.",
        "- Verify laboratory identity, report provenance and report-time accreditation scope.",
        "- Do not treat missing search results as a product pass or safety conclusion.",
    ]
    if bundle["provider_notes"]:
        gaps.extend(["", "## Provider limitations", ""])
        gaps.extend(f"- {note}" for note in bundle["provider_notes"])
    if bundle["provider_errors"]:
        gaps.extend(["", "## Search failures", ""])
        gaps.extend(
            f"- {item['provider']}: {item['error']}"
            for item in bundle["provider_errors"]
        )
    _write_text(product_dir / "research-gaps.md", "\n".join(gaps))


def product_slug_from_name(name: str) -> str:
    value = name.casefold().replace("&", " and ")
    value = re.sub(r"[()]", " ", value)
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")


class ResearchPipeline:
    def __init__(
        self,
        catalogue_path: Path,
        output_root: Path,
        cache_path: Path,
        max_results: int = 5,
        max_documents_per_product: int = 2,
        refresh: bool = False,
        bing_api_key: str | None = None,
        seed_urls: Iterable[str] = (),
        europe_pmc: EuropePmcProvider | None = None,
        bing: BingWebSearchProvider | None = None,
        fetcher: DocumentFetcher | None = None,
    ) -> None:
        self.catalogue_path = catalogue_path
        self.output_root = output_root
        self.cache_path = cache_path
        self.max_results = max_results
        self.max_documents_per_product = max_documents_per_product
        self.refresh = refresh
        self.seed_urls = tuple(seed_urls)
        self.europe_pmc = europe_pmc or EuropePmcProvider()
        self.bing = bing or BingWebSearchProvider(api_key=bing_api_key)
        self.fetcher = fetcher or DocumentFetcher(DocumentCache(cache_path))
        self._seed_pages: dict[str, tuple[ExtractedDocument, str]] = {}

    def run(
        self,
        products: Iterable[Product],
        run_id: str,
        resume: bool = False,
    ) -> Path:
        selected = tuple(products)
        selected_ids = [product.id for product in selected]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", run_id):
            raise ValueError("Run ID must contain only letters, numbers, dots, _ or -.")
        self.output_root.mkdir(parents=True, exist_ok=True)
        run_root = self.output_root / run_id
        run_root.mkdir(parents=True, exist_ok=True)
        report_path = run_root / "execution-report.json"
        if report_path.exists():
            if not resume:
                raise FileExistsError(
                    f"Run {run_id} already exists; choose a new ID or use --resume."
                )
            report = json.loads(report_path.read_text(encoding="utf-8"))
        else:
            report = {
                "run_id": run_id,
                "started_at": utc_now(),
                "catalogue_path": str(self.catalogue_path),
                "selected_product_ids": selected_ids,
                "providers": {
                    "europe_pmc": "enabled",
                    "bing_web_search": (
                        "enabled" if self.bing.available else "skipped_missing_api_key"
                    ),
                    "configured_seed_pages": len(self.seed_urls),
                },
                "products": {},
                "totals": {},
            }

        completed = report["products"]
        if report.get("selected_product_ids", selected_ids) != selected_ids:
            raise ValueError(
                "A resumed run must use the same product selection as its original run."
            )
        global_urls: dict[str, str] = {
            url: product_id
            for product_id, item in completed.items()
            if isinstance(item, dict)
            for url in item.get("candidate_urls", [])
        }

        for product in selected:
            if product.id in completed:
                continue
            run_at = utc_now()
            existing_urls = _load_existing_source_urls(
                self.catalogue_path.parent, product
            )
            provider_notes: list[str] = []
            provider_errors: list[dict[str, str]] = []
            candidates: list[tuple[SearchResult, str, str]] = []
            product_source_type_counts: Counter[str] = Counter()
            product_retrieved_count = 0
            product_extraction_failure_count = 0
            product_overlap_count = 0

            try:
                query, results = self.europe_pmc.search(
                    product, limit=self.max_results
                )
                for result in results:
                    result.query = query
                    confidence, rationale = match_product(result, product)
                    candidates.append((result, confidence, rationale))
            except Exception as exc:
                LOGGER.exception("Europe PMC search failed for %s", product.id)
                provider_errors.append(
                    {"provider": self.europe_pmc.name, "error": str(exc)}
                )

            if self.bing.available:
                for query in generate_queries(product):
                    try:
                        for result in self.bing.search(
                            product, query, limit=self.max_results
                        ):
                            confidence, rationale = match_product(result, product)
                            candidates.append((result, confidence, rationale))
                    except Exception as exc:
                        LOGGER.exception(
                            "Bing search failed for %s topic %s",
                            product.id,
                            query.topic,
                        )
                        provider_errors.append(
                            {"provider": f"{self.bing.name}:{query.topic}", "error": str(exc)}
                        )
            else:
                provider_notes.append(
                    "Web search for government, laboratory, independent testing, "
                    "manufacturer and news sources was skipped because "
                    "TALK4FOOD_BING_SEARCH_KEY is not configured."
                )

            if not self.seed_urls:
                provider_notes.append(
                    "No institutional seed pages were configured for respectful "
                    "one-hop crawling."
                )
            else:
                for seed_url in self.seed_urls:
                    try:
                        canonical_seed = canonicalize_url(seed_url)
                        if canonical_seed not in self._seed_pages:
                            fetched_seed = self.fetcher.fetch(
                                canonical_seed, refresh=self.refresh
                            )
                            extracted_seed = extract_document(fetched_seed)
                            self._seed_pages[canonical_seed] = (
                                extracted_seed,
                                fetched_seed.retrieved_at,
                            )
                        extracted_seed, retrieved_at = self._seed_pages[canonical_seed]
                        for link in extracted_seed.links[:100]:
                            link_text = link.get("text", "")
                            link_url = link.get("url", "")
                            searchable = f"{link_text} {link_url}".casefold()
                            product_terms = [
                                term.casefold() for term in product.search_terms
                            ]
                            category_terms = [
                                product.category.casefold(),
                                product.category.casefold().rstrip("s"),
                            ]
                            if not any(term in searchable for term in product_terms + category_terms):
                                continue
                            result = SearchResult(
                                provider="configured_seed_crawl",
                                product_id=product.id,
                                query=f"One-hop links from {canonical_seed}",
                                topic="institutional_seed_page",
                                title=link_text or link_url,
                                url=link_url,
                                content_url=link_url,
                                source_type="institutional_seed_page",
                                publisher=urlparse(link_url).hostname,
                                metadata={
                                    "seed_url": canonical_seed,
                                    "seed_title": extracted_seed.title,
                                    "seed_retrieved_at": retrieved_at,
                                },
                            )
                            confidence, rationale = match_product(result, product)
                            candidates.append((result, confidence, rationale))
                    except (DocumentFetchError, RuntimeError, ValueError) as exc:
                        LOGGER.warning("Seed crawl failed for %s: %s", seed_url, exc)
                        provider_errors.append(
                            {"provider": "configured_seed_crawl", "error": str(exc)}
                        )

            unique_candidates: dict[str, tuple[SearchResult, str, str]] = {}
            for candidate in candidates:
                result, confidence, rationale = candidate
                try:
                    key = canonicalize_url(result.url)
                except ValueError as exc:
                    provider_errors.append(
                        {"provider": result.provider, "error": str(exc)}
                    )
                    continue
                if key not in unique_candidates:
                    unique_candidates[key] = candidate
                else:
                    existing = unique_candidates[key][0]
                    existing.metadata.setdefault("duplicate_queries", []).append(
                        result.query
                    )
                    existing.metadata.setdefault("duplicate_providers", []).append(
                        result.provider
                    )

            records: list[dict[str, object]] = []
            candidate_urls: list[str] = []
            documents_left = self.max_documents_per_product
            for key, (result, confidence, rationale) in unique_candidates.items():
                product_source_type_counts[result.source_type] += 1
                duplicate_of = global_urls.get(key)
                global_urls.setdefault(key, product.id)
                if key in existing_urls:
                    product_overlap_count += 1

                extracted_record = None
                extracted_text = ""
                if result.content_url and documents_left > 0:
                    extracted_record, extracted_text = _extract_if_configured(
                        result, self.fetcher, self.refresh
                    )
                    if extracted_record and "error" in extracted_record:
                        product_extraction_failure_count += 1
                    elif extracted_record:
                        product_retrieved_count += 1
                        documents_left -= 1
                elif result.provider == self.bing.name and documents_left > 0:
                    extracted_record, extracted_text = _extract_if_configured(
                        result, self.fetcher, self.refresh
                    )
                    if extracted_record and "error" in extracted_record:
                        product_extraction_failure_count += 1
                    elif extracted_record:
                        product_retrieved_count += 1
                        documents_left -= 1

                record = source_record(
                    result=result,
                    match_confidence=confidence,
                    matching_rationale=rationale,
                    retrieved_at=run_at,
                    content_sha256=(
                        extracted_record.get("content_sha256")
                        if extracted_record and not extracted_record.get("error")
                        else None
                    ),
                    extracted_text=extracted_text or "",
                )
                if extracted_record:
                    record["retrieval"] = extracted_record
                if duplicate_of and duplicate_of != product.id:
                    record["duplicate_of_product_id"] = duplicate_of
                if key in existing_urls:
                    record["overlaps_existing_research_source"] = True
                records.append(record)
                candidate_urls.append(key)

            bundle = _review_bundle(
                product,
                run_at,
                records,
                provider_notes,
                provider_errors,
            )
            _package_product(run_root, bundle)
            completed[product.id] = {
                "name": product.name,
                "category": product.category,
                "batch": product.batch,
                "processed_at": run_at,
                "queries_generated": len(generate_queries(product)),
                "source_candidates": len(records),
                "provider_errors": len(provider_errors),
                "provider_notes": provider_notes,
                "package_path": str(
                    Path("review-package")
                    / f"batch-{product.batch:02d}"
                    / f"{product.id}-{product_slug(product)}"
                ),
                "candidate_source_ids": [record["id"] for record in records],
                "candidate_urls": candidate_urls,
                "sources_retrieved": product_retrieved_count,
                "extraction_failures": product_extraction_failure_count,
                "existing_source_overlaps": product_overlap_count,
                "source_candidates_by_type": dict(product_source_type_counts),
            }
            report["updated_at"] = utc_now()
            report["totals"] = _calculate_totals(completed, selected)
            _write_json(report_path, report)

        report["finished_at"] = utc_now()
        report["totals"] = _calculate_totals(completed, selected)
        _write_json(report_path, report)
        self._write_run_summaries(run_root, report, selected)
        return run_root

    @staticmethod
    def _write_run_summaries(
        run_root: Path, report: dict[str, object], selected: tuple[Product, ...]
    ) -> None:
        products = report["products"]
        assert isinstance(products, dict)
        for batch in range(1, 6):
            items = [
                product
                for product in selected
                if product.batch == batch and product.id in products
            ]
            lines = [
                f"# Automated source-discovery summary: Batch {batch}",
                "",
                "This is an unverified discovery inventory, not a research conclusion.",
                "Human review is required before any source is added to a published dossier.",
                "",
                "| Product ID | Product | Candidate sources | Search/provider errors |",
                "|---|---|---:|---:|",
            ]
            for product in items:
                result = products[product.id]
                lines.append(
                    f"| {product.id} | {product.name} | "
                    f"{result['source_candidates']} | {result['provider_errors']} |"
                )
            path = run_root / "batch-summaries" / f"batch-{batch:02d}.md"
            _write_text(path, "\n".join(lines))

        totals = report.get("totals", {})
        errors = sum(
            int(item.get("provider_errors", 0))
            for item in products.values()
            if isinstance(item, dict)
        )
        lines = [
            "# Automated research pipeline run",
            "",
            f"- Run ID: `{report['run_id']}`",
            f"- Products completed: {totals.get('products_completed', 0)} / "
            f"{totals.get('products_requested', 0)}",
            f"- Candidate sources: {totals.get('source_candidates', 0)}",
            f"- Retrieved documents: {totals.get('sources_retrieved', 0)}",
            f"- Extraction failures: {totals.get('extraction_failures', 0)}",
            f"- Search/provider errors: {errors}",
            f"- Existing-source overlaps: {totals.get('existing_source_overlaps', 0)}",
            "",
            "## Limitations",
            "",
            "- Automated results remain unverified and unpublished.",
            "- No report values, laboratory credentials, standards or legal limits are inferred.",
            "- Search-provider coverage is limited to enabled providers and configured seed pages.",
            "- No overall safety score or brand-wide verdict is generated.",
            "- Existing research files were read for source-overlap checks and were not modified.",
        ]
        _write_text(run_root / "FINAL-RESEARCH-SUMMARY.md", "\n".join(lines))
        _write_text(
            run_root / "research-quality-audit.md",
            "\n".join(
                [
                    "# Automated discovery quality audit",
                    "",
                    "This run audits discovery coverage only. It does not certify research.",
                    "",
                    f"- Products requested: {totals.get('products_requested', 0)}",
                    f"- Products completed: {totals.get('products_completed', 0)}",
                    f"- Candidate sources: {totals.get('source_candidates', 0)}",
                    f"- Provider errors: {errors}",
                    f"- Existing-source overlaps: {totals.get('existing_source_overlaps', 0)}",
                    "",
                    "All candidate records remain in `review-package/` with unverified "
                    "source/evidence statuses and unpublished status. The canonical "
                    "`docs/research/research-quality-audit.md` is not overwritten.",
                ]
            ),
        )


def select_products(
    catalogue_path: Path,
    product_id: str | None = None,
    batch_number: int | None = None,
    all_products: bool = False,
) -> tuple[Product, ...]:
    catalogue = load_catalogue(catalogue_path)
    if product_id:
        matches = tuple(product for product in catalogue if product.id == product_id)
        if not matches:
            raise ValueError(f"Unknown product ID {product_id!r}.")
        return matches
    if batch_number:
        if batch_number not in range(1, 6):
            raise ValueError("Batch number must be from 1 to 5.")
        return tuple(product for product in catalogue if product.batch == batch_number)
    if all_products:
        return catalogue
    raise ValueError("Choose --product, --batch, or --all.")


def _calculate_totals(
    completed: dict[str, object], selected: tuple[Product, ...]
) -> dict[str, object]:
    totals: Counter[str] = Counter()
    source_types: Counter[str] = Counter()
    for item in completed.values():
        if not isinstance(item, dict):
            continue
        for field in (
            "source_candidates",
            "sources_retrieved",
            "extraction_failures",
            "existing_source_overlaps",
        ):
            totals[field] += int(item.get(field, 0))
        source_types.update(item.get("source_candidates_by_type", {}))
    return {
        "products_requested": len(selected),
        "products_completed": len(completed),
        **totals,
        "source_candidates_by_type": dict(source_types),
    }


def configured_seed_urls() -> tuple[str, ...]:
    import os

    return tuple(
        value.strip()
        for value in os.getenv("TALK4FOOD_CRAWL_SEEDS", "").split(",")
        if value.strip()
    )
