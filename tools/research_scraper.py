#!/usr/bin/env python
"""Discover public food-research sources and append them as unverified leads."""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import logging
import os
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "docs" / "research" / "PRODUCT-CATALOGUE.md"
CACHE_PATH = Path.home() / ".cache" / "talk4food" / "research-scraper.sqlite3"
USER_AGENT = "Talk4FoodResearchScraper/1.0 (public research discovery)"
MAX_RESPONSE_BYTES = 12 * 1024 * 1024
MAX_DOCUMENTS_PER_PRODUCT = 5
REQUEST_INTERVAL = 0.35
STATUS_UNVERIFIED = "SOURCE_FOUND_NOT_FULLY_VERIFIED"
PUBLICATION_UNPUBLISHED = "not_published"

TOPICS = (
    ("fssai_standards", "FSSAI standards regulations amendments"),
    ("adulteration_contaminants", "adulteration contaminants quality India"),
    ("laboratory_reports", "laboratory testing report results India"),
    ("government_enforcement", "government FSSAI enforcement recall testing India"),
    ("scientific_studies", "scientific study analysis food safety India"),
)

ALIASES = {
    "TF-P001": ("chhena", "chhana"),
    "TF-P002": ("doodh",),
    "TF-P003": ("clarified butter",),
    "TF-P004": ("shahad",),
    "TF-P005": ("haldi",),
    "TF-P006": ("lal mirch", "red chili powder"),
    "TF-P007": ("sarson oil",),
    "TF-P008": ("basmati rice",),
    "TF-P009": ("gram flour", "chickpea flour"),
    "TF-P010": ("packaged juice", "fruit juice"),
    "TF-P011": ("sunflower oil",),
    "TF-P012": ("peanut oil", "moongphali oil"),
    "TF-P013": ("nariyal oil",),
    "TF-P014": ("sesame oil", "til oil"),
    "TF-P015": ("dhania powder", "coriander powder"),
    "TF-P016": ("jeera", "cumin"),
    "TF-P017": ("kali mirch", "black peppercorn"),
    "TF-P018": ("kesar", "saffron"),
    "TF-P019": ("hing", "asafoetida"),
    "TF-P020": ("atta", "whole wheat flour"),
    "TF-P021": ("non basmati rice",),
    "TF-P022": ("arhar dal", "pigeon pea"),
    "TF-P023": ("split chickpea",),
    "TF-P024": ("moong dal", "mung bean"),
    "TF-P025": ("urad dal", "black gram"),
    "TF-P026": ("masoor dal", "red lentil"),
    "TF-P027": ("table sugar",),
    "TF-P028": ("gur", "unrefined cane sugar"),
    "TF-P029": ("iodized salt", "table salt"),
    "TF-P030": ("dahi", "yogurt"),
    "TF-P031": ("makhan",),
    "TF-P032": ("mawa", "khoya"),
    "TF-P033": ("bread loaf",),
    "TF-P034": ("sweet biscuits", "cookies"),
    "TF-P035": ("instant noodles",),
    "TF-P036": ("potato crisps",),
    "TF-P037": ("chai", "black tea"),
    "TF-P038": ("coffee powder",),
    "TF-P039": ("bottled water", "packaged water"),
    "TF-P040": ("hen eggs",),
}

_CATALOGUE_ROW = re.compile(
    r"^\|\s*(TF-P\d{3})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$"
)
_DATE_PATTERN = re.compile(
    r"\b(?:20\d{2}[-/]\d{1,2}[-/]\d{1,2}|"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\s+\d{1,2},?\s+20\d{2})\b",
    re.IGNORECASE,
)
_LOG = logging.getLogger("talk4food.research_scraper")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def product_batch(ordinal: int) -> int:
    if ordinal <= 5:
        return 1
    if ordinal <= 10:
        return 2
    return 3 + (ordinal - 11) // 10


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def load_catalogue(path: Path = CATALOGUE) -> list[dict[str, object]]:
    products: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _CATALOGUE_ROW.fullmatch(line.strip())
        if not match:
            continue
        product_id, name, category = (value.strip() for value in match.groups())
        ordinal = len(products) + 1
        expected_id = f"TF-P{ordinal:03d}"
        if product_id != expected_id:
            raise ValueError(f"Catalogue order mismatch: expected {expected_id}, got {product_id}.")
        products.append(
            {
                "id": product_id,
                "name": name,
                "category": category,
                "ordinal": ordinal,
                "batch": product_batch(ordinal),
                "aliases": ALIASES.get(product_id, ()),
            }
        )
    if len(products) != 40:
        raise ValueError(f"Expected 40 catalogue products; found {len(products)}.")
    return products


