import base64
import json
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from supabase import ClientOptions, create_client

from app.database import CatalogDatabase, DatabaseConfigurationError, DatabaseUnavailable, open_catalog_database
from app.main import app
from app.schemas import ProductSnapshot

URL = "https://catalog-test.supabase.co"
KEY = "sb_secret_fixture"
BARCODE = "0123456789012"


def sample_product(**overrides):
    fields = {
        "id": uuid4(), "source": "open_food_facts", "source_key": BARCODE, "barcode": BARCODE,
        "name": "Honey oat cereal", "brand": "Acme & Sons", "variant": "350 g",
        "category": "cereals", "fetched_at": datetime(2026, 12, 18, tzinfo=timezone.utc),
        "label": {
            "category": "cereals", "ingredients_text": "Oats, honey", "allergens_text": None,
            "nutrition": [
                {"basis": "per_100_g", "values": {"total_sugars": 4, "saturated_fat": 1, "sodium": 80}},
                {
                    "basis": "per_serving", "serving_size": {"value": 30, "unit": "g"},
                    "values": {"total_sugars": 1.2, "added_sugars": None, "trans_fat": 0},
                },
            ],
        },
    }
    return ProductSnapshot.model_validate(fields | overrides)


def product_row(product):
    row = product.model_dump(mode="json")
    row["category_slug"] = row.pop("category")
    return row


def mock_database(handler):
    # Exercise the actual Supabase SDK with a transport that cannot reach a network.
    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = create_client(URL, KEY, options=ClientOptions(
        httpx_client=http, auto_refresh_token=False, persist_session=False, postgrest_client_retry=False,
    ))
    return CatalogDatabase(client), http


def fake_jwt(role):
    payload = base64.urlsafe_b64encode(json.dumps({"role": role}).encode()).decode().rstrip("=")
    return f"fixture.{payload}.signature"


class DatabaseConfigurationTests(unittest.TestCase):
    def test_missing_credentials_do_not_construct_a_client(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "", "SUPABASE_SECRET_KEY": ""}):
            with patch("app.database.create_client") as create:
                self.assertIsNone(open_catalog_database())
                create.assert_not_called()

    def test_partial_and_public_credentials_are_rejected(self):
        for url, key in [(URL, ""), ("", KEY), (URL, "sb_publishable_fixture"), (URL, fake_jwt("anon"))]:
            with self.subTest(url=url, key_type=key[:10]):
                with patch.dict(os.environ, {"SUPABASE_URL": url, "SUPABASE_SECRET_KEY": key}):
                    with self.assertRaises(DatabaseConfigurationError):
                        open_catalog_database()

    def test_server_keys_use_the_backend_client_with_bounded_requests(self):
        for key in [KEY, fake_jwt("service_role")]:
            with patch.dict(os.environ, {"SUPABASE_URL": URL, "SUPABASE_SECRET_KEY": key}):
                with patch("app.database.create_client") as create:
                    self.assertIsInstance(open_catalog_database(), CatalogDatabase)
                    self.assertEqual(create.call_args.args, (URL, key))
                    options = create.call_args.kwargs["options"]
                    self.assertEqual(options.postgrest_client_timeout, 3)
                    self.assertFalse(options.persist_session)
                    self.assertFalse(options.postgrest_client_retry)


