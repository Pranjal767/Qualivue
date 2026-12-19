from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpx


_TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
}
_ALLOWED_MEDIA_TYPES = {
    "application/json",
    "application/pdf",
    "application/xhtml+xml",
    "application/xml",
    "text/html",
    "text/plain",
    "text/xml",
}


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
        raise ValueError(f"Only absolute HTTP(S) URLs are allowed: {url!r}")
    if parts.username or parts.password:
        raise ValueError("Credentials embedded in URLs are not allowed.")
    hostname = parts.hostname.casefold()
    port = parts.port
    netloc = hostname if port is None else f"{hostname}:{port}"
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.casefold().startswith("utm_")
        and key.casefold() not in _TRACKING_PARAMETERS
    ]
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if path != "/":
        path = path.rstrip("/")
    return urlunsplit((parts.scheme.casefold(), netloc, path, urlencode(sorted(query)), ""))


class DomainRateLimiter:
    def __init__(self, minimum_interval: float = 0.5) -> None:
        if minimum_interval < 0:
            raise ValueError("minimum_interval cannot be negative.")
        self.minimum_interval = minimum_interval
        self._last_request: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, domain: str) -> None:
        with self._lock:
            now = time.monotonic()
            remaining = self.minimum_interval - (
                now - self._last_request.get(domain, float("-inf"))
            )
            if remaining > 0:
                time.sleep(remaining)
            self._last_request[domain] = time.monotonic()


@dataclass
class FetchResult:
    url: str
    canonical_url: str
    status_code: int
    media_type: str
    content: bytes
    content_sha256: str
    retrieved_at: str
    from_cache: bool = False


