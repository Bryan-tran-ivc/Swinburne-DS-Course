import { useId, useState } from 'react'
import { formatPercent } from '../../lib/format.js'
import './instruments.css'

/** A compact overview for a short series of probability scores, in arrival order. */
export default function ScoreStrip({ scores }) {
  const [index, setIndex] = useState(0)
  const id = useId()
  if (!scores.length) return <p className="muted">No scores available.</p>
  const current = Math.min(index, scores.length - 1)
  const reading = 'Payment ' + (current + 1) + ' of ' + scores.length + ' · ' + formatPercent(scores[current], 0)
  return (
    <div className="score-strip">
      <label htmlFor={id}>Score by payment</label>
      <div className="score-strip__bars" aria-hidden="true">
        {scores.map((score, i) => (
          <span key={i} className={i === current ? 'is-current' : undefined}
            style={{ height: (score * 100) + '%' }} />
        ))}
      </div>
      <input id={id} type="range" min="1" max={scores.length} value={current + 1}
        aria-valuetext={reading} onChange={event => setIndex(Number(event.target.value) - 1)} />
      <span className="score-strip__readout">{reading}</span>
    </div>
  )
}
