import { useId } from 'react'
import { formatPercent } from '../../lib/format.js'
import './instruments.css'

/** A controlled probability cutoff. Each mark corresponds to one underlying sample score. */
export default function CutoffRuler({ value, onChange, scores, label = 'Review cutoff' }) {
  const id = useId()
  const valid = scores.filter(score => Number.isFinite(score) && score >= 0 && score <= 1)
  const flagged = valid.filter(score => score >= value).length
  return (
    <div className="cutoff-ruler">
      <label htmlFor={id}>{label}<strong>{formatPercent(value, 0)}</strong></label>
      <div className="cutoff-ruler__plot" aria-hidden="true">
        <div className="cutoff-ruler__zone" style={{ left: value * 100 + '%' }} />
        {valid.map((score, index) => <i key={index} className={score >= value ? 'is-flagged' : undefined} style={{ left: score * 100 + '%' }} />)}
      </div>
      <input id={id} type="range" min="0" max="100" step="1" value={Math.round(value * 100)}
        aria-valuetext={formatPercent(value, 0)} aria-describedby={id + '-count'}
        onChange={event => onChange(Number(event.target.value) / 100)} />
      <p id={id + '-count'}><strong>{flagged} of {valid.length}</strong> at or above the cutoff</p>
    </div>
  )
}
