import { SourceLink } from './source-link'
import { useId, useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api, basisNames, nutrients, type Assessment, type ClaimCheck, type ClaimInput, type ClaimResult } from '@/lib/api'
import { Button, Card, Input } from '@/components/ui/primitives'

const statusNames: Record<ClaimResult['status'], string> = {
  supported: 'Supported by available label data',
  potential_discrepancy: 'Potential discrepancy',
  insufficient_evidence: 'Insufficient evidence',
}
const ingredientIssueNames = {
  duplicate: 'Repeated ingredient',
  synonym: 'Equivalent ingredient names',
  inconsistent_declaration: 'Inconsistent declaration',
  category_mismatch: 'Possible product-category mismatch',
}

export function ClaimChecker({ input, source, sourceUrl, assessment }: {
  assessment: Assessment
  input: ClaimInput
  source: string
  sourceUrl?: string | null
}) {
  const [claim, setClaim] = useState('')
  const [form, setForm] = useState<ClaimCheck['product_form']>()
  const [marking, setMarking] = useState<ClaimCheck['fortification_marking']>()
  const choices = useId()
  const check = useMutation({ mutationFn: (options: ClaimCheck) => api.checkClaim(options, input) })
  const result = check.data
  const normalized = claim.trim().toLowerCase().replace(/\s+/g, ' ')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (claim.trim() && !check.isPending) {
      check.mutate({ claim: claim.trim(), product_form: form, fortification_marking: marking })
    }
  }

  return <Card className="report-card">
    <h2>Claim checker</h2>
    <p className="mt-2 text-sm text-muted-foreground">Compare the wording on your pack with the available label evidence.</p>
    <details className="mt-3 rounded-xl border p-3">
      <summary className="font-semibold">Declarations used for checks</summary>
      <p>Source &middot; {source}</p>
      <p>Ingredients &middot; {assessment.ingredients.text || 'Unavailable'}</p>
      <p>Allergens &middot; {assessment.ingredients.allergens_text || 'Unavailable'}</p>
      <p>Declared additive codes &middot; {assessment.ingredients.text?.match(/\b(?:INS|E)\s*[-:]?\s*\d{3,4}[a-z]?(?:\([ivx]+\))?/gi)?.join(', ') || 'None identified in the available text'}</p>
      {assessment.nutrition.map(panel => <p key={panel.basis}>{basisNames[panel.basis]} &middot; {nutrients.flatMap(([key,label,unit])=>panel.values[key] == null ? [] : [label+' '+panel.values[key]+' '+unit]).join(', ')}</p>)}
      {!assessment.nutrition.length && <p>Nutrition unavailable</p>}
      <p>Front-label wording requires confirmation on the pack. FSSAI licence details are unavailable.</p>
    </details>
    <form className="my-4 flex flex-wrap items-end gap-3" onSubmit={submit}>
      <label className="form-label min-w-48 flex-1">Front-of-pack claim
        <Input value={claim} onChange={event => { setClaim(event.target.value); check.reset() }}
          list={choices} maxLength={160} required disabled={check.isPending} placeholder="e.g. No added sugar" />
      </label>
      <datalist id={choices}>
        <option value="No added sugar" />
        <option value="No preservatives" />
        <option value="No artificial colours" />
        <option value="High protein" />
        <option value="Sugar-free" />
        <option value="Low fat" />
        <option value="Natural" />
        <option value="Organic" />
        <option value="Fortified" />
      </datalist>
      {['sugar-free', 'sugar free', 'low fat', 'low-fat'].includes(normalized) && <label className="form-label">
        Food form
        <select className="field" disabled={check.isPending} value={form ?? ''} onChange={event => {
          setForm((event.target.value || undefined) as ClaimCheck['product_form'])
          check.reset()
        }}>
          <option value="">Use label category</option><option value="solid">Solid</option><option value="liquid">Liquid</option>
        </select>
      </label>}
      {/^fortified(?:$| with )/.test(normalized) && <label className="form-label">
        Fortification markings on the full pack
        <select className="field" disabled={check.isPending} value={marking ?? ''} onChange={event => {
          setMarking((event.target.value || undefined) as ClaimCheck['fortification_marking'])
          check.reset()
        }}>
          <option value="">Unknown</option>
          <option value="both_present">Named fortificant and +F logo present</option>
          <option value="missing_required_marking">One or both markings missing</option>
        </select>
      </label>}
      <Button type="submit" disabled={!claim.trim() || check.isPending}>{check.isPending ? 'Checking…' : 'Check claim'}</Button>
      <Button type="button" variant="outline" disabled={check.isPending}
        onClick={() => check.mutate({ claim: null })}>Review ingredients</Button>
    </form>
    {check.isError && <p role="alert" className="text-sm text-caution">{check.error.message}</p>}
    {result && <section aria-label="Claim check result" className="space-y-3 rounded-xl bg-muted p-4">
      <div role="status">
        <h3 className="break-words font-bold">{result.claim}</h3>
        {check.variables?.claim != null && <p className={result.status === 'potential_discrepancy' ? 'font-semibold text-caution' : 'font-semibold'}>
          {result.reference?.id === 'fssai-organic' && result.status === 'insufficient_evidence' ? 'Requires verification (insufficient evidence)' : statusNames[result.status]}
        </p>}
      </div>
      {check.variables?.claim != null && <p>{result.explanation}</p>}
      {result.evidence.length > 0 && <div>
        <h4 className="text-sm font-semibold">Label evidence</h4>
        <dl className="mt-1 space-y-2 text-sm">
          {result.evidence.map(item => <div key={item.field} className="break-words">
            <dt className="font-semibold">{item.field}</dt><dd className="whitespace-pre-wrap">{item.value}</dd>
          </div>)}
        </dl>
        <p className="mt-2 text-xs text-muted-foreground">
          {sourceUrl ? <SourceLink href={sourceUrl} className="text-link">{source}</SourceLink> : source}
        </p>
      </div>}
      {[...(result.reference ? [result.reference] : []), ...(result.additional_references ?? [])].map(reference => (
        <SourceLink key={reference.url} href={reference.url} className="text-link mr-3 text-sm">
          {reference.title} · {reference.locator}
        </SourceLink>
      ))}
      <div className="border-t border-border pt-3" aria-label="Ingredient declaration review">
        {!!result.ingredient_review.ingredients?.length && <details>
          <summary>Declared ingredients and normalised names</summary>
          {result.ingredient_review.ingredients.map((item,i)=><p key={i}>{item.declared} &rarr; {item.normalized}</p>)}
        </details>}
        {result.ingredient_review.status === 'insufficient_evidence' ?
          <p>A readable ingredient declaration is needed for this review.</p> :
          result.ingredient_review.issues.length === 0 ?
            <p>The ingredient screen found no issue in the patterns it checks.</p> :
            <ul className="space-y-3">{result.ingredient_review.issues.map((issue, index) =>
              <li key={index} className="break-words">
                <h4 className="font-semibold">{ingredientIssueNames[issue.kind]}</h4>
                <p>{issue.entries.join(' · ')}</p>
                <p>{issue.explanation}</p>
                {issue.reference && <SourceLink className="text-link text-sm" href={issue.reference.url}>{issue.reference.locator}</SourceLink>}
              </li>
            )}</ul>}
      </div>
    </section>}
  </Card>
}
