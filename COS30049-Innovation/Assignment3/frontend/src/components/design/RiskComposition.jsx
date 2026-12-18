import { useState } from 'react'
import { RISK_LEVELS, RISK_META } from '../../lib/risk.js'
import { formatNumber, formatPercent } from '../../lib/format.js'
import './instruments.css'

/** A proportional strip and exact legend for a batch or portfolio risk breakdown. */
export default function RiskComposition({ counts }) {
  const [share, setShare] = useState(false)
  if (!RISK_LEVELS.every(level => Number.isInteger(counts?.[level]) && counts[level] >= 0)) {
    return <p className="muted">Risk breakdown unavailable.</p>
  }
  const total = RISK_LEVELS.reduce((sum, level) => sum + counts[level], 0)
  if (total === 0) return <p className="muted">No scored payments in this group.</p>
  return (
    <section className="risk-composition" aria-label="Risk composition">
      <div className="risk-composition__top">
        <p><strong>{formatNumber(total)}</strong> {total === 1 ? 'payment' : 'payments'}</p>
        <div className="instrument-switch" role="group" aria-label="Risk breakdown units">
          <button type="button" aria-pressed={!share} onClick={() => setShare(false)}>Count</button>
          <button type="button" aria-pressed={share} onClick={() => setShare(true)}>Share</button>
        </div>
      </div>
      <div className="risk-composition__strip" aria-hidden="true">
        {RISK_LEVELS.map(level => (
          <span key={level} className={'ink-' + level} style={{ width: (counts[level] / total * 100) + '%' }} />
        ))}
      </div>
      <dl className="risk-composition__key">
        {RISK_LEVELS.map(level => (
          <div key={level}>
            <dt><i className={'ink-' + level} aria-hidden="true" />{RISK_META[level].label}</dt>
            <dd>{share ? formatPercent(counts[level] / total, 1) : formatNumber(counts[level])}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