class DocumentCache:
    def __init__(self, database_path: Path) -> None:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path = database_path
        with closing(sqlite3.connect(database_path)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    canonical_url TEXT PRIMARY KEY,
                    original_url TEXT NOT NULL,
                    status_code INTEGER NOT NULL,
                    media_type TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    retrieved_at TEXT NOT NULL,
                    content BLOB NOT NULL
                )
                """
            )

    def get(self, url: str) -> FetchResult | None:
        key = canonicalize_url(url)
        with closing(sqlite3.connect(self.database_path)) as connection:
            row = connection.execute(
                """
                SELECT original_url, status_code, media_type, content_sha256,
                       retrieved_at, content
                FROM documents WHERE canonical_url = ?
                """,
                (key,),
            ).fetchone()
        if row is None:
            return None
        return FetchResult(
            url=row[0],
            canonical_url=key,
            status_code=row[1],
            media_type=row[2],
            content=bytes(row[5]),
            content_sha256=row[3],
            retrieved_at=row[4],
            from_cache=True,
        )

    def put(self, result: FetchResult) -> None:
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO documents
                (canonical_url, original_url, status_code, media_type,
                 content_sha256, retrieved_at, content)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.canonical_url,
                    result.url,
                    result.status_code,
                    result.media_type,
                    result.content_sha256,
                    result.retrieved_at,
                    result.content,
                ),
            )


class DocumentFetchError(RuntimeError):
    pass


class DocumentFetcher:
    def __init__(
        self,
        cache: DocumentCache,
        max_bytes: int = 12 * 1024 * 1024,
        retries: int = 2,
        minimum_interval: float = 0.5,
        timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        if max_bytes <= 0 or retries < 0:
            raise ValueError("max_bytes must be positive and retries non-negative.")
        self.cache = cache
        self.max_bytes = max_bytes
        self.retries = retries
        self.timeout_seconds = timeout_seconds
        self.limiter = DomainRateLimiter(minimum_interval)
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": "Talk4FoodResearchPipeline/0.1"},
        )

    def fetch(self, url: str, refresh: bool = False) -> FetchResult:
        canonical_url = canonicalize_url(url)
        if not refresh:
            cached = self.cache.get(canonical_url)
            if cached is not None:
                return cached

        host = urlsplit(canonical_url).hostname or ""
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            self.limiter.wait(host)
            try:
                with self.client.stream("GET", canonical_url) as response:
                    if response.status_code == 429 or response.status_code >= 500:
                        raise DocumentFetchError(
                            f"Retryable HTTP status {response.status_code} for {canonical_url}."
                        )
                    response.raise_for_status()
                    media_type = (
                        response.headers.get("content-type", "")
                        .split(";", 1)[0]
                        .strip()
                        .casefold()
                    )
                    if media_type not in _ALLOWED_MEDIA_TYPES:
                        raise DocumentFetchError(
                            f"Refusing unsupported content type {media_type!r} from {canonical_url}."
                        )
                    declared_size = response.headers.get("content-length")
                    if declared_size and int(declared_size) > self.max_bytes:
                        raise DocumentFetchError(
                            f"Document exceeds {self.max_bytes} byte limit: {canonical_url}."
                        )
                    chunks: list[bytes] = []
                    size = 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > self.max_bytes:
                            raise DocumentFetchError(
                                f"Document exceeds {self.max_bytes} byte limit: {canonical_url}."
                            )
                        chunks.append(chunk)
                    content = b"".join(chunks)
                    digest = hashlib.sha256(content).hexdigest()
                    result = FetchResult(
                        url=str(response.url),
                        canonical_url=canonicalize_url(str(response.url)),
                        status_code=response.status_code,
                        media_type=media_type,
                        content=content,
                        content_sha256=digest,
                        retrieved_at=datetime.now(timezone.utc).isoformat(),
                    )
                    self.cache.put(result)
                    return result
            except (httpx.TimeoutException, httpx.TransportError, DocumentFetchError) as exc:
                last_error = exc
                retryable = isinstance(
                    exc, (httpx.TimeoutException, httpx.TransportError)
                ) or "Retryable HTTP status" in str(exc)
                if attempt >= self.retries or not retryable:
                    break
                time.sleep(min(2**attempt, 8))
            except httpx.HTTPStatusError as exc:
                raise DocumentFetchError(
                    f"HTTP {exc.response.status_code} fetching {canonical_url}."
                ) from exc

        raise DocumentFetchError(f"Failed to fetch {canonical_url}: {last_error}") from last_error


class _PageParser(HTMLParser):
    def __init__(self, page_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.meta: dict[str, str] = {}
        self.tables: list[list[list[str]]] = []
        self.links: list[dict[str, str]] = []
        self._suppressed = 0
        self._in_title = False
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell_parts: list[str] | None = None
        self._active_link_index: int | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.casefold(): value or "" for key, value in attrs}
        tag = tag.casefold()
        if tag in {"script", "style", "noscript"}:
            self._suppressed += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            key = values.get("name") or values.get("property") or values.get("http-equiv")
            content = values.get("content")
            if key and content:
                self.meta[key.casefold()] = content.strip()
        if tag == "a" and values.get("href"):
            self.links.append(
                {
                    "url": urljoin(self.page_url, values["href"]),
                    "text": "",
                }
            )
            self._active_link_index = len(self.links) - 1
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell_parts = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.casefold()
        if tag in {"script", "style", "noscript"} and self._suppressed:
            self._suppressed -= 1
        if tag == "title":
            self._in_title = False
        if tag == "a":
            self._active_link_index = None
        if tag in {"td", "th"} and self._row is not None and self._cell_parts is not None:
            self._row.append(" ".join(self._cell_parts).strip())
            self._cell_parts = None
        elif tag == "tr" and self._table is not None and self._row is not None:
            if self._row:
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            if self._table:
                self.tables.append(self._table)
            self._table = None

    def handle_data(self, data: str) -> None:
        value = data.strip()
        if not value:
            return
        if self._in_title:
            self.title_parts.append(value)
        if self._suppressed == 0:
            self.text_parts.append(value)
        if self._cell_parts is not None:
            self._cell_parts.append(value)
        if self._active_link_index is not None:
            link = self.links[self._active_link_index]
            link["text"] = (
                f"{link['text']} {value}".strip()
            )


@dataclass
class ExtractedDocument:
    title: str | None
    text: str
    metadata: dict[str, str] = field(default_factory=dict)
    tables: list[list[list[str]]] = field(default_factory=list)
    table_pages: list[int | None] = field(default_factory=list)
    links: list[dict[str, str]] = field(default_factory=list)
    page_count: int | None = None


def extract_html(content: bytes, url: str) -> ExtractedDocument:
    parser = _PageParser(url)
    parser.feed(content.decode("utf-8", errors="replace"))
    links = parser.links
    return ExtractedDocument(
        title=" ".join(parser.title_parts).strip() or None,
        text=" ".join(parser.text_parts),
        metadata=parser.meta,
        tables=parser.tables,
        table_pages=[None] * len(parser.tables),
        links=links,
    )


def extract_pdf(content: bytes, max_pages: int = 100) -> ExtractedDocument:
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError(
            "PDF extraction requires pdfplumber; install tools/research_pipeline/requirements.txt."
        ) from exc

    text_parts: list[str] = []
    tables: list[list[list[str]]] = []
    table_pages: list[int | None] = []
    with pdfplumber.open(BytesIO(content)) as pdf:
        if len(pdf.pages) > max_pages:
            raise ValueError(f"PDF has {len(pdf.pages)} pages; limit is {max_pages}.")
        page_count = len(pdf.pages)
        for page_number, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text:
                text_parts.append(f"[Page {page_number}]\n{page_text}")
            for table in page.extract_tables() or []:
                normalized = [
                    [cell.strip() if cell else "" for cell in row]
                    for row in table
                ]
                if any(any(cell for cell in row) for row in normalized):
                    tables.append(normalized)
                    table_pages.append(page_number)
        metadata = {
            str(key): str(value)
            for key, value in (pdf.metadata or {}).items()
            if value is not None
        }
        title = metadata.get("Title")
    return ExtractedDocument(
        title=title,
        text="\n\n".join(text_parts),
        metadata=metadata,
        tables=tables,
        table_pages=table_pages,
        page_count=page_count,
    )


def extract_xml(content: bytes) -> ExtractedDocument:
    import xml.etree.ElementTree as ET

    root = ET.fromstring(content)
    text = " ".join(
        value.strip()
        for value in root.itertext()
        if value and value.strip()
    )
    title_element = root.find(".//article-title")
    return ExtractedDocument(
        title=" ".join(title_element.itertext()).strip()
        if title_element is not None
        else None,
        text=text,
    )


def extract_document(fetch_result: FetchResult) -> ExtractedDocument:
    media_type = fetch_result.media_type
    if media_type in {"application/pdf"}:
        return extract_pdf(fetch_result.content)
    if media_type in {"application/xml", "text/xml"}:
        return extract_xml(fetch_result.content)
    if media_type in {"text/html", "application/xhtml+xml"}:
        return extract_html(fetch_result.content, fetch_result.url)
    if media_type in {"application/json", "text/plain"}:
        return ExtractedDocument(
            title=None,
            text=fetch_result.content.decode("utf-8", errors="replace"),
        )
    raise ValueError(f"Unsupported document media type: {media_type}")
