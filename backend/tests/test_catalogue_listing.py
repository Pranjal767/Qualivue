from datetime import datetime, timezone
from uuid import UUID
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.database import CatalogDatabase, DatabaseUnavailable
from app.main import app
from app.schemas import LabelInput, ProductSnapshot


def catalogue_products():
    return [
        ProductSnapshot(
            id=UUID(int=index),
            source="talk4food_research",
            source_key=f"TF-P{index:03}",
            product_code=f"TF-P{index:03}",
            name=f"Fixture food {index}",
            category="dairy",
            category_name="Dairy",
            label=LabelInput(name=f"Fixture food {index}"),
            fetched_at=datetime(2026, 12, 19, tzinfo=timezone.utc),
        )
        for index in range(1, 41)
    ]


class CatalogueTests(unittest.TestCase):
    def test_curated_listing_reads_past_server_page_cap(self):
        client = MagicMock()
        query = client.table.return_value.select.return_value.eq.return_value
        query.gt.return_value = query
        products = catalogue_products()
        rows = [CatalogDatabase._product_row(p) for p in products]
        query.order.return_value.limit.return_value.execute.side_effect = [
            MagicMock(data=rows[:3]), MagicMock(data=rows[3:]), MagicMock(data=[]),
        ]
        with patch("app.main.open_catalog_database", return_value=CatalogDatabase(client)), TestClient(app) as api:
            response = api.get("/api/v1/archive/catalogue")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()], [str(p.id) for p in products])
        self.assertEqual(response.json()[0]["evidence_count"], len(products[0].research_data.evidence))
        client.table.return_value.select.return_value.eq.assert_called_with("source", "talk4food_research")
        query.gt.assert_any_call("product_code", products[2].product_code)

    def test_empty_and_unavailable_are_distinct(self):
        db = MagicMock()
        db.curated_products.side_effect = [[], DatabaseUnavailable()]
        with patch("app.main.open_catalog_database", return_value=db), TestClient(app) as api:
            self.assertEqual(api.get("/api/v1/archive/catalogue").json(), [])
            self.assertEqual(api.get("/api/v1/archive/catalogue").status_code, 503)
