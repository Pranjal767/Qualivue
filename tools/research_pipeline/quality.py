from __future__ import annotations

import re

from .catalogue import Product
from .providers import SearchResult


_UNIT_PATTERN = re.compile(
    r"\b(?:mg/kg|µg/kg|ug/kg|mg/L|µg/L|ug/L|CFU/g|CFU/ml|% m/m|ppm)\b",
    re.IGNORECASE,
)
_METHOD_PATTERN = re.compile(
    r"\b(?:IS\s*\d|ISO\s*\d|AOAC|HPLC|GC-MS|LC-MS|method|methodology)\b",
    re.IGNORECASE,
)
_FOOD_CONTEXT = re.compile(
    r"\b(food|foodstuff|spice|grain|dairy|milk|oil|juice|flour|adulterat|"
    r"test|standard|contamin|laborator|sample|brand|batch)\w*\b",
    re.IGNORECASE,
)


def _contains_phrase(text: str, phrase: str) -> bool:
    escaped = re.escape(phrase.casefold())
    return bool(re.search(rf"(?<!\w){escaped}(?!\w)", text.casefold()))


def match_product(result: SearchResult, product: Product) -> tuple[str, str]:
    title = result.title.casefold()
    combined = f"{result.title} {result.snippet}".casefold()
    exact_terms = sorted(
        (term for term in product.search_terms if _contains_phrase(title, term)),
        key=len,
        reverse=True,
    )
    if exact_terms:
        term = exact_terms[0]
        if len(term.split()) > 1 or _FOOD_CONTEXT.search(combined):
            return "high", f"Exact product term appears in title: {term!r}."
        return "medium", (
            f"Single-word product term appears in title with food context required: {term!r}."
        )

    snippet_terms = [
        term
        for term in product.search_terms
        if _contains_phrase(result.snippet, term)
    ]
    if snippet_terms and _FOOD_CONTEXT.search(combined):
        return "medium", f"Product term appears in result text: {snippet_terms[0]!r}."

    return "low", "No conservative exact product match found; human review required."


def assess_evidence_quality(
    result: SearchResult,
    extracted_text: str = "",
) -> dict[str, object]:
    """Report field completeness; never compute a food-safety score or verdict."""
    text = f"{result.title} {result.snippet} {extracted_text}"
    return {
        "source_primary_or_secondary": "candidate_source_type_requires_review",
        "product_category_match": "human_review_required",
        "original_report_identified": False,
        "sample_identified": False,
        "batch_identified": False,
        "laboratory_identified": False,
        "accreditation_scope_verifiable": False,
        "method_present_in_text": bool(_METHOD_PATTERN.search(text)),
        "measurement_unit_present_in_text": bool(_UNIT_PATTERN.search(text)),
        "applicable_standard_verified": False,
        "historical_test": None,
        "claim_support_assessed": False,
        "review_flags": [
            "Automated discovery is a lead, not verified evidence.",
            "No overall food-safety score or brand verdict is generated.",
        ],
    }


def source_record(
    result: SearchResult,
    match_confidence: str,
    matching_rationale: str,
    retrieved_at: str,
    content_sha256: str | None = None,
    extracted_text: str = "",
) -> dict[str, object]:
    import hashlib

    candidate_id = "AUTO-" + hashlib.sha256(result.url.encode("utf-8")).hexdigest()[:16]
    return {
        "id": candidate_id,
        "source_type": result.source_type,
        "organization": result.publisher,
        "title": result.title,
        "url": result.url,
        "publication_date": result.publication_date,
        "retrieved_at": retrieved_at,
        "source_verification_status": "SOURCE_FOUND_NOT_FULLY_VERIFIED",
        "evidence_verification_status": "SOURCE_FOUND_NOT_FULLY_VERIFIED",
        "publication_status": "not_published",
        "search_query": result.query,
        "provider": result.provider,
        "snippet": result.snippet,
        "metadata": result.metadata,
        "content_sha256": content_sha256,
        "match_confidence": match_confidence,
        "matching_rationale": matching_rationale,
        "quality_review": assess_evidence_quality(result, extracted_text),
        "notes": "Automated candidate. Verify the original source and evidence before dossier use.",
    }