class CatalogDatabaseTests(unittest.TestCase):
    def test_upsert_and_read_preserve_id_label_units_and_provenance(self):
        product = sample_product(market={
            "country_tags": ["en:india", "en:united-kingdom"], "source": "open_food_facts",
            "verification_status": "source_reported",
            "source_url": "https://world.openfoodfacts.org/product/" + BARCODE,
            "observed_at": datetime(2026, 12, 18, tzinfo=timezone.utc),
        })
        observed = []

        def provider(request):
            observed.append(request)
            self.assertEqual(request.headers["apikey"], KEY)
            self.assertEqual(request.url.path, "/rest/v1/products")
            if request.method == "POST":
                self.assertEqual(request.url.params["on_conflict"], "source,source_key")
                self.assertIn("resolution=merge-duplicates", request.headers["prefer"])
                self.assertEqual(json.loads(request.content), [product_row(product)])
                return httpx.Response(201)
            self.assertEqual(request.url.params["id"], f"eq.{product.id}")
            return httpx.Response(200, json=[product_row(product)])

        database, http = mock_database(provider)
        with http:
            database.save_products([product])
            self.assertEqual(database.get_product(product.id), product)
        self.assertEqual([request.method for request in observed], ["POST", "GET"])

    def test_curated_product_upsert_and_lookup_preserve_code_and_research_records(self):
        product = sample_product(
            source="talk4food_research", source_key="TF-P001", product_code="TF-P001",
            category="dairy", category_name="Dairy", label={"name": "Paneer"},
            research_data={
                "standards": [], "evidence": [], "sources": [{
                    "id": "S001", "title": "Official record", "url": "https://example.test/source",
                    "source_verification_status": "VERIFIED_PRIMARY_SOURCE", "raw": {"id": "S001"},
                }],
            },
        )

        def provider(request):
            if request.method == "POST":
                self.assertEqual(request.url.params["on_conflict"], "source,source_key")
                self.assertEqual(json.loads(request.content), [product_row(product)])
                return httpx.Response(201)
            self.assertEqual(request.url.params["source"], "eq.talk4food_research")
            self.assertEqual(request.url.params["product_code"], "eq.TF-P001")
            return httpx.Response(200, json=[product_row(product)])

        database, http = mock_database(provider)
        with http:
            database.save_products([product])
            self.assertEqual(database.get_product_by_code("TF-P001"), product)

    def test_curated_seed_reads_existing_rows_and_inserts_without_upsert(self):
        product = sample_product(
            source="talk4food_research", source_key="TF-P001", product_code="TF-P001",
            category="dairy", category_name="Dairy", label={"name": "Paneer"},
        )

        def provider(request):
            if request.method == "GET":
                self.assertEqual(request.url.params["source"], "eq.talk4food_research")
                self.assertEqual(request.url.params["product_code"], "in.(TF-P001)")
                return httpx.Response(200, json=[product_row(product)])
            self.assertEqual(request.method, "POST")
            self.assertNotIn("on_conflict", request.url.params)
            self.assertEqual(json.loads(request.content), [product_row(product)])
            return httpx.Response(201)

        database, http = mock_database(provider)
        with http:
            self.assertEqual(database.find_research_products(["TF-P001"]), [product])
            database.insert_products([product])

    def test_find_products_sends_literal_filters_and_paginates(self):
        products = [sample_product() for _ in range(251)]
        batches = [[product_row(product) for product in products[:250]], [product_row(products[-1])]]
        search = {"category_filter": "cereals", "terms": ["acme", "&"], "brand_filter": "Acme & Sons", "barcode_filter": BARCODE}

        def provider(request):
            self.assertEqual(request.url.path, "/rest/v1/rpc/find_catalog_products")
            self.assertEqual(json.loads(request.content), search)
            offset = request.url.params.get("offset", "0")
            self.assertEqual(request.url.params["limit"], "250" if offset == "0" else "1")
            return httpx.Response(200, json=batches.pop(0))

        database, http = mock_database(provider)
        with http:
            self.assertEqual(database.find_products(
                category="cereals", terms=("acme", "&"), brand="Acme & Sons", barcode=BARCODE, limit=251,
            ), products)
        self.assertFalse(batches)

    def test_recipe_upsert_and_lookup(self):
        recipe = {
            "slug": "test-oats", "category": "cereals", "title": "Test oats", "minutes": 10,
            "ingredients": ["Oats"], "steps": ["Cook oats."], "allergens": ["Oats"],
        }

        def provider(request):
            self.assertEqual(request.url.path, "/rest/v1/recipes")
            row = {key: value for key, value in recipe.items() if key != "category"} | {"category_slug": "cereals"}
            if request.method == "POST":
                self.assertEqual(request.url.params["on_conflict"], "slug")
                self.assertEqual(json.loads(request.content), [row])
                return httpx.Response(201)
            self.assertEqual(request.url.params["category_slug"], "eq.cereals")
            self.assertEqual(request.url.params["limit"], "2")
            return httpx.Response(200, json=[row])

        database, http = mock_database(provider)
        with http:
            database.save_recipes([recipe])
            self.assertEqual(database.find_recipes("cereals")[0].slug, "test-oats")

    def test_provider_error_becomes_safe_database_error(self):
        def provider(request):
            return httpx.Response(403, json={"code": "42501", "message": KEY, "details": None, "hint": None})

        database, http = mock_database(provider)
        with http, self.assertRaises(DatabaseUnavailable) as result:
            database.get_product(uuid4())
        self.assertNotIn(KEY, str(result.exception))


