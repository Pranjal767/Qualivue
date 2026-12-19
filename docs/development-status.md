# Talk4Food development status

The homepage, search and scanner research links combine two independent reads. GET /api/v1/catalogue returns a list of CatalogItem summaries for all Supabase products with source talk4food_research. It returns an empty list for an empty table and HTTP 503 if the catalogue cannot be read. GET /api/v1/mvp/products supplies the existing research records and market forms. A hosted UUID and product code must both match the research alias to share a card. The two code namespaces differ, so never join by the research route code alone.

The current 40 hosted products and 10 enriched entries overlap on eight identities, yielding 42 distinct foods. Market forms and cited Q&A remain available for the enriched entries. Other cards open their existing hosted reports. See [focused-mvp.md](focused-mvp.md) for research coverage and configuration.


## Catalogue photographs and scanner verification, December 2026

All 40 curated catalogue codes resolve to distinct local WebP photographs through
frontend/src/lib/catalogue-images.json. The manifest preserves the original file,
source page, photographer, licence and conversion notes. The /photo-credits route
provides attribution. These are illustrative food photographs, including some real
packaging, and do not identify a tested brand or batch. The whole-black-gram and
jasmine-tea variants have explicit captions. Individual image licences continue
to apply to the local assets. The 40 assets total approximately 3.36 MB.

ProductImage still supports API image_url values and falls back to category icons
on load failure. Catalogue photographs do not require database changes or runtime
calls to Wikimedia. Discovery continues to use backend catalogue records.

Selecting a replacement label file clears the old extracted draft, confirmation
and analysis, including when the replacement fails file validation. The existing
review step still requires confirmation after edits.

Browser verification used the hosted Supabase catalogue through FastAPI. All 40
card photographs and all 40 detail photographs decoded successfully. Alternating
desktop and 375px mobile detail views had no horizontal overflow. Dairy filtering,
40 attribution entries, and a deliberately blocked image fallback passed without
page errors.

A real Coca-Cola Original Taste can photo from Open Food Facts product 5449000000996
was uploaded through the homepage scanner and live Gemini extraction. The photo
was inspected against extraction: 42 kcal and 10.6 g sugar per 100 mL, and 139 kcal
and 35 g sugar per 330 mL serving. Both bases survived confirmation and analysis.
Brand and pack information were editable. Missing allergen information remained
unknown. Ingredient review and a user-entered hypothetical Sugar-free query worked.
The query is a test input and does not represent a claim printed on this pack.
Correction invalidated confirmation, and selecting another file cleared the old
report. The test image and extraction output were kept outside the repository.
A second real product photo, the front of a Nutella jar from Open Food Facts
product 3017620422003, correctly produced no nutrition or ingredient data.
Confirmation led to an insufficient-data assessment. No product or laboratory
data was seeded for these tests. Backend regression suite passed all 88 tests,
the frontend production build passed, and git diff --check passed.

## Talk4Food frontend

The public interface uses Talk4Food branding. The earlier implementation notes below describe the former QualiVue baseline. The home page and reports replace star displays with individual evidence segments because a nutrition grade cannot establish product safety. The API still supplies its original nutrition assessment and alternatives. A favourable segment applies only to the stated comparison. Missing evidence remains grey. The curated guides are illustrative category templates with generated food imagery. They contain no product-specific lab results. Existing label review, manual laboratory comparison, claims, official sources and product deep links remain available.

## Persistent Food Watch

Community submission, the public explorer, My Grievances, and reviewer and administrator operations use the versioned `/api/v1/watch` API. Supabase Auth owns password hashing, email confirmation and access-token issuance. FastAPI verifies the bearer with Supabase and reads the application role from PostgreSQL on protected requests. An account initially has the public role. Administrators can grant or revoke reviewer access by account ID. Reviewer role changes take effect on the next API request. The browser holds the access token in memory without a refresh token. Reloading or closing the tab requires sign-in again. Sign-out clears the browser token and cached private queries. A copied token can remain valid until provider expiry.

Migration `004_grievances.sql` adds a private schema, server-only functions, and tables for ownership, product/vendor/batch and purchase locality, decisions, notifications, responses, evidence and audits. A decision uses the grievance version and a row lock. Failed or stale decisions leave history and status intact. Response deadlines use calendar dates in India time. The reviewer records a notice after sending it through an approved channel. The app does not send notices or mark non-response automatically. A late response can be recorded before publication.

The public explorer exposes only published structured allegation summaries. Exact product names, vendor names and batch codes stay private. Filters apply to the public food category and other published fields before pagination. Contributors can see their own reports and submitted images. Reviewers can access private evidence and right-of-reply records. Verified Evidence is a workflow decision about supplied evidence. Laboratory comparisons and official enforcement records stay in their existing, separate workflows. No copied lab findings or enforcement claims enter the community feed.

JPEG and PNG attachments are decoded with byte and pixel limits, re-encoded as metadata-free JPEG and stored in PostgreSQL alongside the submitting actor, date, purpose, name and original/sanitized SHA-256 digests. The original bytes are discarded. Actor and object authorization precede downloads, which are audited. This path accepts one image on initial submission and one on a recorded response. PDF intake and follow-up evidence uploads are outside this release. Reports and evidence are never loaded from fictional browser fixtures.

### Deployment requirements

