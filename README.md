# Talk4Food

**Food information and community reporting for Indian consumers.**

Talk4Food brings product research, label checks and community food reports into one service. It is built around a focused catalogue of 10 everyday food products, with evidence and guidance organised by product and variant.

![Talk4Food service overview](docs/images/talk4food-service-overview.svg)

## The problem

Consumers often have to piece together food information from packaging, scattered articles, regulatory documents and social media. A label may list ingredients and nutrition, but it does not explain what a standard means, what research applies to that food, or how strong a reported concern is.

Community complaints have a separate problem: an allegation can circulate without the supporting evidence, review status or response being clear.

Talk4Food addresses both gaps:
- It puts product information and relevant evidence in one place.
- It separates documented standards, published research, lab records and household screening guidance.
- It gives consumers a way to submit and follow food-related reports.
- It distinguishes an observation or allegation from a verified finding.

## What the service includes

### Food Products

Search and open one of the current MVP products:

| Product ID | Product | Category |
| --- | --- | --- |
| TF-P001 | Paneer | Dairy |
| TF-P002 | Milk | Dairy |
| TF-P003 | Honey | Sweeteners |
| TF-P004 | Turmeric Powder | Spices |
| TF-P005 | Red Chilli Powder | Spices |
| TF-P006 | Mustard Oil | Edible oils |
| TF-P007 | Ghee | Dairy |
| TF-P008 | Black Pepper | Spices |
| TF-P009 | Mango | Fruits |
| TF-P010 | Watermelon | Fruits |

Where relevant, products have separate packaged and unpackaged, whole and ground, or prepared variants. Evidence is scoped to the product and variant it actually supports.

Product pages organise:
- Product overview, composition and ingredients.
- Commonly documented adulteration practices and vulnerability assessment, including an insufficient-evidence state.
- Applicable FSSAI and BIS standards where available.
- Research records and laboratory evidence, with source details and limitations.
- Household screening guidance, including what a home test cannot establish.
- Product-specific news and updates when relevant sources are available.
- Ask FoodBot for questions about the selected product.

![How product evidence is organised](docs/images/talk4food-product-evidence.svg)

### Ask FoodBot

FoodBot answers questions using the product research available to Talk4Food. Product-page questions are restricted to that product and variant; general questions can cover the MVP catalogue.

The intended answer path is:

```mermaid
flowchart LR
  Q[Consumer question] --> P[Identify product and variant]
  P --> R[Retrieve relevant research]
  R --> A[Generate an evidence-grounded answer]
  A --> C[Show supporting sources and limits]
  C -->|Evidence is missing| U[Say that it is not established]
```

Answers should not turn a category-level concern into a claim about a specific brand or batch. When the available material does not support an answer, FoodBot should state that limitation rather than fill the gap.

### Label and claim checks

The label workflow supports image-based text extraction where configured, followed by review of the extracted fields. The analysis uses the reviewed label data rather than treating OCR as confirmed information.

Claim checks cover supported label claims such as:
- No added sugar
- No preservatives
- No artificial colours
- High protein

The result explains whether the available declaration supports the claim, indicates a potential discrepancy, or is insufficient to assess it. It is not a laboratory certification.

### Community Support

Consumers can submit packaged-food or local food-related reports, add an observation and supporting image, and follow the review status. The community area includes report filters and account-based views. Reviewer workflows record status changes and evidence handling.

A report is not automatically treated as proof of adulteration. Public-facing verification depends on evidence review; allegations, requests for more information and verified evidence remain distinct states.

## What makes Talk4Food different

1. **Product-specific evidence, not generic food answers.** Research is attached to a defined product and variant, reducing the risk of applying a finding to the wrong food.
2. **Indian regulatory context.** Product research references relevant FSSAI and BIS material where available.
3. **Different evidence types stay separate.** Regulations, published studies, laboratory records, source-reported notices and household screening methods are not presented as interchangeable proof.
4. **Uncertainty is visible.** Missing or inconclusive evidence is shown as such. Talk4Food does not claim to have tested a product or batch when it has not.
5. **Research and reporting are connected.** Consumers can inspect available information and submit a report through the same service.
6. **A defined MVP scope.** The current catalogue is intentionally limited to 10 products so the product pages and research can be reviewed instead of presenting a large, shallow catalogue.

## How a product question moves through the service

```mermaid
flowchart TD
  S[Search or open a product] --> V[Select product variant]
  V --> D[Read composition and standards]
  D --> E[Review research and lab evidence]
  E --> H[Read screening guidance and limitations]
  H --> F[Ask FoodBot]
  F --> G[Answer with relevant sources]
  G -->|Concern needs follow-up| C[Submit a Community Support report]
  C --> R[Evidence review and status updates]
```

## Technology

- **Frontend:** React, TypeScript, Vite, React Router and Tailwind CSS.
- **Backend:** Python, FastAPI and Pydantic.
- **Data and storage:** Supabase PostgreSQL and Storage.
- **AI-assisted workflows:** Gemini for optional label text extraction; FoodBot uses the curated research retrieval flow.
- **Deployment configuration:** Vercel for the frontend and Render for the API.

## Run locally

Requirements: Python 3.12 and Node.js 22 or newer.

### Backend

PowerShell:

```powershell
cd backend
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload
```

### Frontend

In a second terminal:

```powershell
cd frontend
npm ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The API reference is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Configuration

Copy the example environment files and set values required by the features you intend to run.

| Variable | Location | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `frontend/.env` | FastAPI base URL. Defaults to `http://127.0.0.1:8000`. |
| `CORS_ORIGINS` | `backend/.env` | Comma-separated frontend origins. |
| `SUPABASE_URL` | `backend/.env` | Supabase project URL. |
| `SUPABASE_SECRET_KEY` | `backend/.env` | Server-side Supabase key. Keep private. |
| `SUPABASE_AUTH_KEY` | `backend/.env` | Supabase publishable/anon key used by authentication. |
| `GEMINI_API_KEY` | `backend/.env` | Optional key for image-based label extraction. |
| `GEMINI_MODEL` | `backend/.env` | Gemini model name; defaults to `gemini-3.5-flash-lite`. |
| `OFF_ENABLED` | `backend/.env` | Controls the legacy Open Food Facts adapter; it is not the source of the focused 10-product research catalogue. |

Never put server-side keys in frontend environment variables or commit real secrets.

## Deployment

The repository includes deployment configuration for:
- **Render:** FastAPI service rooted at `backend/`, with `/health` as the health-check path.
- **Vercel:** Vite frontend rooted at `frontend/`.

Set `VITE_API_BASE_URL` in Vercel to the deployed Render API URL. Set Render's `CORS_ORIGINS` to the deployed frontend origin. Configure the required Supabase values as Render environment secrets. Configure `GEMINI_API_KEY` only if image-based label extraction is enabled.

## Checks

From the repository root:

```powershell
cd backend
.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v
cd ..\\frontend
npm run build
```

## Evidence and safety boundaries

- Talk4Food is an information and reporting tool, not a food-testing laboratory or regulatory authority.
- A standard describes requirements; it does not establish that a particular sample complies or fails.
- Published research may apply to a category or method rather than a named product.
- A home screening test is not a substitute for an accredited laboratory test.
- A complaint is an allegation until the evidence has been reviewed.
- Do not infer a brand-, seller- or batch-level conclusion from category-level research.

## Repository

[Pranjal767/Qualivue](https://github.com/Pranjal767/Qualivue) · Working branch: `features`
