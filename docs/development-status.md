# Talk4Food development status

## Implemented

- India-first Open Food Facts discovery with country-of-sale provenance, barcode lookup, brand filtering, pagination, global fallback and a bundled demo catalog.
- Supabase persistence for product snapshots and recipes. Migrations 001–003 are applied; the bundled demo seed contains 9 product variants and 4 recipes. The 10-product research release is verified in private Supabase Storage and served through the Storage fallback. Migration 007's `food_releases` table is not present, but the active research route works without it.
- Optional Gemini photo extraction with server-side upload validation and editable review. The real provider was exercised using a synthetic label. Manual entry works without credentials.
- Shared product and reviewed-label reports with nutrition, ingredients, allergens, deterministic whole-star ratings, child guidance, alternatives and recipes.
- Claim Checker for no added sugar, no preservatives, no artificial colours and high protein. Evidence & Standards compares declared sugars and sodium with applicable FSSAI low-content claim thresholds.

## Architecture and startup

frontend/ contains the React, TypeScript, Vite UI. backend/ contains FastAPI routes and Pydantic schemas, source adapters, deterministic assessment modules, migrations and tests. OCR produces a draft for review. Ratings, claim checks and standards comparisons run independently of the model. Reviewed uploads are ephemeral.

Windows setup and exact commands are in the [README](../README.md#run-locally). Start Uvicorn from backend/ and npm run dev from frontend/. For the offline walkthrough, leave the Supabase and Gemini settings blank and set OFF_ENABLED=false.

Backend settings are CORS_ORIGINS, OFF_ENABLED, SUPABASE_URL, SUPABASE_SECRET_KEY, GEMINI_API_KEY and GEMINI_MODEL. The frontend uses the public VITE_API_BASE_URL. See the [configuration table](../README.md#configuration) for defaults and requirements.

## Pending and limitations

- Lab measurement and batch-level safety record integrations are pending. Label reports cannot establish adulteration, fraud or overall regulatory compliance.
- Current standards cover low sugars and low sodium claims only. Claim rules cover the four listed claims and keep missing evidence inconclusive.
- Open Food Facts coverage and country tags are contributor-reported. The research catalogue covers 10 foods; broader brand- and packet-level evidence and independently reviewed sample records remain future work.
- Browser smoke tests have covered discovery and label review, but the latest standards UI has build and API coverage only. A combined production Vercel–Render smoke test remains unverified.
- Deployment scaffold uses Vercel with frontend/ as its root and Render with backend/ as its root. Configure VITE_API_BASE_URL on Vercel and CORS_ORIGINS plus optional service credentials on Render.

## Handoff verification

The backend suite and frontend production build are verified during development. Tests cover demo behavior, mocked providers, claim outcomes and standards comparisons. Live provider checks are separate from automated tests.