1. Use the existing Supabase project. Apply migrations 001 through 004 in order on a fresh database, or 004 after the existing catalog migrations. Keep the private `food_watch` schema outside the Data API exposed schemas. Apply 004 as the project database owner.
2. Enable Supabase email/password authentication and email confirmation. Configure a production SMTP sender, the approved confirmation site/redirect URLs, password policy, and Auth rate limits. Configure short access-token lifetimes appropriate for staff. Confirm these settings in staging before enabling public signup. Use TLS and rate-limit auth and multipart endpoints at the ingress. See [Supabase email configuration](https://supabase.com/docs/guides/auth/auth-email-templates) and [Data API permissions](https://supabase.com/docs/guides/api/securing-your-api).
3. Set backend `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `SUPABASE_AUTH_KEY` (publishable or legacy anon key for Auth requests). Configure `CORS_ORIGINS` for the actual frontend origins and point `VITE_API_BASE_URL` at the FastAPI deployment. Keep service credentials server-side. Preserve audit records and restrict database backups as private evidence.
4. Bootstrap the first administrator in the Supabase SQL editor. Have the confirmed account sign in to Talk4Food once so its profile exists. Verify its exact UUID against the intended account in Supabase Auth and run `update food_watch.users set role = 'administrator' where id = '<verified-account-uuid>';`. Subsequent reviewer permissions use the reviewer dashboard. A candidate reviewer signs in once and can find the account ID on the reviewer access page.
5. Verify confirmation email, sign-in, the role boundary, submission, attachment download, deadline rejection and publication against a staging project before deployment. The local regression suite uses synthetic input and no external credentials.

New routes use the existing API prefix. Endpoints include `/watch/auth/{signup,login,me}`, `/watch/grievances`, `/watch/grievances/mine`, `/watch/grievances/{id}/attachments/{file_id}`, `/watch/review`, `/watch/review/{id}/decision` and `/watch/admin/users/{id}/role`. Multipart writes take a JSON string in `record` and optional JPEG or PNG in `file`. Existing product, analysis, laboratory and food-safety API contracts are preserved.

## Implemented

- India-first Open Food Facts discovery with country-of-sale provenance, barcode lookup, brand filtering, pagination, global fallback and a bundled demo catalog.
- Optional Supabase persistence for product snapshots and recipes. Migrations 001–003 have been applied and read checks passed on the configured project.
- Optional Gemini photo extraction with server-side upload validation and editable review. The real provider was exercised using a synthetic label. Manual entry works without credentials.
- Shared product and reviewed-label reports with nutrition, ingredients, allergens, deterministic whole-star ratings, child guidance, alternatives and recipes.
- Claim Checker for no added sugar, no preservatives, no artificial colours and high protein. Evidence & Standards compares declared sugars and sodium with applicable FSSAI low-content claim thresholds.
- Local integration for the 40-product research catalogue, including stable TF-P001–TF-P040 codes, category filtering, source-linked research records and explicit unavailable states for missing label data. Research source, evidence and publication statuses remain separate.

## Architecture and startup

frontend/ contains the React, TypeScript, Vite UI. backend/ contains FastAPI routes and Pydantic schemas, source adapters, deterministic assessment modules, migrations and tests. OCR produces a draft for review. Ratings, claim checks and standards comparisons run independently of the model. Reviewed uploads are ephemeral.

Windows setup and exact commands are in the [README](../README.md#local-setup-in-vs-code). Start Uvicorn from backend/ and npm run dev from frontend/. For the offline walkthrough, leave the Supabase and Gemini settings blank and set OFF_ENABLED=false.

Backend settings are CORS_ORIGINS, OFF_ENABLED, SUPABASE_URL, SUPABASE_SECRET_KEY, GEMINI_API_KEY and GEMINI_MODEL. The frontend uses the public VITE_API_BASE_URL. See the [environment table](../README.md#environment-variables) for defaults and requirements.

## Pending and limitations

- Laboratory Evidence accepts one manually transcribed result and an optional report attachment. Its initial verified benchmark is moisture in rolled or flaked oats under FSSAI 2.4.12(2). Submissions are unverified and ephemeral. Report extraction and trusted lab verification are pending. The Food-safety records view searches a reviewed FIRA snapshot and links to official sources. Live recall and enforcement feeds remain pending. See [source coverage and adapter details](food-safety-sources.md).
- Current standards cover low sugars and low sodium claims only. Claim rules cover the four listed claims and keep missing evidence inconclusive.
- The hosted research-catalogue migration and seed remain pending: apply `backend/migrations/006_curated_catalog.sql`, then run `python -m seeds.load --research-catalog` from `backend/`. The configured Supabase project currently reports that `products.product_code` does not exist. Brand/packaging-specific catalogue entries and independently reviewed packet evidence remain future work.
- Browser smoke tests have covered discovery and label review, but the latest standards UI has build and API coverage only. A combined production Vercel–Render smoke test remains unverified.
- Deployment scaffold uses Vercel with frontend/ as its root and Render with backend/ as its root. Configure VITE_API_BASE_URL on Vercel and CORS_ORIGINS plus optional service credentials on Render.

## Handoff verification

84 backend tests passed and the frontend production build passed. The PostgreSQL regression ran against a disposable PGlite instance with Supabase roles and an Auth user table stub. It covers permissions, owner and attachment isolation, filtering, stale and invalid decisions, deadline enforcement and audit history. Chrome exercised sign-in, submission, the contributor view and a reviewer decision using synthetic API fixtures, plus a seeded product deep link through the real catalog API. Hosted Supabase Auth, SMTP delivery and the hosted catalogue migration remain unverified.
