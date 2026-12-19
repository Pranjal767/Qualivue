# Talk4Food MVP architecture

## Repository inspection

This document began as a plan for the README-only baseline at commit `578b93b`. The implementation has since grown into the Talk4Food application described below; use the repository status and current code as the source of truth for implemented behavior.

The project owner confirmed that the Streamlit app was never implemented. This document records the plan that established the first application baseline from that README-only checkout.

## Monorepo

~~~
AGENTS.md
frontend/
  src/
    routes/           Home, results, product detail, label review
    components/ui/   shadcn/ui primitives
    components/      Product cards, stars, nutrition table and chart
    lib/             API client, query keys and label schemas
    index.css        Tailwind theme and global styles
  package.json
  package-lock.json
  vercel.json
backend/
  app/
    main.py           FastAPI app, configuration, CORS and health
    api.py            v1 routes
    schemas.py        Pydantic models
    scoring.py        Normalization and versioned assessment rules
    catalog.py        Catalog search, persistence and alternatives
    open_food_facts.py
    ocr.py
  migrations/
  seeds/
  tests/
  requirements.txt
docs/
  mvp-architecture.md
~~~

Start with these modules and split only when necessary. Use React Router routes /, /search, /products/:id and /label. Store search filters in the URL. Use TanStack Query for searches, product reads and form mutations. Use React Hook Form and Zod for label editing. Use FastAPI and Pydantic for validation, HTTPX for bounded upstream calls, and the Supabase Python SDK for catalog access. Vercel builds from frontend/ with a SPA rewrite. Render builds from backend/ and starts uvicorn app.main:app --host 0.0.0.0 --port $PORT. The browser receives VITE_API_BASE_URL. Render holds the database and optional Gemini credentials. [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite) · [FastAPI on Render](https://render.com/docs/deploy-fastapi)

## Frontend and backend contract

FastAPI owns the OpenAPI contract. Use JSON with snake_case keys except the multipart upload. UUIDs and barcodes are strings. Timestamps are ISO 8601 UTC. Nullable fields distinguish missing input from zero. Arrays return empty arrays when there are no entries. Use no-store for label responses.

| Request | Successful response | Semantics |
| --- | --- | --- |
| GET /health | 200 Health | Returns {"status":"ok"} for service liveness. |
| GET /api/v1/categories | 200 Category[] | MVP category list, sorted by name, backed by curated slugs. |
| GET /api/v1/products?q=&category=&brand=&page=1&page_size=20 | 200 ProductPage | Require q or category. Trim q and accept 2–80 characters, with exact barcode lookup where applicable. Validate category against the MVP list. Brand is a case-insensitive exact filter. Cap page size at 30. Use catalog=demo to restrict a lookup to fictional variants. |
| GET /api/v1/products/{id} | 200 ProductDetail | Report for a single catalog variant with alternatives and recipes for its category. |
| POST /api/v1/labels/extract | 200 LabelDraft | Multipart field image. Accept JPEG, PNG or WebP up to 5 MiB with a decoded size cap of 16 megapixels. Validate image contents before forwarding. Exceeding either size cap returns 413. |
| POST /api/v1/labels/analyze | 200 Assessment | JSON body with label of type LabelInput and source of manual_label or confirmed_ocr. Return an ephemeral assessment, including category suggestions when a known category is supplied. |

**Claim check.** `POST /api/v1/labels/check-claim` accepts a claim and either a catalog product ID or a reviewed label with its source. It returns the claim, outcome, relevant declarations, explanation and applicable reference. Rules cover no added sugar, no preservatives, no artificial colours, and high protein. The high-protein screen uses FSSAI Schedule I and the ICMR–NIN adult reference values. Unresolved additive identities or insufficient protein data leave the result inconclusive. A supported outcome describes the consistency of the available declarations.

### Shared payloads

- Category has slug and name.
- ProductSummary has id, name, brand, variant, barcode, category, image_url, source and source_url. Require id, name and source. Brand, variant, barcode, category and URLs may be null. Product rows represent individual variants, including different pack sizes where indexed separately. ProductSummary also carries nullable market evidence with country tags, the evidence source and URL, observation time, and source-reported verification status. ProductPage has items, page, page_size, has_more, catalog_mode (live or cached), and an optional India search availability flag. The brand filter uses the displayed brand string. Persist each returned live variant before returning its UUID so a result can be opened or shared directly.
- LabelInput has optional name and category plus nutrition, ingredients_text and allergens_text. The last two are nullable strings, where a supplied value records the declaration verbatim. Nutrition is an array of NutritionPanel with basis (per_100_g, per_100_ml or per_serving), serving_size (nullable object with value and unit g or ml), and values. Values is a map keyed by energy, protein, carbohydrate, total_sugars, added_sugars, total_fat, saturated_fat, trans_fat, fibre and sodium. Energy uses kcal, sodium uses mg, and the other values use g. Use finite nonnegative numbers and null for missing values. Keep one panel per basis and preserve serving size when supplied.
- LabelDraft has label (LabelInput), optional package details (brand, net quantity, serving description and servings per container), extraction_status (complete or partial), and warnings as a list of objects with field and message. Package details are editable in the review form and stay out of the assessment payload. A complete extraction still requires review. The user confirms the fields in the browser before submitting to analysis.
- ProductDetail has product (ProductSummary) and assessment (Assessment).
- Assessment has nutrition (NutritionPanel[]), ingredients ({text, allergens_text, findings}), rating, child_guidance, missing_fields, provenance, references, alternatives and recipes. Each ingredient finding has code, label, explanation and reference_ids. Use an empty list when there are no supported findings and preserve null label text. Each reference has id, title, url and locator for a page or section. Provenance lists source, optional source_url and observed_at for each evidence input used.
- Rating has status (rated or insufficient_data), stars (integer 1–5 or null), rubric_version and reasons. Each reason has code, message and reference_ids. An assessed item can have incomplete optional fields. The versioned rubric determines which missing fields prevent an overall score.
- Child guidance has status (general_guidance, limit_frequency or insufficient_data), scope, summary and reasons. Scope names the age group the cited guidance applies to. Leave scope null when there is insufficient evidence. Show declared allergens independently. A general guidance status explains observations within the available evidence and carries no blanket suitability claim.
- Alternatives contain product (ProductSummary), stars, rubric_version and comparison_reason. Select up to three other rated products from the same comparable category and nutrition basis. Rank by stars then stable product id. When the current result is rated, include only higher-rated matches under the same rubric. For an unscored result, label matches as category options without a claim of improvement.
- Recipe has slug, title, minutes, ingredients (string array), steps (string array) and allergens (string array). Display up to two curated recipes for the relevant category.

Return failures as {"error":{"code":"stable_code","message":"Readable message","fields":[]}}. Each optional field issue has path and message. Normalize FastAPI validation errors to 422 invalid_input. Use 404 product_not_found, 413 image_too_large, 415 unsupported_image, 422 unreadable_image, 429 rate_limited with Retry-After when known, and 503 provider_unavailable or ocr_disabled. Search with no matches returns 200 and an empty list. Offer retry for transient errors and manual entry when OCR fails or is disabled.

## Database and evidence

| Supabase table | Columns and constraints | Reads and writes |
| --- | --- | --- |
| products | id UUID PK, source, source_key, barcode text nullable, name, brand, variant, category_slug, image_url, source_url, label JSONB, fetched_at timestamptz. Unique (source, source_key). Index barcode and (category_slug, brand). | FastAPI upserts validated OFF product variant snapshots by source key. Seed rows use their own source and stable keys. The label JSONB uses the same validated input shape as label analysis. |
| recipes | slug text PK, category_slug, title, minutes positive integer, ingredients JSONB, steps JSONB, allergens JSONB. Index category_slug. | Seed a few original recipes. FastAPI reads by category. |

Migration 001 creates the two tables and enables RLS. Migration 002 preserves existing rows, checks nutrition and ingredient JSON shapes on new writes, and adds indexed, paginated lookup by category, brand, barcode and literal search terms. Brand and variant are existing fields on each variant row. Its label snapshot carries nutrition panels, ingredients and allergens together so provenance stays attached to the source record.

The FastAPI database adapter uses a bounded Supabase client and idempotent upserts. Reports and product recommendations are calculated from stored variants by the existing assessment pipeline. Recipes are read by category, with bundled recipes as a fallback. User-entered and OCR-reviewed labels remain ephemeral. The tables and catalog lookup function grant access to the backend service role. [Supabase Python SDK](https://supabase.com/docs/reference/python/initializing) [Supabase Row Level Security](https://supabase.com/docs/guides/database/postgres/row-level-security) · [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys)

Use Open Food Facts (OFF) through a single server-side adapter. Use a verified full-text endpoint for names and structured category filters for category-only searches. Smoke-test the adapter with the intended Indian categories before freezing mappings. Send an identifying User-Agent, request only needed fields, call search on submission, cache the search feed position and product order by normalized query and filters for 15 minutes, and respect the provider's limits. Cache product snapshots in Supabase. Use local seed and last-known catalog records when upstream is unavailable. Start a fresh first page when switching from live to cached mode so the UI can replace previous pages and label their provenance. Return 503 when the fallback lookup has no matches during an outage, so users can distinguish incomplete coverage from a live empty search. Keep OFF attribution and applicable data and image license notices. [OFF API guidance](https://openfoodfacts.github.io/openfoodfacts-server/api/) · [OFF endpoint reference](https://openfoodfacts.github.io/openfoodfacts-server/api/ref-cheatsheet/)

Normalize units only when supported by declared quantities, and keep per-100 g and per-100 mL comparisons separate. Use one deterministic rubric for both flows, with documented input requirements, bands and boundary fixtures before publishing stars. Limit the first rubric to seeded categories with reviewed evidence. Use FSSAI rules for interpreting label declarations, and ICMR-NIN for general dietary context. Link to specific references in a report and describe stars as Talk4Food's own rating. Review the current FSSAI amendments before making a regulatory statement. [FSSAI labelling regulations](https://www.fssai.gov.in/docs/food-law/regulations/Comp_Labelling%20Display_Version%20VIII_09_09_2025.pdf) · [FSSAI amendments](https://fssai.gov.in/food-law/regulations/amendments/labelling-display) · [ICMR-NIN Dietary Guidelines for Indians](https://www.nin.res.in/dietaryguidelines/pdfjs/locale/DGI24thJune2024fin.pdf)

Use Gemini for structured draft extraction only and validate the response before returning it. Tell users before upload that the image is sent to Gemini. Send the image inline, discard request bytes after extraction, and keep label content out of logs. Use the same editable form for manual entry. [Gemini image input](https://ai.google.dev/gemini-api/docs/image-understanding) · [Gemini structured outputs](https://ai.google.dev/gemini-api/docs/structured-output)

## India-first product discovery

Search traverses the India-filtered Open Food Facts feed first and then the worldwide feed when more results are needed. A search keeps its feed positions and seen product IDs for up to 15 minutes so next and previous pages retain their order. Category and keyword search use the existing provider endpoints with the same filters. Barcode lookup still opens a specific variant and carries its country metadata. An upstream India-query server error can fall back to global results when no India rows have been returned, with a notice about the unavailable India search. [Open Food Facts search reference](https://openfoodfacts.github.io/openfoodfacts-server/api/ref-cheatsheet/)

Only an explicit `en:india` entry in `countries_tags` qualifies an item for the India feed. Brand, factory location, origin and barcode prefix leave market status unchanged. Talk4Food preserves the provider's country tags and evidence URL, source, and observation time with the snapshot. “India market · OFF reported” denotes a source-reported country of sale. Global fallback may include products with another reported market or insufficient country data. Migration 003 adds nullable evidence and India-first ordering to saved catalog search. Older rows have unknown market status until refreshed from the source. [Open Food Facts product tags schema](https://openfoodfacts.github.io/documentation/docs/Product-Opener/schemas/schemas/product_tags/)

### Build a curated India catalog

1. Start with a small set of common categories. Import real barcoded products from the India-tagged Open Food Facts feed in rate-limited batches. Keep the source URL, observed time and applicable attribution. Keep each GTIN and pack variant distinct. [Open Food Facts API and reuse guidance](https://openfoodfacts.github.io/openfoodfacts-server/api/)
2. Ask contributors for a front-of-pack photo, barcode, ingredient and nutrition panels, and dated evidence of sale in India from a shop or retailer. Use photos they are entitled to submit. Record the serving basis, units and missing fields as printed. Use OCR only as a draft for review.
3. Have a reviewer compare the GTIN, brand, pack size and formulation across the label, seller evidence and existing snapshot. Store reviewer-reviewed evidence separately from the raw provider claims. Keep unresolved conflicts and missing values visible, and treat current availability as time-sensitive.
4. Publish reviewed records in batches after duplicate and provenance checks. Add a separate reviewed market status and evidence links when the first curated batch is ready. Recheck high-traffic records periodically and leave unreviewed products at source-reported or unknown status.

## Implemented rating rubric

Talk4Food compatibility version qualivue-1 uses three declared nutrients within a supported category. The first categories are breakfast cereals, biscuits, savoury snacks and beverages. Foods use a per-100 g comparison and beverages use per 100 mL. Convert a serving only when the label specifies the matching mass or volume. The report shows the original and converted panels when conversion was needed.

| Nutrient | Per 100 g lower / upper | Per 100 mL lower / upper |
| --- | --- | --- |
| Total sugars | 5 g / 15 g | 2.5 g / 7.5 g |
| Saturated fat | 1.5 g / 5 g | 0.75 g / 2.5 g |
| Sodium | 120 mg / 500 mg | 60 mg / 200 mg |

Each value earns zero points at or below the lower threshold, one point above the lower threshold and below the upper threshold, or two points at or above the upper threshold. Point totals 0 through 6 map to 5, 4, 4, 3, 2, 2 and 1 stars. A missing required metric leaves the product unscored. These thresholds are Talk4Food's demo comparison criteria. ICMR–NIN supplies general dietary context in the report.

Fictional products compare with other fictional products. Live catalog items compare with live records in the same category. User-entered label reports use real catalog variants if available and offer a category recipe when configured.

## Frontend design system

Use a light consumer-facing layout with a cream page, white cards, charcoal text and forest green for primary actions. Define semantic tokens once in Tailwind v4 and map shadcn/ui components to them. [shadcn/ui Tailwind v4 guidance](https://ui.shadcn.com/docs/tailwind-v4)

| Token use | Starting values |
| --- | --- |
| Canvas, surface, text, secondary text | #F7F7EF, #FFFFFF, #16251D, #52625A |
| Primary action and its text | #196044 and #FFFFFF |
| Border and focus ring | #CED9CF and #2563EB |
| Caution, success and neutral text | #854D0E, #166534 and #475569 |
| Type | DM Sans and system sans-serif fallback. Page headings 32–40 px, section headings 22–28 px, body 16 px, metadata 14 px. |
| Layout | 4 px spacing grid. Use 16 px mobile gutters and 24–32 px tablet/desktop gutters, 72 rem max content width, 12–16 px card radius and 44 px primary touch targets. |

- Home exposes the product search, a short list of categories, and the label upload action. Results show filter controls and scan-friendly variant cards with brand, variant or pack size, and image when available. Use a simple image placeholder when needed.
- Product detail starts with variant identity and stars plus the written rating such as “4 out of 5 stars”. Follow with nutrition basis selection, key nutrient values, an ingredient review, child guidance, alternatives, recipes and sources.
- Use a readable table for all nutrition values. Add a Recharts bar chart for comparable measurements in the same units and basis. Keep unavailable values visible as missing, and use tabular numerals for values.
- Upload has choose image, review fields, and assess states. Associate warnings with fields and keep manual entry available. Use shadcn/ui form controls, cards, alerts, tabs and skeletons. Use Lucide icons and short Framer Motion transitions with reduced-motion support. Verify focus order, keyboard controls, accessible status updates and text contrast before the demo.

## 15-hour sequence

| Time | Deliverable and checkpoint |
| --- | --- |
| Hours 0–1 | Locate the correct checkout and identify reusable code. Lock v1 payloads and demo categories. Create a small set of traceable seed variants with known expected outcomes. |
| Hours 1–3 | Wire FastAPI health and catalog routes, Supabase migration and seed, and a React Router shell. Deploy health and the shell early to verify build roots, CORS and the SPA rewrite. |
| Hours 3–6 | Ship the search-to-product path. Connect OFF search and product hydration through the catalog adapter, validate field mapping, and wire cached fallback and mobile results. |
| Hours 6–8 | Reuse or establish the deterministic rubric. Wire stars, ingredient findings, nutrition basis, child guidance and citations to the product page. Check missing fields and rating boundaries. |
| Hours 8–10 | Ship manual label entry and assessment first. Add optional Gemini extraction and review using the same form and backend assessment pipeline. |
| Hours 10–12 | Add same-category alternatives and curated recipe cards. Complete loading, empty, retry and partial-data states. Add the nutrition chart if the table and flows are stable. |
| Hours 12–15 | Exercise public URLs, product deep links, one seeded and one live search, missing fields, unreadable uploads, disabled OCR and upstream outage. Verify a narrow mobile viewport and keyboard operation. Prepare the demo path and keep remaining time for fixes. |

If the schedule slips, preserve product search, variant detail, explainable analysis, manual label review and seeded alternatives. Trim animation, chart polish and Gemini integration in that order.
