import { SourceLink } from './source-link'
import { basisNames, categories, type StandardComparison } from '@/lib/api'
import { Card } from '@/components/ui/primitives'

const statuses = {
  meets_criterion: 'Meets claim criterion',
  discrepancy: 'Above claim threshold',
  insufficient_evidence: 'Insufficient evidence',
}

export function EvidenceStandards({ comparisons }: { comparisons: StandardComparison[] }) {
  if (!comparisons.length) return null
  const category = categories.find(item => item.slug === comparisons[0].category)
  return <Card className="report-card">
    <h2>Evidence &amp; Standards</h2>
    <p className="my-3 text-sm text-muted-foreground">
      These comparisons use declared label values and apply to the named claims. They do not assess laboratory results or overall compliance.
    </p>
    <p className="mb-4 text-sm font-medium">Product category: {category?.name ?? 'Unconfirmed'}</p>
    <div className="grid gap-3 sm:grid-cols-2">
      {comparisons.map(item => <section key={item.id} className="min-w-0 space-y-2 rounded-xl bg-muted p-4">
        <div>
          <h3 className="font-bold">{item.name}</h3>
          <p className={item.status === 'discrepancy' ? 'text-sm font-semibold text-caution' : 'text-sm font-semibold'}>
            {statuses[item.status]}
          </p>
        </div>
        <dl className="grid gap-2 text-sm">
          <div>
            <dt className="font-semibold">Declared on label</dt>
            {item.declared.length ? <dd><ul>{item.declared.map(value => (
              <li key={value.basis}>{value.amount} {item.unit} {basisNames[value.basis].toLowerCase()}</li>
            ))}</ul></dd> : <dd>Unavailable</dd>}
          </div>
          <div>
            <dt className="font-semibold">FSSAI claim threshold</dt>
            <dd><ul>{item.limits.map(limit => (
              <li key={limit.basis}>
                At most {limit.maximum} {item.unit} {basisNames[limit.basis].toLowerCase()}
                {item.limits.length > 1 && (limit.basis === 'per_100_g' ? ' for solids' : ' for liquids')}
              </li>
            ))}</ul></dd>
          </div>
        </dl>
        <p className="text-sm">{item.explanation}</p>
        <SourceLink href={item.reference.url} className="text-link text-sm">{item.reference.title} · {item.reference.locator}</SourceLink>
      </section>)}
    </div>
  </Card>
}
