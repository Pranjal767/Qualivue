"""Publish an immutable Supabase catalogue and retrieval index."""
import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from app.database import open_catalog_database
from app.mvp import DATA, BUCKET, chunks, fingerprint, seed_records, CoreProduct
from postgrest import APIError

def main():
    load_dotenv()
    db = open_catalog_database()
    if db is None:
        raise RuntimeError("Supabase is required")
    products = seed_records()
    for product in products:
        CoreProduct.model_validate(product)
    assert [p["code"] for p in products] == [f"TF-P{i:03}" for i in range(1,11)]
    records = chunks(products)
    existing = DATA / "active-release.txt"
    if existing.exists():
        revision = existing.read_text().strip()
        blob = db.client.storage.from_(BUCKET).download(revision+".json")
        current = json.loads(blob)
        if fingerprint(current) != revision:
            raise RuntimeError("Release integrity failure")
        if current["products"] == products and current["retrieval"]["fingerprint"] == fingerprint(records):
            publish(db,current)
            return
    with genai.Client(api_key=os.environ["GEMINI_API_KEY"], enterprise=False) as client:
        result = []
        for start in range(0, len(records), 32):
            if start and start % 96 == 0:
                time.sleep(62)
            batch = records[start:start+32]
            vectors = client.models.embed_content(model="gemini-embedding-001",
                contents=[r["text"] for r in batch], config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT", output_dimensionality=768))
            for row, vector in zip(batch, vectors.embeddings):
                result.append({**row, "vector": vector.values})
    if len(result) != len(records) or any(len(r["vector"]) != 768 for r in result):
        raise RuntimeError("Incomplete embeddings")
    publish(db, dict(products=products, retrieval=dict(model="gemini-embedding-001", fingerprint=fingerprint(records), chunks=result)))


def publish(db, payload):
    revision = fingerprint(payload)
    name = revision + ".json"
    storage = db.client.storage
    if not any(b.name == BUCKET for b in storage.list_buckets()):
        storage.create_bucket(BUCKET, options={"public":False})
    if storage.get_bucket(BUCKET).public:
        raise RuntimeError("Research bucket must be private")
    bucket = storage.from_(BUCKET)
    if not any(f["name"] == name for f in bucket.list(options={"search":revision})):
        bucket.upload(name, json.dumps(payload).encode(), {"content-type":"application/json"})
    if fingerprint(json.loads(bucket.download(name))) != revision:
        raise RuntimeError("Hosted research did not match")
    print("Private Storage verified",len(payload["products"]), "foods",len(payload["retrieval"]["chunks"]), "passages")
    table = db.client.table("food_releases")
    try:
        if not table.select("revision").eq("revision",revision).execute().data:
            table.insert({"revision":revision, **payload}, returning="minimal").execute()
        row = table.select("products,retrieval").eq("revision",revision).execute().data[0]
        if fingerprint(row) != revision:
            raise RuntimeError("Database readback mismatch")
        print("PostgreSQL revision verified")
    except APIError as error:
        if error.code not in ("PGRST205","42P01"):
            raise
        print("PostgreSQL migration 007 pending. Serving verified Supabase Storage revision.")
    (DATA/"active-release.txt").write_text(revision+"\n")


if __name__ == "__main__":
    main()

