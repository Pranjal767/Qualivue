import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.mvp import seed_records, chunks, retrieve, fingerprint, CoreProduct

PRODUCTS = seed_records()

@patch("app.mvp.release", return_value={"products":PRODUCTS})
class FocusedResearchTests(unittest.TestCase):
    def test_catalogue_mapping_keeps_legacy_identity(self, _release):
        self.assertEqual(len(PRODUCTS),10)
        for p in PRODUCTS: CoreProduct.model_validate(p)
        self.assertEqual(PRODUCTS[2]["name"],"Honey")
        self.assertEqual(PRODUCTS[2]["legacy_code"],"TF-P004")
        self.assertEqual(PRODUCTS[6]["legacy_code"],"TF-P003")

    @patch("app.main.catalogue", return_value=PRODUCTS)
    def test_curated_product_deep_link_returns_unscored_assessment(self, _catalogue, _release):
        with TestClient(app) as client:
            response = client.get("/api/v1/products/TF-P001")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["assessment"]["rating"]["status"], "insufficient_data")
        self.assertEqual(payload["assessment"]["provenance"][0]["source"], "talk4food_research")

    def test_retrieval_excludes_other_food_and_variant(self, _release):
        data=[dict(product="TF-P001",variant=v,vector=[1.,0.],text=v) for v in ["packaged","loose","category"]]
        data.append(dict(product="TF-P002",variant="packaged",vector=[1.,0.],text="milk"))
        found=retrieve(data,"TF-P001","packaged",[1.,0.])
        self.assertEqual({r["text"] for r in found},{"packaged","category"})
        self.assertEqual(retrieve(data,"TF-P010","whole",[1.,0.]),[])

    def test_chunks_have_traceable_sources_and_no_absent_findings(self, _release):
        records=chunks()
        self.assertTrue(records)
        self.assertTrue(all(r["url"].startswith("https://") for r in records))
        self.assertFalse(any(r["verification"]=="NOT_FOUND" for r in records))
        self.assertNotEqual(fingerprint(records),fingerprint(records[:-1]))

    def test_unknown_product_and_wrong_variant_rejected(self, _release):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/v1/mvp/products/TF-P040").status_code,404)
            self.assertEqual(client.post("/api/v1/mvp/products/TF-P001/ask",json={"variant":"cut","question":"What evidence exists?"}).status_code,422)
            self.assertEqual(client.post("/api/v1/mvp/products/TF-P001/ask",json={"variant":"packaged","question":"abc","role":"admin"}).status_code,422)

    def test_no_credentials_returns_explicit_unavailable(self, _release):
        with TestClient(app) as client, patch.dict("os.environ",{"GEMINI_API_KEY":""}):
            r=client.post("/api/v1/mvp/products/TF-P001/ask",json={"variant":"packaged","question":"What evidence exists?"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["status"],"unavailable")

if __name__=="__main__":unittest.main()
