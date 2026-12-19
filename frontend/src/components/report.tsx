import { SourceLink } from './source-link'
import { lazy, Suspense, useState } from 'react'
import { ArrowUpRight, BookOpen, Clock3, Leaf, ShieldCheck } from 'lucide-react'
import { basisNames, nutrients, type Assessment, type ClaimInput, type Panel } from '@/lib/api'
import { Card } from '@/components/ui/primitives'
import { ProductCard } from '@/components/catalog'
import { LaboratoryEvidence } from '@/components/laboratory-evidence'
import { Guide } from './guide'
import { CuratedResearch, Overview } from '@/components/curated-research'
import { EvidenceStandards } from '@/components/evidence-standards'
import { ClaimChecker } from '@/components/claim-checker'
import { Evidence } from './evidence'
import { Context } from '@/routes/publication'
import { templates } from '@/lib/watch'
import type { ProductResearch } from '@/lib/api'

const NutritionChart = lazy(() => import('./nutrition-chart'))

const number = new Intl.NumberFormat('en', { maximumFractionDigits: 3 })
const sourceNames: Record<Assessment['provenance'][number]['source'], string> = {
  demo: 'Fictional demo label',
  open_food_facts: 'Open Food Facts',
  talk4food_research: 'Talk4Food research catalogue',
  manual_label: 'Manually entered label',
  confirmed_ocr: 'Reviewed label extraction',
}

function Nutrition({ panels }: { panels: Panel[] }) {
  const [selected, setSelected] = useState(panels[0]?.basis)
  const panel = panels.find(item => item.basis === selected) ?? panels[0]
  if (!panel) return <p className="text-muted-foreground">Nutrition values are unavailable.</p>

  const chart = nutrients.flatMap(([key, label, unit]) => {
    const value = panel.values[key]
    return unit === 'g' && ['protein', 'total_sugars', 'total_fat', 'fibre'].includes(key) && value != null
      ? [{ nutrient: label, grams: value }] : []
  })
  return <>
    <div className="my-4 flex flex-wrap items-center gap-2">
      {panels.map(item => <button className={'basis-tab ' + (panel.basis === item.basis ? 'selected' : '')}
        aria-pressed={panel.basis === item.basis} key={item.basis} onClick={() => setSelected(item.basis)}>
        {basisNames[item.basis]}
      </button>)}
      {panel.serving_size && <span className="text-sm text-muted-foreground">{number.format(panel.serving_size.value)} {panel.serving_size.unit}</span>}
    </div>
    <div className="grid gap-5 xl:grid-cols-2">
      <table className="nutrition-table w-full">
        <caption className="sr-only">{basisNames[panel.basis]} nutrition values</caption>
        <thead><tr><th scope="col">Nutrient</th><th scope="col">Amount</th></tr></thead>
        <tbody>{nutrients.map(([key, label, unit]) => {
          const value = panel.values[key]
          return <tr key={key}><th scope="row">{label}</th><td>{value == null ? 'Unavailable' : number.format(value) + ' ' + unit}</td></tr>
        })}</tbody>
      </table>
      {chart.length > 1 && <div className="rounded-xl bg-muted p-3" aria-hidden="true">
        <div className="mb-3 text-sm font-semibold">Nutrient amounts in grams</div>
        <Suspense fallback={<div className="h-[210px]" />}><NutritionChart data={chart} /></Suspense>
      </div>}
    </div>
  </>
}

