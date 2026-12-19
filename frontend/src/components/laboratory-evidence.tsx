import { SourceLink } from './source-link'
import type { FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { Button, Card, Input } from '@/components/ui/primitives'

export function LaboratoryEvidence({ productName }: { productName?: string }) {
  const comparison = useMutation({ mutationFn: api.compareLaboratory })
  const result = comparison.data

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const entries = new FormData(event.currentTarget)
    const attachment = entries.get('attachment')
    entries.delete('attachment')
    const fields = Object.fromEntries(entries)
    const body = new FormData()
    body.set('record', JSON.stringify({
      ...fields,
      reported_standard: fields.reported_standard || null,
      source: fields.source || null,
      source_url: fields.source_url || null,
    }))
    if (attachment instanceof File && attachment.name) body.set('attachment', attachment)
    comparison.mutate(body)
  }

  return <Card className="report-card">
    <h2>Laboratory Evidence</h2>
    <p className="mt-2 text-sm text-muted-foreground">No authenticated report linked. Manual comparison covers moisture in rolled or flaked oats only.</p>
    <details className="mt-2">
      <summary className="text-link">Enter a laboratory result</summary>
      <p className="my-3 text-sm text-muted-foreground">
        Transcribe one measurement from the report. An attachment is optional, and Talk4Food checks the entered values without reading the file. The record is kept in this view only.
      </p>
      <form onSubmit={submit} onChange={() => { if (comparison.data || comparison.isError) comparison.reset() }}>
        <fieldset disabled={comparison.isPending} className="grid gap-3 sm:grid-cols-2">
          <label className="form-label">Product identification<Input name="product" defaultValue={productName} required maxLength={240} /></label>
          <label className="form-label">Batch or lot number<Input name="batch" required maxLength={240} /></label>
          <label className="form-label">Laboratory name<Input name="laboratory" required maxLength={240} /></label>
          <label className="form-label">Report date<Input name="report_date" type="date" required /></label>
          <label className="form-label">Comparison category
            <select name="category" className="field">
              <option value="other_or_unknown">Other or unknown</option>
              <option value="rolled_flaked_oats">Rolled or flaked oats</option>
            </select>
          </label>
          <label className="form-label">Tested parameter<Input name="parameter" required maxLength={240} placeholder="e.g. Moisture" /></label>
          <label className="form-label">Measured value<Input name="value" type="number" min="0" step="any" required /></label>
          <label className="form-label">Unit and basis<Input name="unit" required maxLength={240} placeholder="e.g. % by mass" /></label>
          <label className="form-label">Test method<Input name="method" required maxLength={240} /></label>
          <label className="form-label">Standard cited in report<Input name="reported_standard" maxLength={240} /></label>
          <label className="form-label">Report source or identifier<Input name="source" maxLength={240} /></label>
          <label className="form-label">Source URL<Input name="source_url" type="url" maxLength={2048} placeholder="https://" /></label>
          <label className="form-label">Report attachment (PDF, JPEG or PNG)
            <input name="attachment" type="file" className="file-input"
              accept="application/pdf,image/jpeg,image/png" />
          </label>
          <div><Button type="submit" disabled={comparison.isPending}>{comparison.isPending ? 'Comparing…' : 'Compare measurement'}</Button></div>
        </fieldset>
      </form>
      {comparison.isError && <p role="alert" className="mt-3 text-sm text-caution">{comparison.error.message}</p>}
      {result && <section className="mt-4 space-y-2 break-words rounded-xl bg-muted p-4">
        <p role="status" className="font-semibold">
          {result.outcome === 'within_limit' ? 'Within limit' : result.outcome === 'above_limit' ? 'Above limit' : 'Insufficient evidence'}
          {' · '}{result.verification_status === 'verified_report' ? 'Verified report' : 'Unverified user submission'}
        </p>
        <p>{result.record.parameter}: {result.record.value} {result.record.unit}</p>
        <p>{result.explanation}</p>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="font-semibold">Product and batch</dt><dd>{result.record.product} · {result.record.batch}</dd></div>
          <div><dt className="font-semibold">Laboratory and date</dt><dd>{result.record.laboratory} · {result.record.report_date}</dd></div>
          <div><dt className="font-semibold">Test method</dt><dd>{result.record.method}</dd></div>
          <div><dt className="font-semibold">Report source</dt><dd>
            {[result.record.source, result.attachment_name].filter(Boolean).join(' · ')}
            {result.record.source_url && <>
              {result.record.source && ' · '}
              <SourceLink className="text-link" href={result.record.source_url}>Source URL</SourceLink>
            </>}
          </dd></div>
          {result.record.reported_standard && <div><dt className="font-semibold">Standard cited in report</dt><dd>{result.record.reported_standard}</dd></div>}
          {result.standard && <div><dt className="font-semibold">Published benchmark</dt><dd>
            Up to {result.limit} % by mass for rolled or flaked oats.{' '}
            <SourceLink href={result.standard.url} className="text-link">{result.standard.locator}</SourceLink>
          </dd></div>}
        </dl>
        <ul className="list-disc pl-5 text-sm text-muted-foreground">
          {result.limitations.map(note => <li key={note}>{note}</li>)}
        </ul>
      </section>}
    </details>
  </Card>
}
