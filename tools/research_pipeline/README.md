# Talk4Food research pipeline

This standalone Python CLI discovers public sources for the 40-product research
catalogue. It does not run inside FastAPI and does not rewrite existing product
dossiers.

## Setup

From the repository root, install the isolated tool requirements:

```powershell
python -m pip install -r tools/research_pipeline/requirements.txt
```

The CLI uses the curated `docs/research/PRODUCT-CATALOGUE.md`; it does not read
the fictional demo catalogue under `backend/seeds/`.

## Run and resume

```powershell
python -m tools.research_pipeline --product TF-P001
python -m tools.research_pipeline --batch 3
python -m tools.research_pipeline --all
python -m tools.research_pipeline --resume run-20261219T000000Z --all
```

Runs are written under `docs/research/.pipeline/runs/<run-id>/`. Each completed
product is checkpointed to an isolated review package. The package mirrors the
product dossier structure but keeps machine-discovered sources in `sources.json`;
`standards.json` and `evidence.json` remain empty unless a future reviewed
workflow supplies verified records. Per-batch discovery summaries, a quality
audit and a final run summary are generated alongside the machine-readable
`execution-report.json`. The canonical research dossiers, summaries and audit
are never overwritten.

## Source providers

- Europe PMC REST search is available without an API key for scientific
  literature and supplies bibliographic metadata and abstracts. Open full text
  is retrieved only when the index identifies a full-text XML endpoint.
- Optional Bing Web Search supports FSSAI, Gazette, government testing and
  enforcement portals, NABL, independent testing organisations, manufacturer
  declarations and news sources. Set `TALK4FOOD_BING_SEARCH_KEY`; optionally
  set `TALK4FOOD_BING_SEARCH_ENDPOINT` for an approved compatible endpoint.
- Optional one-hop crawling accepts comma-separated, publicly accessible seed
  page URLs through `TALK4FOOD_CRAWL_SEEDS`. Configure only pages whose terms
  permit respectful crawling.

The pipeline does not bypass login, CAPTCHAs, robots restrictions, paywalls or
other access controls. Missing provider credentials are recorded as skipped
coverage, not a successful search. HTTP requests use timeouts, retries,
per-domain delays, a size limit and a local SQLite cache. `--refresh` bypasses
the cache.

## Review and evidence safeguards

Search results are candidate sources with `SOURCE_FOUND_NOT_FULLY_VERIFIED`
source/evidence statuses and `not_published` publication status. Search snippets,
abstracts, PDF text and extracted tables are discovery aids only. The tool does
not promote records to `VERIFIED_PRIMARY_SOURCE`, certify a lab report, infer
missing sample or batch fields, calculate a food-safety score, or make a
brand-wide verdict. Human review must inspect the original source and verify
legal applicability, provenance, method, units and measurement basis before
records are added to the canonical dossiers.
