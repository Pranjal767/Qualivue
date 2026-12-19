export const categories = [
  { slug: 'cereals', name: 'Breakfast cereals' },
  { slug: 'biscuits', name: 'Biscuits' },
  { slug: 'snacks', name: 'Savoury snacks' },
  { slug: 'beverages', name: 'Beverages' },
] as const
export type Category = typeof categories[number]['slug']
export type CatalogCategory = { slug: string; name: string }
export type Basis = 'per_100_g' | 'per_100_ml' | 'per_serving'
export const basisNames: Record<Basis, string> = {
  per_100_g: 'Per 100 g', per_100_ml: 'Per 100 mL', per_serving: 'Per serving',
}
export const nutrients = [
  ['energy', 'Energy', 'kcal'], ['protein', 'Protein', 'g'],
  ['carbohydrate', 'Carbohydrates', 'g'], ['total_sugars', 'Total sugars', 'g'],
  ['added_sugars', 'Added sugars', 'g'], ['total_fat', 'Total fat', 'g'],
  ['saturated_fat', 'Saturated fat', 'g'], ['trans_fat', 'Trans fat', 'g'],
  ['fibre', 'Fibre', 'g'], ['sodium', 'Sodium', 'mg'],
] as const
export type Nutrient = typeof nutrients[number][0]
export type Panel = {
  basis: Basis
  serving_size: { value: number; unit: 'g' | 'ml' } | null
  values: Partial<Record<Nutrient, number | null>>
}
export type Label = {
  name: string | null
  category: Category | null
  nutrition: Panel[]
  ingredients_text: string | null
  allergens_text: string | null
}
export type Product = {
  id: string
  standard_count?: number | null
  evidence_count?: number | null
  product_code: string | null
  name: string
  brand: string | null
  variant: string | null
  barcode: string | null
  category: string | null
  category_name: string | null
  image_url: string | null
  source: 'demo' | 'open_food_facts' | 'talk4food_research'
  source_url: string | null
  market?: {
    country_tags: string[]
    source: 'open_food_facts'
    verification_status: 'source_reported'
    source_url: string
    observed_at: string
  } | null
}
export type ProductPage = {
  items: Product[]
  page: number
  page_size: number
  has_more: boolean
  catalog_mode: 'live' | 'cached'
  india_search_available?: boolean | null
}
type Reason = { code: string; message: string; reference_ids: string[] }
export type StandardComparison = {
  id: string
  name: string
  category: Label['category']
  unit: 'g' | 'mg'
  limits: { basis: 'per_100_g' | 'per_100_ml'; maximum: number }[]
  declared: { basis: Basis; amount: number }[]
  status: 'meets_criterion' | 'discrepancy' | 'insufficient_evidence'
  explanation: string
  reference: { title: string; url: string; locator: string }
}

export type Assessment = {
  standards?: StandardComparison[]
  nutrition: Panel[]
  ingredients: {
    text: string | null
    allergens_text: string | null
    findings: { code: string; label: string; explanation: string; reference_ids: string[] }[]
  }
  rating: { status: 'rated' | 'insufficient_data'; stars: number | null; rubric_version: string; reasons: Reason[] }
  child_guidance: {
    status: 'general_guidance' | 'limit_frequency' | 'insufficient_data'
    scope: string | null
    summary: string
    reasons: Reason[]
  }
  missing_fields: string[]
  provenance: { source: Product['source'] | LabelSource; source_url: string | null; observed_at: string }[]
  references: { id: string; title: string; url: string; locator: string }[]
  alternatives: { product: Product; stars: number; rubric_version: string; comparison_reason: string }[]
  recipes: { slug: string; title: string; minutes: number; ingredients: string[]; steps: string[]; allergens: string[] }[]
}
type ResearchRecordBase = {
  id: string | null
  source_revision_ids: string[]
  source_verification_status: string | null
  evidence_verification_status: string | null
  publication_status: string | null
  raw: Record<string, unknown>
}
export type ResearchSource = {
  id: string | null
  title: string | null
  source_type: string | null
  url: string | null
  publication_date: string | null
  retrieved_at: string | null
  source_verification_status: string | null
  evidence_verification_status: string | null
  publication_status: string | null
  raw: Record<string, unknown>
}
export type ResearchStandard = ResearchRecordBase & {
  issuer: string | null
  title: string | null
  section: string | null
}
export type ResearchEvidence = ResearchRecordBase & {
  evidence_type: string | null
  subject: string | null
  report_date: string | null
  laboratory: string | null
  finding: string | null
  interpretation: string | null
}
export type ProductResearch = {
  standards: ResearchStandard[]
  evidence: ResearchEvidence[]
  sources: ResearchSource[]
}
export type ProductDetail = { product: Product; assessment: Assessment; research: ProductResearch }
export type LabelDetails = {
  brand: string | null
  net_quantity: string | null
  serving_description: string | null
  servings_per_container: string | null
}
export type LabelDraft = {
  label: Label
  details?: LabelDetails
  extraction_status: 'complete' | 'partial'
  warnings: { field: string; message: string }[]
}
export type LabelSource = 'manual_label' | 'confirmed_ocr'
export type FieldIssue = { path: string; message: string }

