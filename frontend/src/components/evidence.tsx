import type { StandardComparison } from '@/lib/api'
import { Link } from 'react-router'

const colors = { Favourable: '#25805b', Caution: '#db9217', Adverse: '#b33225', Unavailable: '#bfc5bf' }
export type Check = { name: string; state: keyof typeof colors }

export function Evidence({
  parameters,
  comparisons = [],
  findings = [],
}: {
  parameters: string[]
  comparisons?: StandardComparison[]
  findings?: Check[]
}) {
  const checks: Check[] = comparisons.map((item) => ({
    name: item.name + ' criterion',
    state:
      item.status === 'meets_criterion'
        ? 'Favourable'
        : item.status === 'discrepancy'
          ? 'Caution'
          : 'Unavailable',
  }))
  for (const name of parameters) {
    checks.push(findings.find((check) => check.name === name) ?? { name, state: 'Unavailable' })
  }
  const uniqueChecks = checks.filter((check, index) =>
    checks.findIndex((candidate) => candidate.name === check.name) === index,
  )
  if (!uniqueChecks.length) {
    return (
      <section className="evidence">
        <p role="status">No evidence checks are available.</p>
      </section>
    )
  }
  const arc = 100 / uniqueChecks.length
  return (
    <section className="evidence">
      <svg viewBox="0 0 120 120" aria-hidden="true">
        {uniqueChecks.map(({ state, name }, index) => (
          <circle
            key={name}
            cx="60"
            cy="60"
            r="49"
            fill="none"
            stroke={colors[state]}
            strokeWidth="12"
            pathLength="100"
            strokeDasharray={arc - 1.5 + ' ' + (100 - arc + 1.5)}
            transform={'rotate(' + ((index * 360) / uniqueChecks.length - 90) + ' 60 60)'}
          />
        ))}
        <text x="60" y="64" textAnchor="middle" fontSize="11" fill="currentColor">
          Evidence
        </text>
      </svg>
      <div>
        <h2 className="editor">Evidence overview</h2>
        <p>Each segment covers one parameter. Label criteria apply only if the pack makes that claim.</p>
        <Link className="text-link" to="/about">
          How to read the ring →
        </Link>
      </div>
      <ul>
        {uniqueChecks.map(({ name, state }) => (
          <li key={name}>
            <span>{name}</span>
            <strong>
              <i style={{ background: colors[state] }} />
              {state}
            </strong>
          </li>
        ))}
      </ul>
    </section>
  )
}
