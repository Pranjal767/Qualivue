# Talk4Food

Talk4Food helps Indian consumers investigate packaged-food labels before buying. Search by product, category, brand, or barcode, or upload a label photo and review its transcription. Reports show declared nutrition, ingredients, allergens, claim checks, standards comparisons, a nutrition rating, child guidance, and alternatives where available.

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

## Architecture and verification

React, TypeScript and Vite serve the UI. FastAPI and Pydantic handle catalog, assessment, OCR and claim endpoints. Open Food Facts supplies product data, Supabase optionally persists snapshots and recipes, and Gemini optionally extracts label text. Rules and scoring run in Python.

From backend/, run .\.venv\Scripts\python.exe -m unittest discover -s tests -v. From frontend/, run npm run build.

See [development status](docs/development-status.md) for implemented features, gaps, and deployment notes, and [MVP architecture](docs/mvp-architecture.md) for contracts and design decisions.