export class ApiError extends Error {
  status: number
  fields: FieldIssue[]

  constructor(status: number, message: string, fields: FieldIssue[] = []) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')

export async function apiResponse(path: string, options?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(base + '/api/v1' + path, options)
  } catch (error) {
    if (options?.signal?.aborted) throw error
    throw new Error('Could not reach Talk4Food. Check your connection and try again.')
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new ApiError(
      response.status,
      payload?.error?.message ?? (typeof payload?.detail === 'string' ? payload.detail : 'Something went wrong. Try again in a moment.'),
      payload?.error?.fields,
    )
  }
  return response
}

export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await apiResponse(path, options)
  const payload = await response.json().catch(() => null)
  if (payload == null) throw new Error('The server returned an empty response. Try again.')
  return payload as T
}

export type ClaimInput = { product_id: string } | { label: Label; label_source: LabelSource }
export type ClaimCheck = {
  claim: string | null
  product_form?: 'solid' | 'liquid'
  fortification_marking?: 'both_present' | 'missing_required_marking'
}
export type ClaimResult = {
  claim: string
  status: 'supported' | 'potential_discrepancy' | 'insufficient_evidence'
  explanation: string
  evidence: { field: string; value: string }[]
  reference: { id?: string; title: string; url: string; locator: string } | null
  additional_references?: { title: string; url: string; locator: string }[]
  ingredient_review: {
    ingredients?: {declared:string; normalized:string}[]
    status: 'reviewed' | 'insufficient_evidence'
    issues: {
      kind: 'duplicate' | 'synonym' | 'inconsistent_declaration' | 'category_mismatch'
      entries: string[]
      explanation: string
      reference: ClaimResult['reference']
    }[]
  }
}

type LabEvidence = {
  record: {
    product: string; batch: string; laboratory: string; report_date: string;
    parameter: string; value: string; unit: string; method: string;
    reported_standard: string | null; source: string | null; source_url: string | null;
  }
  attachment_name: string | null
  verification_status: 'unverified_user_submission' | 'verified_report'
  outcome: 'within_limit' | 'above_limit' | 'insufficient_evidence'
  explanation: string
  limit: string | null
  standard: { url: string; locator: string } | null
  limitations: string[]
}

export type FoodSafetyResult = {
  status: 'match_found' | 'no_match' | 'insufficient_information'
  explanation: string
  records: {
    id: string; product: string; published_on: string; authority: string; source_url: string;
    kind: 'import_rejection' | 'recall' | 'advisory' | 'enforcement_notice' | 'food_alert';
    brand: string | null; manufacturer: string | null; batches: string[]
  }[]
  sources: { name: string; url: string; coverage: string }[]
}

export const api = {
  foodSafetyRecords: (terms: { product: string; brand: string; manufacturer: string; batch: string }) =>
    request<FoodSafetyResult>('/food-safety/records', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(terms),
    }),
  compareLaboratory: (body: FormData) => request<LabEvidence>('/laboratory/compare', { method: 'POST', body }),
  checkClaim: (check: ClaimCheck, input: ClaimInput) => request<ClaimResult>('/labels/check-claim', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...input, ...check }),
  }),
  categories: (signal?: AbortSignal) => request<CatalogCategory[]>('/categories', { signal }),
  catalogue: (signal?: AbortSignal) => request<Product[]>('/catalogue', { signal }),
  products: (params: string, signal?: AbortSignal) => request<ProductPage>('/products?' + params, { signal }),
  product: (id: string, signal?: AbortSignal) => request<ProductDetail>('/products/' + encodeURIComponent(id), { signal }),
  archiveProduct: (id: string, signal?: AbortSignal) => request<ProductDetail>('/archive/products/' + encodeURIComponent(id), { signal }),
  searchBarcode: (barcode: string, signal?: AbortSignal) => request<ProductPage>(
    '/archive/products?' + new URLSearchParams({ q: barcode, page: '1', page_size: '10', persist: 'false' }).toString(), { signal },
  ),
  extract: (file: File) => {
    const body = new FormData()
    body.append('image', file)
    return request<LabelDraft>('/labels/extract', { method: 'POST', body })
  },
  analyze: (label: Label, source: LabelSource) => request<Assessment>('/labels/analyze', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ label, source }),
  }),
}
