import asyncio
import json
import logging
import re
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
from uuid import UUID

import httpx
from starlette.concurrency import run_in_threadpool

from . import open_food_facts as off
from .database import CatalogDatabase, DatabaseUnavailable
from .schemas import Alternative, Assessment, ProductPage, ProductSnapshot, Provenance, Recipe
from .scoring import assess, scoring_panel


logger = logging.getLogger(__name__)
SEARCH_TTL = 900
PROVIDER_PAGE_SIZE = 20
SEARCH_REQUEST_LIMIT = 10
SEARCH_WINDOW = 60
MAX_DISCOVERIES = 16


class CatalogUnavailable(Exception):
    pass


@dataclass
class Discovery:
    products: list[ProductSnapshot] = field(default_factory=list)
    seen: set[UUID] = field(default_factory=set)
    persisted: set[UUID] = field(default_factory=set)
    provider_page: int = 1
    india_only: bool = True
    finished: bool = False
    india_unavailable: bool = False

    def add_page(self, products: list[ProductSnapshot], has_more: bool) -> None:
        for product in products:
            if product.id in self.seen or product.in_india_market != self.india_only:
                continue
            self.products.append(product)
            self.seen.add(product.id)

        if has_more:
            self.provider_page += 1
        elif self.india_only:
            self.india_only = False
            self.provider_page = 1
        else:
            self.finished = True


