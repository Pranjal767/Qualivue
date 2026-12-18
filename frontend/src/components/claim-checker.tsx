import { useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api, type ClaimInput, type ClaimResult } from '@/lib/api'
import { Button, Card, Input } from '@/components/ui/primitives'

const statusNames: Record<ClaimResult['status'], string> = {
  supported: 'Supported',
  potential_discrepancy: 'Potential discrepancy',
  insufficient_evidence: 'Insufficient evidence',
}

export function ClaimChecker({ input, source, sourceUrl }: {
  input: ClaimInput
  source: string
  sourceUrl?: string | null
}) {
  const [claim, setClaim] = useState('')
  const check = useMutation({ mutationFn: (text: string) => api.checkClaim(text, input) })
  const result = check.data

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (claim.trim() && !check.isPending) check.mutate(claim.trim())
  }

  return <Card className="report-card">
    <h2>Claim checker</h2>
    <p className="mt-2 text-sm text-muted-foreground">Compare the wording on your pack with the available label evidence.</p>
    <form className="my-4 flex flex-wrap items-end gap-3" onSubmit={submit}>
      <label className="form-label min-w-48 flex-1">Front-of-pack claim
        <Input value={claim} onChange={event => { setClaim(event.target.value); check.reset() }}
          list="label-claim-options" maxLength={160} required disabled={check.isPending} placeholder="e.g. No added sugar" />
      </label>
      <datalist id="label-claim-options">
        <option value="No added sugar" />
        <option value="No preservatives" />
        <option value="No artificial colours" />
        <option value="High protein" />
      </datalist>
      <Button type="submit" disabled={!claim.trim() || check.isPending}>{check.isPending ? 'Checking…' : 'Check claim'}</Button>
    </form>
    {check.isError && <p role="alert" className="text-sm text-caution">{check.error.message}</p>}
    {result && <section aria-label="Claim check result" className="space-y-3 rounded-xl bg-muted p-4">
      <div role="status">
        <h3 className="break-words font-bold">{result.claim}</h3>
        <p className={result.status === 'potential_discrepancy' ? 'font-semibold text-caution' : 'font-semibold'}>
          {statusNames[result.status]}
        </p>
      </div>
      <p>{result.explanation}</p>
      {result.evidence.length > 0 && <div>
        <h4 className="text-sm font-semibold">Label evidence</h4>
        <dl className="mt-1 space-y-2 text-sm">
          {result.evidence.map(item => <div key={item.field} className="break-words">
            <dt className="font-semibold">{item.field}</dt><dd className="whitespace-pre-wrap">{item.value}</dd>
          </div>)}
        </dl>
        <p className="mt-2 text-xs text-muted-foreground">
          {sourceUrl ? <a href={sourceUrl} className="text-link">{source}</a> : source}
        </p>
      </div>}
      {[...(result.reference ? [result.reference] : []), ...(result.additional_references ?? [])].map(reference => (
        <a key={reference.url} href={reference.url} className="text-link mr-3 text-sm">
          {reference.title} · {reference.locator}
        </a>
      ))}
    </section>}
  </Card>
}
