# Talk4Food repository instructions

## Scope and structure

- Keep the React, TypeScript and Vite app in frontend/, the FastAPI app and PostgreSQL migrations in backend/, and architecture decisions in docs/.
- Check the existing implementation and its callers before changing a feature. Preserve working logic and fixtures. Extract reusable rules from legacy Streamlit UI only where needed for the FastAPI flow.
- Prefer a single working search-to-analysis path with a small demo catalog. Add dependencies, abstractions and infrastructure only for current requirements. Update the relevant manifest and lockfile when dependencies change.
- Keep React Router responsible for navigation, TanStack Query for server state, and React Hook Form with Zod for editable label forms. Keep Pydantic request and response models authoritative for the API. Update the frontend contract and examples when API behavior changes.
- Keep credentials in backend environment variables. Document configuration with placeholders. Restrict CORS to configured origins and keep database writes behind FastAPI.

## Data and scoring

- Use one normalization and scoring pipeline for catalog products and user-confirmed labels. Keep scoring deterministic and versioned. Keep score bands, data requirements and evidence in the backend. Render whole stars from 1 through 5 and show an explicit unscored state when required data is missing.
- Preserve nutrition units, measurement basis, provenance and unknown values. Keep per-serving, per-100 g and per-100 mL values distinct. Compare alternatives only within a comparable category and measurement basis.
- Keep the child guidance assessment separate from stars. Show its population scope, reasoning, evidence and unknowns. Avoid safety guarantees, personalized advice and unsupported claims about ingredients or additives. Use FSSAI for regulatory context and ICMR-NIN for dietary context. Attribute Open Food Facts records and identify demo data.
- Validate upload type, byte size and decoded dimensions on the server. Use Gemini only for optional extraction. Require confirmation before scoring a label, support manual entry, and keep images and raw extraction output out of persistent storage and logs.

## Design and verification

- Use mobile-first layouts, semantic Tailwind v4 tokens and shadcn/ui primitives. Use Lucide icons with appropriate accessible names, Recharts with a readable table, and motion that respects reduced-motion preferences.
- Keep body text legible, focus visible, and controls keyboard accessible. Pair color with a text label or icon. Provide loading, empty, partial-data and recoverable error states wherever the API is involved.
- Before finishing a change, verify affected routes and run relevant existing checks. Cover specific scoring and integration regressions where current checks leave a gap. For a release, verify a direct product link, a seeded search, the upload or manual entry flow, and an upstream failure case.