def generate_queries(product: dict[str, object]) -> list[tuple[str, str]]:
    terms = [str(product["name"]), *product["aliases"]]
    phrases = " OR ".join(f'"{term}"' for term in terms)
    return [
        (topic, f"({phrases}) {suffix}")
        for topic, suffix in TOPICS
    ]


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
        raise ValueError("Only absolute HTTP(S) source URLs are accepted.")
    if parts.username or parts.password:
        raise ValueError("Credential-bearing source URLs are not accepted.")
    host = parts.hostname.casefold()
    port = parts.port
    netloc = host if port is None else f"{host}:{port}"
    query = [
        (key, value)
        for key, value in parse_qs(parts.query, keep_blank_values=True).items()
        if not key.casefold().startswith("utm_")
        and key.casefold() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}
    ]
    flattened = sorted((key, value) for key, values in query for value in values)
    return urlunsplit(
        (parts.scheme.casefold(), netloc, parts.path.rstrip("/") or "/", urlencode(flattened), "")
    )


class Cache:
    def __init__(self, path: Path = CACHE_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS searches (
                    cache_key TEXT PRIMARY KEY,
                    fetched_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    canonical_url TEXT PRIMARY KEY,
                    fetched_at TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    text_excerpt TEXT NOT NULL,
                    page_count INTEGER
                );
                """
            )

    def get(self, table: str, key: str) -> object | None:
        if table not in {"searches", "documents"}:
            raise ValueError("Unsupported cache table.")
        with closing(sqlite3.connect(self.path)) as db:
            if table == "searches":
                row = db.execute(
                    "SELECT payload FROM searches WHERE cache_key=?", (key,)
                ).fetchone()
                return json.loads(row[0]) if row else None
            row = db.execute(
                """
                SELECT fetched_at, content_type, sha256, text_excerpt, page_count
                FROM documents WHERE canonical_url=?
                """,
                (key,),
            ).fetchone()
        if not row:
            return None
        return {
            "retrieved_at": row[0],
            "content_type": row[1],
            "content_sha256": row[2],
            "text_excerpt": row[3],
            "page_count": row[4],
            "from_cache": True,
        }

    def put_search(self, key: str, payload: list[dict[str, object]]) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO searches VALUES (?, ?, ?)",
                (key, utc_now(), json.dumps(payload, ensure_ascii=False)),
            )

    def put_document(self, key: str, payload: dict[str, object]) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO documents VALUES (?, ?, ?, ?, ?, ?)",
                (
                    key,
                    str(payload["retrieved_at"]),
                    str(payload["content_type"]),
                    str(payload["content_sha256"]),
                    str(payload["text_excerpt"]),
                    payload.get("page_count"),
                ),
            )


_last_request: dict[str, float] = {}


def request_bytes(url: str, max_bytes: int = MAX_RESPONSE_BYTES) -> tuple[bytes, str, str]:
    host = urlsplit(url).hostname or ""
    wait = REQUEST_INTERVAL - (time.monotonic() - _last_request.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last_request[host] = time.monotonic()
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/pdf,application/json,application/xml,text/plain,*/*;q=0.5",
        },
    )
    with urlopen(request, timeout=18) as response:
        content = response.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise ValueError(f"Response exceeds {max_bytes} byte limit.")
        content_type = response.headers.get_content_type().casefold()
        final_url = response.geturl()
    return content, content_type, final_url


class BingPageParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.results: list[dict[str, str]] = []
        self.current: dict[str, object] | None = None
        self.anchor: dict[str, object] | None = None
        self.li_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.casefold(): value or "" for key, value in attrs}
        if tag == "li":
            classes = values.get("class", "").split()
            if self.current is None and "b_algo" in classes:
                self.current = {"text": [], "links": []}
                self.li_depth = 1
            elif self.current is not None:
                self.li_depth += 1
        if self.current is not None and tag == "a" and values.get("href"):
            self.anchor = {"href": values["href"], "text": []}

    def handle_data(self, data: str) -> None:
        if self.current is not None:
            self.current["text"].append(data.strip())
            if self.anchor is not None:
                self.anchor["text"].append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self.current is not None and self.anchor is not None:
            links = self.current["links"]
            links.append(
                {
                    "href": str(self.anchor["href"]),
                    "text": " ".join(self.anchor["text"]).strip(),
                }
            )
            self.anchor = None
        elif tag == "li" and self.current is not None:
            self.li_depth -= 1
            if self.li_depth <= 0:
                links = self.current["links"]
                title_link = next(
                    (
                        {
                            **link,
                            "href": unwrap_bing_url(
                                urljoin(self.base_url, str(link["href"]))
                            ),
                        }
                        for link in links
                        if link["text"]
                        and urlsplit(
                            unwrap_bing_url(
                                urljoin(self.base_url, str(link["href"]))
                            )
                        ).hostname
                        and not (
                            urlsplit(
                                unwrap_bing_url(
                                    urljoin(self.base_url, str(link["href"]))
                                )
                            ).hostname
                            or ""
                        ).endswith("bing.com")
                    ),
                    None,
                )
                if title_link:
                    all_text = " ".join(str(part) for part in self.current["text"])
                    self.results.append(
                        {
                            "title": title_link["text"],
                            "url": urljoin(self.base_url, title_link["href"]),
                            "snippet": all_text[:1800],
                            "publication_date": extract_date(all_text) or "",
                        }
                    )
                self.current = None
                self.anchor = None


def extract_date(text: str) -> str | None:
    match = _DATE_PATTERN.search(text)
    return match.group(0) if match else None


def unwrap_bing_url(url: str) -> str:
    parts = urlsplit(url)
    if (parts.hostname or "").endswith("bing.com"):
        encoded = parse_qs(parts.query).get("u", [""])[0]
        if encoded.startswith("a1"):
            try:
                decoded = base64.urlsafe_b64decode(
                    encoded[2:] + "=" * (-len(encoded[2:]) % 4)
                ).decode("utf-8")
                if decoded.startswith(("http://", "https://")):
                    return decoded
            except (ValueError, UnicodeDecodeError):
                pass
    return url


def search_bing_public(query: str, limit: int = 5) -> list[dict[str, object]]:
    url = "https://www.bing.com/search?" + urlencode({"q": query, "count": limit, "setlang": "en-IN"})
    body, _, final_url = request_bytes(url)
    page = body.decode("utf-8", errors="replace")
    if re.search(r"captcha|verify you are human|unusual traffic", page, re.IGNORECASE):
        raise RuntimeError("Bing search returned an anti-automation challenge; stopping without bypass.")
    parser = BingPageParser(final_url)
    parser.feed(page)
    results = parser.results[:limit]
    for result in results:
        result["url"] = unwrap_bing_url(str(result["url"]))
    return results


def search_bing_api(query: str, limit: int = 5) -> list[dict[str, object]]:
    api_key = os.getenv("TALK4FOOD_BING_SEARCH_KEY")
    if not api_key:
        raise RuntimeError("TALK4FOOD_BING_SEARCH_KEY is not configured.")
    endpoint = os.getenv(
        "TALK4FOOD_BING_SEARCH_ENDPOINT",
        "https://api.bing.microsoft.com/v7.0/search",
    )
    url = endpoint + "?" + urlencode({"q": query, "count": limit, "mkt": "en-IN"})
    request = Request(url, headers={"Ocp-Apim-Subscription-Key": api_key, "User-Agent": USER_AGENT})
    with urlopen(request, timeout=18) as response:
        payload = json.loads(response.read(MAX_RESPONSE_BYTES + 1).decode("utf-8"))
    pages = payload.get("webPages", {}).get("value", [])
    return [
        {
            "title": item.get("name", ""),
            "url": item.get("url", ""),
            "snippet": item.get("snippet", ""),
            "publication_date": item.get("datePublished", ""),
        }
        for item in pages[:limit]
        if item.get("url")
    ]


def search_europe_pmc(product: dict[str, object], limit: int = 5) -> list[dict[str, object]]:
    terms = [str(product["name"]), *product["aliases"]]
    title_abs = " OR ".join(f'TITLE_ABS:"{term}"' for term in terms)
    query = f"({title_abs}) AND (adulteration OR contamination OR authenticity OR analysis OR quality)"
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(
        {"query": query, "format": "json", "resultType": "core", "pageSize": limit}
    )
    body, _, _ = request_bytes(url)
    payload = json.loads(body.decode("utf-8"))
    items = payload.get("resultList", {}).get("result", [])
    results: list[dict[str, object]] = []
    for item in items:
        doi = item.get("doi")
        pmid = item.get("pmid")
        pmcid = item.get("pmcid")
        if doi:
            source_url = f"https://doi.org/{doi}"
        elif pmid:
            source_url = f"https://europepmc.org/article/MED/{pmid}"
        elif pmcid:
            source_url = f"https://europepmc.org/article/PMC/{pmcid}"
        else:
            continue
        results.append(
            {
                "title": html.unescape(item.get("title", "")),
                "url": source_url,
                "snippet": html.unescape(item.get("abstractText", "") or "")[:1800],
                "publication_date": item.get("firstPublicationDate")
                or item.get("electronicPublicationDate")
                or "",
                "provider": "Europe PMC",
                "source_type": "scientific",
                "metadata": {
                    "doi": doi,
                    "pmid": pmid,
                    "pmcid": pmcid,
                    "journal": item.get("journalInfo", {}).get("journal", {}).get("title"),
                    "authors": item.get("authorString"),
                    "open_access": item.get("isOpenAccess") == "Y",
                },
            }
        )
    return results


def cached_search(
    cache: Cache,
    provider: str,
    query: str,
    search_fn,
) -> list[dict[str, object]]:
    key = hashlib.sha256(f"{provider}\n{query}".encode("utf-8")).hexdigest()
    cached = cache.get("searches", key)
    if isinstance(cached, list):
        return cached
    results = search_fn(query)
    cache.put_search(key, results)
    return results


def extract_document(
    cache: Cache, url: str
) -> tuple[dict[str, object], bool]:
    key = canonical_url(url)
    cached = cache.get("documents", key)
    if cached is not None:
        return cached, str(cached["content_type"]).casefold() == "application/pdf"
    body, content_type, final_url = request_bytes(url)
    if content_type not in {"text/html", "application/xhtml+xml", "application/pdf", "text/plain"}:
        if final_url.casefold().split("?", 1)[0].endswith(".pdf"):
            content_type = "application/pdf"
        elif body.lstrip().startswith((b"<!doctype html", b"<html", b"<")):
            content_type = "text/html"
        else:
            raise ValueError(f"Unsupported source content type: {content_type}")

    page_count = None
    if content_type == "application/pdf":
        import pdfplumber

        text_parts: list[str] = []
        with pdfplumber.open(BytesIO(body)) as pdf:
            page_count = len(pdf.pages)
            for page in pdf.pages[:30]:
                text = page.extract_text() or ""
                if text:
                    text_parts.append(text)
        excerpt = "\n\n".join(text_parts)[:8000]
    elif content_type == "text/html" or content_type == "application/xhtml+xml":
        excerpt = extract_html_text(body)[:8000]
    else:
        excerpt = body.decode("utf-8", errors="replace")[:8000]

    record: dict[str, object] = {
        "retrieved_at": utc_now(),
        "content_type": content_type,
        "content_sha256": hashlib.sha256(body).hexdigest(),
        "text_excerpt": excerpt,
        "page_count": page_count,
        "final_url": final_url,
        "from_cache": False,
    }
    cache.put_document(key, record)
    return record, content_type == "application/pdf"


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        if tag.casefold() in {"script", "style", "noscript", "svg"}:
            self._hidden_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.casefold() in {"script", "style", "noscript", "svg"} and self._hidden_depth:
            self._hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text and self._hidden_depth == 0:
            self.parts.append(text)


def extract_html_text(content: bytes) -> str:
    parser = TextExtractor()
    parser.feed(content.decode("utf-8", errors="replace"))
    return " ".join(parser.parts)


def classify_source(
    url: str, title: str, snippet: str, provider: str
) -> tuple[str, str]:
    host = (urlsplit(url).hostname or "").casefold()
    text = f"{title} {snippet}".casefold()
    if provider == "Europe PMC" or any(
        domain in host for domain in ("europepmc.org", "pubmed.", "doi.org", "sciencedirect.com")
    ):
        return "scientific", "Indexed scientific or journal source; article itself still requires review."
    if "consumer voice" in text or "comparative test" in text or "independent testing" in text:
        return "independent testing", "Testing-oriented source wording; independence and original report require review."
    if host.endswith((".gov.in", ".gov", ".nic.in")) or any(
        domain in host for domain in ("fssai.gov.in", "egazette.gov.in", "nabl-india.org")
    ):
        return "official", "Government or accreditation-domain URL; record and applicability require review."
    if any(term in host or term in text for term in ("laboratory", "lab report", "test lab", "testing lab")):
        return "laboratory", "Laboratory-related domain or wording; report authenticity is not established."
    if any(
        brand in host
        for brand in ("amul", "britannia", "motherdairy", "nestle", "dabur", "patanjali", "fortune", "itc", "tata")
    ) or "manufacturer declaration" in text:
        return "manufacturer", "Likely manufacturer-hosted or declared content; self-declared information."
    return "news", "Unclassified public result; retained as a secondary/news lead for human review."


def confidence_for_product(
    product: dict[str, object], title: str, snippet: str
) -> tuple[str, str]:
    text_title = title.casefold()
    text_snippet = snippet.casefold()
    terms = [str(product["name"]), *product["aliases"]]
    for term in terms:
        if term.casefold() in text_title:
            return "high", f"Product name or alias appears in title: {term}."
    for term in terms:
        if term.casefold() in text_snippet:
            return "medium", f"Product name or alias appears in snippet: {term}."
    return "low", "Query is product-specific but result text lacks a direct product match."


def locate_product_folder(product: dict[str, object]) -> Path:
    batch_dir = ROOT / "docs" / "research" / f"batch-{int(product['batch']):02d}"
    names = [str(product["name"])]
    if names[0].casefold().endswith(" powder"):
        names.append(names[0][: -len(" powder")])
    for name in names:
        folder = batch_dir / slug(name)
        if folder.is_dir():
            return folder
    return batch_dir / slug(str(product["name"]))


def write_json_atomic(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def collect_product(
    product: dict[str, object], cache: Cache, use_bing_api: bool
) -> dict[str, int | str | list[str]]:
    errors: list[str] = []
    discovered: dict[str, dict[str, object]] = {}
    source_provider = "Bing API" if use_bing_api else "Bing public search page"

    for topic, query in generate_queries(product):
        try:
            provider_key = "bing_api" if use_bing_api else "bing_public"
            search_fn = (
                (lambda value: search_bing_api(value))
                if use_bing_api
                else (lambda value: search_bing_public(value))
            )
            results = cached_search(cache, provider_key, query, search_fn)
            for result in results:
                result.setdefault("provider", source_provider)
                result.setdefault("source_type", "")
                result.setdefault("topic", topic)
                result.setdefault("query", query)
                try:
                    url = canonical_url(str(result["url"]))
                except (KeyError, ValueError) as exc:
                    errors.append(f"{topic}: invalid result URL ({exc})")
                    continue
                existing = discovered.get(url)
                if existing:
                    existing["matched_queries"].append(query)
                    continue
                result["url"] = url
                result["matched_queries"] = [query]
                discovered[url] = result
        except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError) as exc:
            errors.append(f"{topic}: {exc}")

    scientific_query = " ".join(
        f'"{term}"' for term in (str(product["name"]), *product["aliases"])
    )
    scientific_cache_key = hashlib.sha256(
        f"europe_pmc\n{product['id']}\n{scientific_query}".encode("utf-8")
    ).hexdigest()
    try:
        scientific = cache.get("searches", scientific_cache_key)
        if not isinstance(scientific, list):
            scientific = search_europe_pmc(product)
            cache.put_search(scientific_cache_key, scientific)
        for result in scientific:
            result.setdefault("topic", "scientific_studies")
            result.setdefault("query", scientific_query)
            url = canonical_url(str(result["url"]))
            if url not in discovered:
                result["matched_queries"] = [scientific_query]
                discovered[url] = result
    except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError) as exc:
        errors.append(f"scientific_studies: {exc}")

    product_folder = locate_product_folder(product)
    source_path = product_folder / "sources.json"
    if source_path.exists():
        existing_sources = json.loads(source_path.read_text(encoding="utf-8"))
        if not isinstance(existing_sources, list):
            raise ValueError(f"Expected a JSON array in {source_path}.")
    else:
        existing_sources = []
    known_urls = set()
    for source in existing_sources:
        if isinstance(source, dict) and isinstance(source.get("url"), str):
            try:
                known_urls.add(canonical_url(source["url"]))
            except ValueError:
                continue

    candidates: list[dict[str, object]] = []
    pdfs_extracted = 0
    for index, result in enumerate(discovered.values()):
        title = html.unescape(str(result.get("title", ""))).strip()
        snippet = html.unescape(str(result.get("snippet", ""))).strip()
        url = str(result["url"])
        provider = str(result.get("provider", source_provider))
        classification, rationale = classify_source(url, title, snippet, provider)
        match_confidence, match_rationale = confidence_for_product(product, title, snippet)
        retrieval: dict[str, object] | None = None
        retrieval_error = None
        if index < MAX_DOCUMENTS_PER_PRODUCT:
            try:
                retrieval, is_pdf = extract_document(cache, url)
                if is_pdf and not retrieval.get("from_cache"):
                    pdfs_extracted += 1
            except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError, ImportError) as exc:
                retrieval_error = str(exc)
                errors.append(f"retrieve {url}: {exc}")
            except Exception as exc:
                retrieval_error = f"{type(exc).__name__}: {exc}"
                errors.append(f"retrieve {url}: {retrieval_error}")

        source_id = "AUTO-" + hashlib.sha256(
            f"{product['id']}\n{url}".encode("utf-8")
        ).hexdigest()[:16]
        record: dict[str, object] = {
            "id": source_id,
            "product_id": product["id"],
            "product_name": product["name"],
            "source_type": classification,
            "source_classification": classification,
            "classification_rationale": rationale,
            "organization": urlsplit(url).hostname,
            "title": title or None,
            "url": url,
            "snippet": snippet[:1800] or None,
            "publication_date": result.get("publication_date") or extract_date(snippet),
            "retrieved_at": utc_now(),
            "provider": provider,
            "search_topic": result.get("topic"),
            "search_query": result.get("query"),
            "matched_queries": result.get("matched_queries", []),
            "product_match": {
                "confidence": match_confidence,
                "rationale": match_rationale,
            },
            "source_verification_status": STATUS_UNVERIFIED,
            "evidence_verification_status": STATUS_UNVERIFIED,
            "publication_status": PUBLICATION_UNPUBLISHED,
            "retrieval": retrieval,
            "notes": (
                "Automated discovery candidate; inspect original source. "
                "No standard, laboratory result, or verification status is inferred."
            ),
        }
        if retrieval_error:
            record["retrieval_error"] = retrieval_error
        candidates.append(record)

    new_sources = [record for record in candidates if record["url"] not in known_urls]
    if candidates or not source_path.exists():
        product_folder.mkdir(parents=True, exist_ok=True)
        write_json_atomic(source_path, [*existing_sources, *new_sources])

    run_id = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    gaps_path = product_folder / "research-gaps.md"
    old_gaps = gaps_path.read_text(encoding="utf-8") if gaps_path.exists() else (
        f"# Research gaps: {product['name']}\n\n"
        "- Verify applicable legal clauses, amendments and effective dates.\n"
        "- Locate original sample-specific laboratory and government records.\n"
        "- Verify source provenance, laboratory scope, methods and measurement units.\n"
        "- Human review is required before publication.\n"
    )
    section = f"## Automated source discovery — {run_id}"
    if section not in old_gaps:
        lines = [
            section,
            "",
            f"- Search candidates discovered: {len(candidates)}; newly appended: {len(new_sources)}.",
            f"- Search provider: {source_provider}; scientific provider: Europe PMC.",
            f"- PDFs extracted: {pdfs_extracted}.",
            "- Every candidate is unverified and unpublished; no evidence or standards were promoted.",
        ]
        if errors:
            lines.append("- Provider/retrieval issues: " + "; ".join(errors[:12]))
        elif not candidates:
            lines.append("- No source candidates were returned; absence is not evidence of compliance.")
        updated_gaps = old_gaps.rstrip() + "\n\n" + "\n".join(lines) + "\n"
        product_folder.mkdir(parents=True, exist_ok=True)
        temporary = gaps_path.with_suffix(gaps_path.suffix + ".tmp")
        temporary.write_text(updated_gaps, encoding="utf-8")
        os.replace(temporary, gaps_path)

    return {
        "product_id": str(product["id"]),
        "candidates": len(candidates),
        "added": len(new_sources),
        "pdfs": pdfs_extracted,
        "failures": errors,
    }


def select_products(
    products: list[dict[str, object]],
    all_products: bool,
    batch: int | None,
    product_id: str | None,
) -> list[dict[str, object]]:
    if product_id:
        selected = [item for item in products if item["id"] == product_id]
        if not selected:
            raise ValueError(f"Unknown product ID: {product_id}")
        return selected
    if batch is not None:
        if batch not in range(1, 6):
            raise ValueError("--batch must be from 1 to 5.")
        return [item for item in products if item["batch"] == batch]
    if all_products:
        return products
    raise ValueError("Choose exactly one of --all, --batch, or --product.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--all", action="store_true", dest="all_products")
    scope.add_argument("--batch", type=int)
    scope.add_argument("--product", metavar="TF-P001")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    if not os.getenv("TALK4FOOD_BING_SEARCH_KEY"):
        print(
            "No TALK4FOOD_BING_SEARCH_KEY configured; using public Bing search "
            "pages when accessible and Europe PMC for scientific leads.",
            file=sys.stderr,
        )
    try:
        products = select_products(
            load_catalogue(),
            all_products=args.all_products,
            batch=args.batch,
            product_id=args.product,
        )
        cache = Cache()
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 2

    use_bing_api = bool(os.getenv("TALK4FOOD_BING_SEARCH_KEY"))
    processed = candidates = added = pdfs = failures = 0
    for product in products:
        try:
            outcome = collect_product(product, cache, use_bing_api)
            processed += 1
            candidates += int(outcome["candidates"])
            added += int(outcome["added"])
            pdfs += int(outcome["pdfs"])
            product_failures = outcome["failures"]
            failures += len(product_failures)
            print(
                f"{outcome['product_id']}: candidates={outcome['candidates']}, "
                f"added={outcome['added']}, PDFs={outcome['pdfs']}, "
                f"failures={len(product_failures)}"
            )
        except Exception as exc:
            failures += 1
            _LOG.exception("Product %s failed", product["id"])
            print(f"{product['id']}: failed: {type(exc).__name__}: {exc}")

    print(
        f"Summary: products processed={processed}/{len(products)}, "
        f"sources found={candidates}, newly added={added}, "
        f"PDFs extracted={pdfs}, failures={failures}"
    )
    return 0 if processed == len(products) else 1


if __name__ == "__main__":
    raise SystemExit(main())
