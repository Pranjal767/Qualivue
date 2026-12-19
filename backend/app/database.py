import base64
import json
import os
import ssl
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from postgrest import APIError
from pydantic import ValidationError
from supabase import Client, ClientOptions, SupabaseException, create_client

from .schemas import CatalogCategorySlug, CategorySlug, ProductSnapshot, Recipe

DATABASE_ERRORS = (APIError, httpx.HTTPError, ValidationError)
BATCH_SIZE = 250


class DatabaseConfigurationError(Exception):
    pass


class DatabaseUnavailable(Exception):
    pass


def _is_server_key(key: str) -> bool:
    if key.startswith("sb_secret_") and len(key) > len("sb_secret_"):
        return True
    try:
        _, payload, _ = key.split(".")
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        return False
    # This only detects a misconfigured key. Supabase verifies the JWT.
    return isinstance(claims, dict) and claims.get("role") == "service_role"


def open_catalog_database() -> "CatalogDatabase | None":
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SECRET_KEY", "").strip()
    if not url and not key:
        return None
    if not url or not key:
        raise DatabaseConfigurationError("Set both SUPABASE_URL and SUPABASE_SECRET_KEY.")
    if not _is_server_key(key):
        raise DatabaseConfigurationError("SUPABASE_SECRET_KEY must be a secret or legacy service_role key.")

    try:
        endpoint = urlsplit(url)
        host = endpoint.hostname
        endpoint.port
    except ValueError:
        raise DatabaseConfigurationError("SUPABASE_URL is not a valid project URL.") from None
    local_http = endpoint.scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}
    if (
        not host or endpoint.username is not None or endpoint.password is not None
        or endpoint.path not in ("", "/") or endpoint.query or endpoint.fragment
        or (endpoint.scheme != "https" and not local_http)
    ):
        raise DatabaseConfigurationError("SUPABASE_URL must be a project root URL using HTTPS or local HTTP.")

    http_client = None
    try:
        http_client = httpx.Client(verify=ssl.create_default_context(), timeout=15)
        client = create_client(url, key, options=ClientOptions(
            auto_refresh_token=False, persist_session=False, postgrest_client_timeout=3,
            storage_client_timeout=15,
            postgrest_client_retry=False, httpx_client=http_client,
        ))
    except (SupabaseException, ValueError):
        if http_client is not None:
            http_client.close()
        raise DatabaseConfigurationError("Could not initialize the Supabase client.") from None
    return CatalogDatabase(client)


class CatalogDatabase:
    def __init__(self, client: Client):
        self.client = client

    @staticmethod
    def _product_from_row(row: dict) -> ProductSnapshot:
        return ProductSnapshot.model_validate({**row, "category": row.get("category_slug")})

    @staticmethod
    def _product_row(product: ProductSnapshot) -> dict:
        row = product.model_dump(mode="json")
        row["category_slug"] = row.pop("category")
        return row

    def save_products(self, products: list[ProductSnapshot]) -> None:
        if not products:
            return
        try:
            self.client.table("products").upsert(
                [self._product_row(product) for product in products],
                on_conflict="source,source_key", returning="minimal",
            ).execute()
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not save catalog products.") from None

    def insert_products(self, products: list[ProductSnapshot]) -> None:
        if not products:
            return
        try:
            self.client.table("products").insert(
                [self._product_row(product) for product in products],
                returning="minimal",
            ).execute()
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not insert catalog products.") from None

    def curated_products(self) -> list[ProductSnapshot]:
        # Unique product codes give stable pagination even with a low PostgREST row cap.
        products = []
        try:
            while True:
                query = self.client.table("products").select("*").eq("source", "talk4food_research")
                if products:
                    query = query.gt("product_code", products[-1].product_code)
                rows = query.order("product_code").limit(BATCH_SIZE).execute().data
                if not rows:
                    return products
                products.extend(self._product_from_row(row) for row in rows)
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not read the curated catalogue.") from None

    def find_research_products(self, product_codes: list[str]) -> list[ProductSnapshot]:
        if not product_codes:
            return []
        try:
            response = (
                self.client.table("products").select("*")
                .eq("source", "talk4food_research")
                .in_("product_code", product_codes)
                .execute()
            )
            return [self._product_from_row(row) for row in response.data]
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not read curated research products.") from None

    def get_product(self, product_id: UUID) -> ProductSnapshot | None:
        try:
            response = self.client.table("products").select("*").eq("id", str(product_id)).limit(1).execute()
            return self._product_from_row(response.data[0]) if response.data else None
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not read a catalog product.") from None

    def get_product_by_code(self, product_code: str) -> ProductSnapshot | None:
        try:
            response = (
                self.client.table("products").select("*")
                .eq("source", "talk4food_research")
                .eq("product_code", product_code)
                .limit(1).execute()
            )
            return self._product_from_row(response.data[0]) if response.data else None
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not read a curated research product.") from None

    def find_products(
        self, *, category: CatalogCategorySlug | None = None, terms: tuple[str, ...] = (),
        brand: str = "", barcode: str | None = None, limit: int,
    ) -> list[ProductSnapshot]:
        rows = []
        try:
            while len(rows) < limit:
                size = min(BATCH_SIZE, limit - len(rows))
                response = self.client.rpc("find_catalog_products", {
                    "category_filter": category, "terms": list(terms),
                    "brand_filter": brand or None, "barcode_filter": barcode,
                }).range(len(rows), len(rows) + size - 1).execute()
                rows.extend(response.data)
                if len(response.data) < size:
                    break
            return [self._product_from_row(row) for row in rows]
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not search saved catalog products.") from None

    def find_recipes(self, category: CategorySlug) -> list[Recipe]:
        try:
            response = self.client.table("recipes").select("*").eq("category_slug", category).order("slug").limit(2).execute()
            return [Recipe.model_validate(row) for row in response.data]
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not read saved recipes.") from None

    def save_recipes(self, recipes: list[dict]) -> None:
        if not recipes:
            return
        rows = [
            {**Recipe.model_validate(recipe).model_dump(), "category_slug": recipe["category"]}
            for recipe in recipes
        ]
        try:
            self.client.table("recipes").upsert(rows, on_conflict="slug", returning="minimal").execute()
        except DATABASE_ERRORS:
            raise DatabaseUnavailable("Could not save recipes.") from None
