from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import httpx

from .catalogue import Product
from .queries import ResearchQuery, europe_pmc_query


class ProviderUnavailable(RuntimeError):
    pass


@dataclass
class SearchResult:
    provider: str
    product_id: str
    query: str
    topic: str
    title: str
    url: str
    snippet: str = ""
    source_type: str = "other"
    publisher: str | None = None
    publication_date: str | None = None
    content_url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _primary_domain(url: str) -> str:
    return (urlparse(url).hostname or "").casefold().removeprefix("www.")


class EuropePmcProvider:
    name = "europe_pmc"
    endpoint = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": "Talk4FoodResearchPipeline/0.1"},
        )

    def search(self, product: Product, limit: int = 8) -> tuple[str, list[SearchResult]]:
        query = europe_pmc_query(product)
        response = self.client.get(
            self.endpoint,
            params={
                "query": query,
                "format": "json",
                "resultType": "core",
                "pageSize": min(max(limit, 1), 100),
            },
        )
        response.raise_for_status()
        payload = response.json()
        raw_results = payload.get("resultList", {}).get("result", [])
        results: list[SearchResult] = []
        for item in raw_results:
            doi = item.get("doi")
            pmid = item.get("pmid")
            pmcid = item.get("pmcid")
            url = (
                f"https://doi.org/{doi}"
                if doi
                else f"https://europepmc.org/article/MED/{pmid}"
            )
            content_url = (
                f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
                if pmcid and item.get("isOpenAccess") == "Y"
                else None
            )
            journal = item.get("journalInfo", {}).get("journal", {}).get("title")
            authors = item.get("authorString")
            results.append(
                SearchResult(
                    provider=self.name,
                    product_id=product.id,
                    query=query,
                    topic="scientific_study",
                    title=item.get("title", ""),
                    url=url,
                    snippet=item.get("abstractText", "") or "",
                    source_type="peer_reviewed_research",
                    publisher=journal,
                    publication_date=item.get("firstPublicationDate")
                    or item.get("electronicPublicationDate"),
                    content_url=content_url,
                    metadata={
                        "doi": doi,
                        "pmid": pmid,
                        "pmcid": pmcid,
                        "authors": authors,
                        "journal": journal,
                        "publication_year": item.get("pubYear"),
                        "is_open_access": item.get("isOpenAccess") == "Y",
                    },
                )
            )
        return query, results


class BingWebSearchProvider:
    name = "bing_web_search"

    def __init__(
        self,
        api_key: str | None = None,
        endpoint: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("TALK4FOOD_BING_SEARCH_KEY")
        self.endpoint = endpoint or os.getenv(
            "TALK4FOOD_BING_SEARCH_ENDPOINT",
            "https://api.bing.microsoft.com/v7.0/search",
        )
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": "Talk4FoodResearchPipeline/0.1"},
        )

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def search(
        self, product: Product, query: ResearchQuery, limit: int = 5
    ) -> list[SearchResult]:
        if not self.api_key:
            raise ProviderUnavailable(
                "Bing search skipped: set TALK4FOOD_BING_SEARCH_KEY to enable it."
            )

        text = query.query
        if query.target_domains:
            domains = " OR ".join(f"site:{domain}" for domain in query.target_domains)
            text = f"{text} ({domains})"

        response = self.client.get(
            self.endpoint,
            params={"q": text, "count": min(max(limit, 1), 50), "mkt": "en-IN"},
            headers={"Ocp-Apim-Subscription-Key": self.api_key},
        )
        response.raise_for_status()
        pages = response.json().get("webPages", {}).get("value", [])
        results: list[SearchResult] = []
        for page in pages:
            url = page.get("url")
            if not url:
                continue
            results.append(
                SearchResult(
                    provider=self.name,
                    product_id=product.id,
                    query=text,
                    topic=query.topic,
                    title=page.get("name", ""),
                    url=url,
                    snippet=page.get("snippet", ""),
                    source_type=query.topic,
                    publisher=_primary_domain(url) or None,
                    publication_date=page.get("datePublished"),
                    metadata={
                        "date_last_crawled": page.get("dateLastCrawled"),
                        "display_url": page.get("displayUrl"),
                    },
                )
            )
        return results
