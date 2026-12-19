# Talk4Food

Talk4Food helps Indian consumers investigate packaged-food labels before buying. Search by product, category, brand, or barcode, or upload a label photo and review its transcription. Reports show declared nutrition, ingredients, allergens, claim checks, standards comparisons, a nutrition rating, child guidance, and alternatives where available.

The Food Scanner reads EAN and UPC barcodes from the camera or an uploaded package photo, then looks up the product. The label OCR flow drafts printed fields for review before analysis.

## Local setup in VS Code

Open the repository root. Use Python 3.12, Node.js 22 or newer, and two PowerShell terminals.

**Backend**

~~~powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
~~~

**Frontend**

~~~powershell
cd frontend
npm ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
~~~

Open [Talk4Food](http://localhost:5173) or the [API reference](http://127.0.0.1:8000/docs). Choose **Try a demo product** for a credential-free walkthrough. In VS Code, select backend/.venv/Scripts/python.exe using **Python: Select Interpreter**.

## Environment variables

| File | Variable | Purpose |
| --- | --- | --- |
| backend/.env | CORS_ORIGINS | Comma-separated frontend origins. Defaults to localhost and 127.0.0.1 on port 5173. |
| backend/.env | OFF_ENABLED | Defaults to true. Set false for a demo without live Open Food Facts requests. |
| backend/.env | SUPABASE_URL | Optional Supabase project root URL. Required together with the server key for persistence. |
| backend/.env | SUPABASE_SECRET_KEY | Optional server-side secret or legacy service-role key. |
| backend/.env | GEMINI_API_KEY | Optional Gemini Developer API key for image extraction. |
| backend/.env | GEMINI_MODEL | Defaults to gemini-3.5-flash-lite. |
| frontend/.env | VITE_API_BASE_URL | Public FastAPI URL. Defaults to http://127.0.0.1:8000. |

Keep secrets in the backend environment. Commit placeholder .env.example files only. Restart the relevant dev server after changing environment settings.

For Supabase, apply migrations 001 through 003 in order, skipping previously applied migrations. From backend/, run .\.venv\Scripts\python.exe -m seeds.load --check for a read-only check. Running the command without --check writes demo data.

## Deployment

The repository is configured for a Vercel static frontend (`frontend/`) and a Render FastAPI service (`backend/`). Set Vercel's `VITE_API_BASE_URL` to the deployed Render service URL. In Render, set `CORS_ORIGINS` to the exact Vercel site origin, and configure `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `SUPABASE_AUTH_KEY` as secrets. `GEMINI_API_KEY` is optional; without it, label entry remains available without AI extraction. Keep the Render health check at `/health`.

The connected Supabase project already contains the 40 curated product rows and the product-code/research columns. Apply `backend/migrations/004_grievances.sql` before enabling Community Support and reviewer routes. The focused research catalogue can use the existing private `talk4food-research` Storage release; migration `007_food_releases.sql` is optional while that release remains available. Do not apply migration `006_curated_catalog.sql` again to this project; its columns and catalogue data are already present.

## Live Demo

- **Frontend:** https://talk4food-1.onrender.com
- **Backend API:** https://talk4food.onrender.com
- **API Health:** https://talk4food.onrender.com/health

## Architecture and verification

React, TypeScript and Vite serve the UI. FastAPI and Pydantic handle catalog, assessment, OCR and claim endpoints. Open Food Facts supplies product data, Supabase optionally persists snapshots and recipes, and Gemini optionally extracts label text. Rules and scoring run in Python.

From backend/, run .\.venv\Scripts\python.exe -m unittest discover -s tests -v. From frontend/, run npm run build.

See [development status](docs/development-status.md) for implemented features, gaps, and deployment notes, and [MVP architecture](docs/mvp-architecture.md) for contracts and design decisions.