export function Report({ assessment, claimInput, productName, category, research, code, categoryName }: {
  code?: string
  categoryName?: string | null
  category?: string | null
  assessment: Assessment
  claimInput: ClaimInput
  productName?: string
  research?: ProductResearch
}) {
  const { rating, child_guidance: child, ingredients, references } = assessment
  const sourceLinks = (ids: string[]) => ids.map(id => {
    const reference = references.find(item => item.id === id)
    return reference && <SourceLink key={id} className="text-link secondary text-xs" href={reference.url}>{reference.title}<ArrowUpRight size={12} aria-hidden="true" /></SourceLink>
  })

  const labelSource = assessment.provenance[0]
  const missingFields = assessment.missing_fields.map(field =>
    labelSource?.source === 'talk4food_research' && field === 'category'
      ? 'nutrition scoring category'
      : field.replaceAll('_', ' '),
  )
  const categoryTemplate = category
    ? Object.entries(templates).find(([slug]) => slug === category)?.[1]
    : undefined
  const missingLabel = research && !assessment.nutrition.length && !ingredients.text && !ingredients.allergens_text
  return <div className="report space-y-6">
    {research && code && <Overview research={research} code={code} name={productName || 'Product'} />}
    <ClaimChecker assessment={assessment} input={claimInput} source={labelSource ? sourceNames[labelSource.source] : 'Available label'}
      sourceUrl={labelSource?.source_url} />
    {missingLabel
      ? <div className="unavailable"><strong>Ingredient and Nutrition Information · Data not available</strong>
        <p>Nutrition and ingredients require a specific pack. Use Check a label above to analyse yours.</p></div>
      : <Evidence parameters={categoryTemplate ?? ['Laboratory analysis','Batch identity']} comparisons={assessment.standards}/>}
    {(!research || assessment.standards?.length) ? <EvidenceStandards comparisons={assessment.standards ?? []} /> : null}
    {!research && <LaboratoryEvidence productName={productName} />}
    {!missingLabel && <>
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="report-card">
        <h2>Nutrition context</h2>
        {missingFields.length > 0 && <p className="my-3 text-sm text-muted-foreground">
          Missing {missingFields.join(', ')}.
        </p>}
        {rating.reasons.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
          {rating.reasons.map(reason => <li key={reason.code}>{reason.message}</li>)}
        </ul>}
        <p className="mt-3 text-xs text-muted-foreground">Talk4Food comparison rubric {rating.rubric_version} · based on declared nutrients</p>
      </Card>
      <Card className="report-card">
        <h2 className="flex items-center gap-2"><ShieldCheck size={21} className="text-primary" aria-hidden="true" />For children</h2>
        <p className={'my-3 font-bold ' + (child.status === 'limit_frequency' ? 'text-caution' : 'text-primary')}>
          {child.status === 'limit_frequency' ? 'Occasional option' : child.status === 'general_guidance' ? 'General guidance' : 'Insufficient information'}
        </p>
        <p>{child.summary}</p>
        {child.scope && <p className="mt-2 text-sm text-muted-foreground">{child.scope}</p>}
        {child.reasons.map(reason => <p key={reason.code} className="mt-3 text-sm text-muted-foreground">{reason.message} {sourceLinks(reason.reference_ids)}</p>)}
      </Card>
    </div>

    <Card className="report-card"><h2>Nutrition facts</h2><Nutrition panels={assessment.nutrition} /></Card>

    <Card className="report-card">
      <h2>Ingredients and allergens</h2>
      <p className="my-3 whitespace-pre-wrap text-muted-foreground">{ingredients.text || 'Ingredient declaration unavailable.'}</p>
      <p className="notice"><strong>Allergen declaration</strong><span>{ingredients.allergens_text || 'Unavailable. Check the package for allergens.'}</span></p>
      {ingredients.findings.length > 0 && <ul className="mt-4 grid gap-3 sm:grid-cols-2">
        {ingredients.findings.map(finding => <li className="rounded-xl bg-muted p-4" key={finding.code}>
          <h3 className="font-bold">{finding.label}</h3>
          <p className="mt-1 text-sm">{finding.explanation}</p>
          {sourceLinks(finding.reference_ids)}
        </li>)}
      </ul>}
    </Card>

    </>}
    {research && code && <Guide code={code} name={productName || 'Product'} category={categoryName}/>}
    {research ? <CuratedResearch research={research} name={productName || 'Product'} category={category} /> : <Context product={productName}/>}
    {assessment.alternatives.length > 0 && <section>
      <h2 className="mb-1 text-2xl font-bold">Product alternatives</h2>
      <p className="mb-4 text-sm text-muted-foreground">Other products in the same category</p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{assessment.alternatives.map(item => (
        <ProductCard key={item.product.id} product={item.product} />
      ))}</div>
    </section>}

    {assessment.recipes.length > 0 && <section>
      <h2 className="mb-4 flex items-center gap-2 text-2xl font-bold"><Leaf size={22} className="text-primary" aria-hidden="true" />Make it at home</h2>
      {assessment.recipes.map(recipe => <details key={recipe.slug} className="recipe">
        <summary><span>{recipe.title}</span><span className="inline-flex items-center gap-1 text-sm text-muted-foreground"><Clock3 size={15} aria-hidden="true" />{recipe.minutes} min</span></summary>
        <div className="grid gap-4 p-5 sm:grid-cols-2">
          <div><h3 className="font-bold">Ingredients</h3><ul className="mt-2 list-disc space-y-1 pl-5">{recipe.ingredients.map(item => <li key={item}>{item}</li>)}</ul></div>
          <div><h3 className="font-bold">Method</h3><ol className="mt-2 list-decimal space-y-1 pl-5">{recipe.steps.map(item => <li key={item}>{item}</li>)}</ol></div>
          {recipe.allergens.length > 0 && <p className="text-sm text-muted-foreground">Allergens to check: {recipe.allergens.join(', ')}.</p>}
        </div>
      </details>)}
    </section>}

    <Card className="report-card">
      <h2 className="flex items-center gap-2"><BookOpen size={21} className="text-primary" aria-hidden="true" />Data and references</h2>
      <ul className="mt-3 space-y-2 text-sm">
        {assessment.provenance.map(source => <li key={source.source}>
          {source.source_url ? <SourceLink className="text-link" href={source.source_url}>{sourceNames[source.source]}<ArrowUpRight size={14} aria-hidden="true" /></SourceLink> : sourceNames[source.source]} · {source.observed_at.slice(0,10)}
        </li>)}
        {references.map(reference => <li key={reference.id}>
          {sourceLinks([reference.id])}<p className="text-muted-foreground">{reference.locator}</p>
        </li>)}
      </ul>
    </Card>
  </div>
}
