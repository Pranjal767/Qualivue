import unittest

import httpx

from app.catalog import Catalog
from app.open_food_facts import normalize, search

INDIA = "en:india"
UK = "en:united-kingdom"


def record(code, name, *, brand="Example brand", countries=None):
    data = {"code": code, "product_name": name, "brands": brand, "categories_tags": ["en:breakfast-cereals"]}
    if countries is not None:
        data["countries_tags"] = countries
    return data


def page(products, count=None):
    return httpx.Response(200, json={"products": products, "count": len(products) if count is None else count})


class MarketDiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_barcode_scanner_can_lookup_without_writing_the_catalog(self):
        raw = record("1000000000011", "Scanned cereal", countries=[INDIA])

        class DatabaseSpy:
            def __init__(self):
                self.saved = []

            def find_products(self, **_):
                return []

            def save_products(self, products):
                self.saved.extend(products)

        database = DatabaseSpy()
        catalog = Catalog(database, live_enabled=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"product": raw}))) as client:
            result = await catalog.search(client, raw["code"], None, "", 1, 20, persist=False)

        self.assertEqual([item.name for item in result.items], ["Scanned cereal"])
        self.assertEqual(database.saved, [])
        self.assertIsNotNone(catalog.get(result.items[0].id))
        self.assertEqual(catalog.search_cache, {})

    async def test_india_market_ranks_first_across_pages_with_global_fallback_and_deduplication(self):
        first = record("1000000000001", "First cereal", brand="International brand", countries=[INDIA, UK])
        second = record("1000000000002", "Second cereal", countries=[INDIA])
        global_first = record("1000000000003", "Third cereal", countries=[UK])
        no_country = record("8900000000004", "Fourth cereal", brand="India Foods")
        requested = []

        def provider(request):
            params = request.url.params
            scope, upstream_page = params.get("countries_tags"), int(params["page"])
            requested.append((scope, upstream_page))
            self.assertEqual(params["categories_tags"], "en:breakfast-cereals")
            self.assertIn("countries_tags", params["fields"].split(","))
            if scope == INDIA:
                if upstream_page == 1:
                    return page([first], count=21)
                return page([first, second], count=21)
            return page([first, global_first, global_first, no_country])

        catalog = Catalog(None, live_enabled=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
            one = await catalog.search(client, "", "cereals", "", 1, 2)
            two = await catalog.search(client, "", "cereals", "", 2, 2)
            again = await catalog.search(client, "", "cereals", "", 1, 2)

        self.assertEqual([item.barcode for item in one.items], ["1000000000001", "1000000000002"])
        self.assertTrue(one.has_more)
        self.assertEqual(one.items[0].brand, "International brand")
        self.assertEqual(one.items[0].market.country_tags, [INDIA, UK])
        self.assertEqual(one.items[0].market.verification_status, "source_reported")
        self.assertEqual(one.items[0].market.source_url, one.items[0].source_url)
        self.assertEqual([item.barcode for item in two.items], ["1000000000003", "8900000000004"])
        self.assertFalse(two.has_more)
        self.assertIsNone(two.items[1].market)
        self.assertEqual(one, again)
        self.assertEqual(requested, [(INDIA, 1), (INDIA, 2), (None, 1)])
        self.assertEqual(catalog.get(one.items[0].id).market, one.items[0].market)

    async def test_keyword_search_uses_explicit_country_of_sale_and_fills_with_world_results(self):
        fallback = record("8900000000001", "Example oats", brand="India Foods", countries=[UK])
        seen = []

        def provider(request):
            params = request.url.params
            self.assertEqual(request.url.path, "/cgi/search.pl")
            self.assertEqual(params["search_terms"], "oats")
            self.assertEqual((params["tagtype_0"], params["tag_0"]), ("brands", "India Foods"))
            seen.append(params.get("tag_1"))
            if params.get("tag_1") == INDIA:
                self.assertEqual((params["tagtype_1"], params["tag_contains_1"]), ("countries", "contains"))
                return page([])
            return page([fallback])

        catalog = Catalog(None, live_enabled=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
            result = await catalog.search(client, "oats", None, "India Foods", 1, 20)
        self.assertEqual(seen, [INDIA, None])
        self.assertFalse(result.has_more)
        self.assertTrue(result.india_search_available)
        self.assertEqual(len(result.items), 1)
        self.assertEqual(result.items[0].market.country_tags, [UK])
        self.assertFalse(result.items[0].in_india_market)

    async def test_transient_india_error_retries_the_same_page_before_global_fallback(self):
        india = record("1000000000005", "India cereal", countries=[INDIA])
        india_calls = []

        def provider(request):
            if request.url.params.get("countries_tags") == INDIA:
                india_calls.append(request.url.params["page"])
                if len(india_calls) == 1:
                    return httpx.Response(503)
                return page([india])
            return page([])

        catalog = Catalog(None, live_enabled=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
            result = await catalog.search(client, "", "cereals", "", 1, 20)
        self.assertEqual(india_calls, ["1", "1"])
        self.assertTrue(result.india_search_available)
        self.assertTrue(result.items[0].in_india_market)

    async def test_country_query_failure_can_use_successful_global_feed(self):
        global_record = record("1000000000005", "Global cereal", countries=[UK])

        def provider(request):
            if request.url.params.get("countries_tags") == INDIA:
                return httpx.Response(503)
            return page([global_record])

        catalog = Catalog(None, live_enabled=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
            result = await catalog.search(client, "", "cereals", "", 1, 20)
        self.assertEqual(result.catalog_mode, "live")
        self.assertFalse(result.india_search_available)
        self.assertEqual([item.name for item in result.items], ["Global cereal"])

    async def test_saved_search_ranks_reported_india_above_alphabetical_global_and_unknown(self):
        india = normalize(record("1000000000006", "Z cereal", countries=[INDIA]), None)
        global_record = normalize(record("1000000000007", "A cereal", countries=[UK]), None)
        unknown = normalize(record("1000000000008", "B cereal"), None)
        catalog = Catalog(None, live_enabled=False)
        catalog._remember([global_record, unknown, india])
        async with httpx.AsyncClient() as client:
            results = await catalog.search(client, "cereal", None, "", 1, 3)
        self.assertEqual([item.id for item in results.items[:3]], [india.id, global_record.id, unknown.id])
        self.assertEqual(results.catalog_mode, "cached")

    async def test_duplicate_provider_records_keep_india_evidence(self):
        raw = record("1000000000009", "Cereal")
        reported = {**raw, "countries_tags": [INDIA]}
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: page([reported, raw]))) as client:
            results, _ = await search(client, "", "cereals", "", 1, 20, india_only=True)
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].in_india_market)

    async def test_barcode_returns_market_evidence_without_searching_by_country(self):
        raw = record("1000000000010", "Cereal", countries=[INDIA])

        def provider(request):
            self.assertEqual(request.url.path, "/api/v2/product/1000000000010.json")
            self.assertIsNone(request.url.params.get("countries_tags"))
            return httpx.Response(200, json={"product": raw})

        catalog = Catalog(None, live_enabled=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
            result = await catalog.search(client, raw["code"], None, "", 1, 20)
            empty = await catalog.search(client, raw["code"], None, "", 2, 20)
        self.assertTrue(result.items[0].in_india_market)
        self.assertFalse(result.has_more)
        self.assertEqual(empty.items, [])


class CountryEvidenceTests(unittest.TestCase):
    def test_missing_malformed_and_origin_fields_are_not_india_evidence(self):
        for countries in (None, [], "en:india", ["en:world", "en:unknown", 3]):
            with self.subTest(countries=countries):
                raw = record("8900000000001", "Cereal", brand="India Foods", countries=countries)
                raw.update(origins_tags=[INDIA], manufacturing_places="India")
                product = normalize(raw, None)
                self.assertFalse(product.in_india_market)
                self.assertIsNone(product.market)

    def test_old_snapshot_can_be_read_without_market(self):
        product = normalize(record("8900000000001", "Cereal"), None)
        older_row = product.model_dump(exclude={"market"})
        self.assertIsNone(type(product).model_validate(older_row).market)
