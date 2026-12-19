from __future__ import annotations

from dataclasses import dataclass

from .catalogue import Product


@dataclass(frozen=True)
class ResearchQuery:
    product_id: str
    topic: str
    query: str
    target_domains: tuple[str, ...] = ()


_TOPICS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "fssai_standard",
        "FSSAI standard regulation amendment",
        ("fssai.gov.in",),
    ),
    (
        "adulteration",
        "food adulteration",
        (),
    ),
    (
        "laboratory_report",
        "laboratory test report brand batch",
        (),
    ),
    (
        "government_testing",
        "government food safety surveillance testing",
        ("fssai.gov.in", "consumeraffairs.gov.in", "consumerhelpline.gov.in"),
    ),
    (
        "enforcement_recall",
        "enforcement seizure recall notice",
        ("fssai.gov.in", "egazette.gov.in"),
    ),
    (
        "independent_testing",
        "independent consumer laboratory testing",
        (),
    ),
    (
        "scientific_study",
        "peer reviewed scientific study food safety",
        ("europepmc.org", "pubmed.ncbi.nlm.nih.gov"),
    ),
    (
        "contaminants",
        "contaminants residues toxins quality parameters",
        (),
    ),
    (
        "analytical_method",
        "official analytical method food testing",
        ("fssai.gov.in", "nabl-india.org"),
    ),
)


def generate_queries(product: Product) -> tuple[ResearchQuery, ...]:
    terms = tuple(dict.fromkeys(product.search_terms))
    quoted_terms = " OR ".join(f'"{term}"' for term in terms)
    return tuple(
        ResearchQuery(
            product_id=product.id,
            topic=topic,
            query=f"({quoted_terms}) {suffix}",
            target_domains=domains,
        )
        for topic, suffix, domains in _TOPICS
    )


def europe_pmc_query(product: Product) -> str:
    terms = " OR ".join(
        f'TITLE_ABS:"{term}"' for term in dict.fromkeys(product.search_terms)
    )
    return (
        f"({terms}) AND "
        "(adulteration OR contamination OR authenticity OR analysis OR "
        "food safety OR quality)"
    )
