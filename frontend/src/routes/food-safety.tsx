import { useMutation } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { Button, Card, Input } from '@/components/ui/primitives'
import { ErrorNotice } from '@/components/status'
import { api, type FoodSafetyResult } from '@/lib/api'

const fields = [
  ['product', 'Product name'], ['brand', 'Brand'],
  ['manufacturer', 'Manufacturer'], ['batch', 'Batch or lot number'],
] as const

const statuses: Record<FoodSafetyResult['status'], string> = {
  match_found: 'Matching official record found',
  no_match: 'No matching record found',
  insufficient_information: 'Insufficient information to match',
}

const recordKinds: Record<FoodSafetyResult['records'][number]['kind'], string> = {
  import_rejection: 'Food import rejection alert',
  recall: 'Food recall',
  advisory: 'Advisory',
  enforcement_notice: 'Enforcement notice',
  food_alert: 'Food alert',
}

export function FoodSafetyPage() {
  const search = useMutation({ mutationFn: api.foodSafetyRecords })
  const result = search.data

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const terms = { product: '', brand: '', manufacturer: '', batch: '' }
    for (const [key] of fields) {
      const value = String(form.get(key) ?? '').trim()
      if (key === 'product') terms.product = value
      if (key === 'brand') terms.brand = value
      if (key === 'manufacturer') terms.manufacturer = value
      if (key === 'batch') terms.batch = value
    }
    search.mutate(terms)
  }

  return <div className="shell page space-y-5">
    <h1>Food-safety records</h1>
    <p className="intro">Search a limited set of reviewed FSSAI import-rejection alerts. Enter names as published and preserve punctuation and leading zeros in the batch number.</p>
    <Card className="report-card">
      <form onSubmit={submit} onChange={() => { if (result || search.isError) search.reset() }}>
        <fieldset disabled={search.isPending} className="grid gap-3 sm:grid-cols-2">
          {fields.map(([key, label]) => <label className="form-label" key={key}>
            {label}<Input name={key} maxLength={160} />
          </label>)}
          <div><Button type="submit">{search.isPending ? 'Searching…' : 'Search records'}</Button></div>
        </fieldset>
      </form>
    </Card>
    {search.isError && <ErrorNotice message={search.error.message} />}
    {result && <>
      <section role="status" className="space-y-2">
        <h2 className="text-xl font-semibold">{statuses[result.status]}</h2>
        <p>{result.explanation}</p>
        <p className="text-sm text-muted-foreground">This lookup cannot establish that a product is safe.</p>
      </section>
      {result.records.map(record => <Card className="report-card" key={record.id}>
        <h2>{record.product}</h2>
        <p className="text-sm font-semibold">{recordKinds[record.kind]} · {record.id}</p>
        <dl className="my-3 grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="font-semibold">Issuing authority</dt><dd>{record.authority}</dd></div>
          <div><dt className="font-semibold">Official record date</dt><dd>{record.published_on}</dd></div>
          <div><dt className="font-semibold">Brand</dt><dd>{record.brand ?? 'Not published separately'}</dd></div>
          <div><dt className="font-semibold">Manufacturer</dt><dd>{record.manufacturer ?? 'Not published'}</dd></div>
          <div><dt className="font-semibold">Affected batches</dt><dd>{record.batches.join(', ') || 'Not published'}</dd></div>
        </dl>
        <a className="text-link" href={record.source_url}>View official FSSAI record</a>
      </Card>)}
      <Card className="report-card">
        <h2>Official sources and coverage</h2>
        <ul className="mt-3 space-y-2 text-sm">
          {result.sources.map(source => <li key={source.url}>
            <a href={source.url} className="text-link">{source.name}</a>
            <p>{source.coverage}</p>
          </li>)}
        </ul>
      </Card>
    </>}
  </div>
}