class Catalog:
    def __init__(self, database: CatalogDatabase | None, live_enabled: bool, *, database_misconfigured=False):
        self.database = database
        self.database_misconfigured = database_misconfigured
        self.live_enabled = live_enabled
        seed_path = Path(__file__).resolve().parents[1] / "seeds" / "catalog.json"
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        self.demo_products = {
            product.id: product for product in (
                ProductSnapshot(
                    id=off.product_id("demo", item["source_key"]), source="demo",
                    fetched_at=datetime(2026, 12, 18, tzinfo=timezone.utc), **item,
                )
                for item in seed["products"]
            )
        }
        self.demo_recipes = seed["recipes"]
        self.recent_lock = Lock()
        self.recent: OrderedDict[UUID, ProductSnapshot] = OrderedDict()
        self.search_cache: OrderedDict[tuple, tuple[float, ProductPage]] = OrderedDict()
        self.upstream_lock = asyncio.Lock()
        self.discoveries: OrderedDict[tuple, tuple[float, Discovery]] = OrderedDict()
        self.search_requests: deque[float] = deque()
        self.next_lookup = 0.0

    def _remember(self, products: list[ProductSnapshot]):
        with self.recent_lock:
            for product in products:
                self.recent[product.id] = product
                self.recent.move_to_end(product.id)
            while len(self.recent) > 500:
                self.recent.popitem(last=False)

    def _persist(self, products: list[ProductSnapshot]):
        if self.database is not None:
            try:
                self.database.save_products(products)
            except DatabaseUnavailable as exc:
                logger.warning("%s", exc)
                raise CatalogUnavailable from None

    def _local(self, category=None, q="", brand="", demo_only=False, *, limit=300):
        products = {}
        database_failed = self.database_misconfigured and not demo_only
        barcode = q if off.BARCODE.fullmatch(q) else None
        terms = () if barcode else tuple(q.casefold().split())
        if not demo_only:
            if self.database is not None:
                try:
                    saved = self.database.find_products(
                        category=category, terms=terms, brand=brand, barcode=barcode, limit=limit,
                    )
                    products.update((product.id, product) for product in saved)
                except DatabaseUnavailable as exc:
                    logger.warning("%s", exc)
                    database_failed = True
            with self.recent_lock:
                for product in self.recent.values():
                    saved_product = products.get(product.id)
                    if saved_product is None or product.fetched_at > saved_product.fetched_at:
                        products[product.id] = product
        products.update(self.demo_products)
        matches = []
        for product in products.values():
            if category and product.category != category:
                continue
            if brand and (product.brand or "").casefold() != brand.casefold():
                continue
            if barcode:
                if barcode != product.barcode:
                    continue
            else:
                words = " ".join(filter(None, (
                    product.name, product.brand, product.variant, product.category,
                    product.category_name, product.product_code,
                )))
                if not all(token in words.casefold() for token in terms):
                    continue
            matches.append(product)
        matches.sort(key=lambda item: (
            item.source != "talk4food_research", item.source == "demo",
            not item.in_india_market,
            item.product_code if item.source == "talk4food_research" else item.name.casefold(),
            str(item.id),
        ))
        return matches, database_failed

    def curated_products(self):
        if self.database is None:
            raise CatalogUnavailable
        try:
            return self.database.curated_products()
        except DatabaseUnavailable:
            raise CatalogUnavailable from None

    def _claim_search_request(self):
        now = monotonic()
        while self.search_requests and now - self.search_requests[0] >= SEARCH_WINDOW:
            self.search_requests.popleft()
        if len(self.search_requests) >= SEARCH_REQUEST_LIMIT:
            raise CatalogUnavailable
        self.search_requests.append(now)

    async def _barcode_page(self, client, q, category, brand, page, page_size, *, persist=True):
        if page > 1:
            return ProductPage(items=[], page=page, page_size=page_size, has_more=False, catalog_mode="live")
        key = (q, category, brand.casefold(), page, page_size)
        found = self.search_cache.get(key)
        if found and found[0] > monotonic():
            self.search_cache.move_to_end(key)
            return found[1]
        now = monotonic()
        if now < self.next_lookup:
            raise CatalogUnavailable
        self.next_lookup = now + 4.1
        products, more = await off.search(client, q, category, brand, page, page_size)
        if not products:
            return None
        if persist:
            await run_in_threadpool(self._persist, products)
        self._remember(products)
        result = ProductPage(items=products, page=page, page_size=page_size, has_more=more, catalog_mode="live")
        if persist:
            self.search_cache[key] = (monotonic() + SEARCH_TTL, result)
            while len(self.search_cache) > 128:
                self.search_cache.popitem(last=False)
        return result

    async def _discovery_page(self, client, q, category, brand, page, page_size, *, persist=True):
        key = (q.casefold(), category, brand.casefold())
        found = self.discoveries.get(key)
        discovery = found[1] if found and found[0] > monotonic() else Discovery()
        self.discoveries[key] = (monotonic() + SEARCH_TTL, discovery)
        self.discoveries.move_to_end(key)
        while len(self.discoveries) > MAX_DISCOVERIES:
            self.discoveries.popitem(last=False)

        end = page * page_size
        retry_india = True
        # Fill the preferred stream first. Retaining its cursor and the global
        # cursor keeps pages stable when a result appears in both streams.
        while not discovery.finished and (
            len(discovery.products) < end or (len(discovery.products) == end and not discovery.india_only)
        ):
            try:
                self._claim_search_request()
                products, more = await off.search(
                    client, q, category, brand, discovery.provider_page, PROVIDER_PAGE_SIZE,
                    india_only=discovery.india_only,
                )
            except (httpx.HTTPError, ValueError, CatalogUnavailable) as error:
                if discovery.india_only and isinstance(error, httpx.HTTPStatusError) and 500 <= error.response.status_code < 600:
                    if retry_india and not error.response.headers.get("Retry-After"):
                        retry_india = False
                        continue
                    if not discovery.products:
                        # Keep the global feed distinct for the rest of this pagination window.
                        discovery.india_only = False
                        discovery.india_unavailable = True
                        discovery.provider_page = 1
                        continue
                if len(discovery.products) >= end:
                    break
                raise
            discovery.add_page(products, more)

        products = discovery.products[end - page_size:end]
        if not products and page == 1:
            return None
        unsaved = [product for product in products if product.id not in discovery.persisted]
        if persist and unsaved:
            await run_in_threadpool(self._persist, unsaved)
            discovery.persisted.update(product.id for product in unsaved)
        self._remember(products)
        return ProductPage(
            items=products, page=page, page_size=page_size,
            has_more=len(discovery.products) > end or not discovery.finished, catalog_mode="live",
            india_search_available=not discovery.india_unavailable,
        )

    async def search(self, client, q, category, brand, page, page_size, *, demo_only=False, persist=True):
        local, database_failed = await run_in_threadpool(
            self._local, category, q, brand, demo_only, limit=page * page_size + 1,
        )
        start = (page - 1) * page_size
        if any(product.source == "talk4food_research" for product in local):
            return ProductPage(
                items=local[start:start + page_size], page=page, page_size=page_size,
                has_more=len(local) > start + page_size, catalog_mode="cached",
            )

        live_empty = True
        supports_live_category = category is None or category in off.CATEGORIES
        if self.live_enabled and not demo_only and supports_live_category:
            async with self.upstream_lock:
                try:
                    if off.BARCODE.fullmatch(q):
                        result = await self._barcode_page(client, q, category, brand, page, page_size, persist=persist)
                    else:
                        result = await self._discovery_page(client, q, category, brand, page, page_size, persist=persist)
                    if result is not None:
                        return result
                except (httpx.HTTPError, ValueError, CatalogUnavailable):
                    live_empty = False

        if not local and (not live_empty or database_failed):
            raise CatalogUnavailable
        return ProductPage(
            items=local[start:start + page_size], page=page, page_size=page_size,
            has_more=len(local) > start + page_size, catalog_mode="cached",
        )

    def get(self, product_id: UUID | str):
        if isinstance(product_id, str):
            if re.fullmatch(r"TF-P\d{3}", product_id):
                if self.database_misconfigured:
                    raise CatalogUnavailable
                if self.database is None:
                    return None
                try:
                    return self.database.get_product_by_code(product_id)
                except DatabaseUnavailable as exc:
                    logger.warning("%s", exc)
                    raise CatalogUnavailable from None
            try:
                product_id = UUID(product_id)
            except ValueError:
                return None
        with self.recent_lock:
            found = self.demo_products.get(product_id) or self.recent.get(product_id)
        if found is not None:
            return found
        if self.database_misconfigured:
            raise CatalogUnavailable
        if self.database is None:
            return None
        try:
            return self.database.get_product(product_id)
        except DatabaseUnavailable as exc:
            logger.warning("%s", exc)
            raise CatalogUnavailable from None

    def with_suggestions(self, result: Assessment, category, product_id=None):
        if category is None:
            return result
        found = []
        candidates, _ = self._local(category, demo_only=result.provenance[0].source == "demo")
        for candidate in candidates:
            if candidate.id == product_id:
                continue
            # Compare demonstration records separately from real products.
            if result.provenance[0].source in ("demo", "open_food_facts") and candidate.source != result.provenance[0].source:
                continue
            if result.provenance[0].source in ("manual_label", "confirmed_ocr") and candidate.source == "demo":
                continue
            if scoring_panel(candidate.label) is None:
                continue
            rating = assess(candidate.label, self.provenance(candidate)).rating
            if rating.stars is None or (result.rating.stars and rating.stars <= result.rating.stars):
                continue
            found.append(Alternative(
                product=candidate, stars=rating.stars, rubric_version=rating.rubric_version,
                comparison_reason="Higher Talk4Food rating in the same category." if result.rating.stars else "Rated option in the same category.",
            ))
        result.alternatives = sorted(found, key=lambda item: (-item.stars, str(item.product.id)))[:3]
        result.recipes = self._recipes(category)[:2]
        return result

    def _recipes(self, category):
        if self.database is not None:
            try:
                recipes = self.database.find_recipes(category)
                if recipes:
                    return recipes
            except DatabaseUnavailable as exc:
                logger.warning("%s", exc)
        return [Recipe.model_validate(item) for item in self.demo_recipes if item["category"] == category]

    @staticmethod
    def provenance(product: ProductSnapshot):
        return Provenance(source=product.source, source_url=product.source_url, observed_at=product.fetched_at)