class DatabaseApiTests(unittest.TestCase):
    def start_app(self, database, *, live=False):
        self.enterContext(patch.dict(os.environ, {"OFF_ENABLED": "true" if live else "false"}))
        self.enterContext(patch("app.main.open_catalog_database", return_value=database))
        return self.enterContext(TestClient(app))

    def test_database_product_and_recommendations_work_after_restart(self):
        product = sample_product(
            name="Sweet cereal", label={"category": "cereals", "nutrition": [{
                "basis": "per_100_g", "values": {"total_sugars": 25, "saturated_fat": 3, "sodium": 450},
            }]},
        )
        alternative = sample_product(source_key="neighbor")

        def provider(request):
            path = request.url.path
            if path.endswith("/products"):
                return httpx.Response(200, json=[product_row(product)])
            if path.endswith("/find_catalog_products"):
                return httpx.Response(200, json=[product_row(alternative)])
            if path.endswith("/recipes"):
                return httpx.Response(200, json=[])
            self.fail(f"Unexpected request {path}")

        database, http = mock_database(provider)
        self.enterContext(http)
        client = self.start_app(database)
        self.assertFalse(app.state.catalog.recent)
        response = client.get(f"/api/v1/archive/products/{product.id}")
        self.assertEqual(response.status_code, 200)
        result = response.json()["assessment"]
        self.assertEqual(result["rating"]["stars"], 2)
        self.assertEqual(result["alternatives"][0]["product"]["id"], str(alternative.id))
        self.assertEqual(result["recipes"][0]["slug"], "apple-cinnamon-oats")

    def test_healthy_empty_database_returns_real_empty_results_and_not_found(self):
        database, http = mock_database(lambda request: httpx.Response(200, json=[]))
        self.enterContext(http)
        client = self.start_app(database)
        search = client.get("/api/v1/archive/products", params={"q": "no matching catalog item"})
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.json()["items"], [])
        self.assertEqual(client.get(f"/api/v1/archive/products/{uuid4()}").status_code, 404)

    def test_database_read_failure_preserves_demo_and_reports_unknown_catalog_state(self):
        def provider(request):
            raise httpx.ConnectError("offline", request=request)

        database, http = mock_database(provider)
        self.enterContext(http)
        client = self.start_app(database)
        self.assertEqual(client.get("/health").json(), {"status": "ok"})
        page = client.get("/api/v1/archive/products", params={"category": "cereals"}).json()
        self.assertEqual(page["catalog_mode"], "cached")
        self.assertTrue(page["items"])
        demo_id = page["items"][0]["id"]
        self.assertEqual(client.get(f"/api/v1/archive/products/{demo_id}").status_code, 200)
        self.assertEqual(client.get("/api/v1/archive/products", params={"q": "no match"}).status_code, 503)
        self.assertEqual(client.get(f"/api/v1/archive/products/{uuid4()}").status_code, 503)

    def test_failed_upsert_retries_on_next_live_attempt_and_keeps_demo(self):
        product = sample_product()
        attempts = []

        def provider(request):
            if request.method == "POST" and request.url.path.endswith("/products"):
                attempts.append(request.method)
                if len(attempts) == 1:
                    raise httpx.ConnectError("write failed", request=request)
                return httpx.Response(201)
            return httpx.Response(200, json=[])

        database, http = mock_database(provider)
        self.enterContext(http)
        client = self.start_app(database, live=True)
        with patch("app.open_food_facts.search", return_value=([product], False)):
            first = client.get("/api/v1/archive/products", params={"category": "cereals"})
            self.assertEqual(first.json()["catalog_mode"], "cached")
            self.assertNotIn(product.id, app.state.catalog.recent)
            second = client.get("/api/v1/archive/products", params={"category": "cereals"})
            self.assertEqual(second.json()["catalog_mode"], "live")
            self.assertIn(product.id, app.state.catalog.recent)
        self.assertEqual(attempts, ["POST", "POST"])

    def test_partial_config_starts_service_in_demo_mode_without_a_client(self):
        self.enterContext(patch.dict(os.environ, {"SUPABASE_URL": URL, "SUPABASE_SECRET_KEY": "", "OFF_ENABLED": "false"}))
        client = self.enterContext(TestClient(app))
        self.assertTrue(app.state.catalog.database_misconfigured)
        self.assertEqual(client.get("/health").status_code, 200)
        demo = client.get("/api/v1/archive/products", params={"category": "cereals", "catalog": "demo"})
        self.assertEqual(demo.status_code, 200)
        self.assertTrue(demo.json()["items"])
        self.assertEqual(client.get("/api/v1/archive/products", params={"q": "no match"}).status_code, 503)
