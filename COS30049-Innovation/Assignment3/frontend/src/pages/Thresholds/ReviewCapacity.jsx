import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import Button from '../../components/Button.jsx'
import { formatNumber, formatPercent, formatScore } from '../../lib/format.js'
import CapacityChart from './CapacityChart.jsx'

// Equivalent cutoffs occupy the same chart point. Keep the recommended cutoff first on ties.
function capacityOptions(data) {
  const points = [{ cutoff: data.default_threshold, alerts: data.at_default.alerts, recall: data.at_default.recall }]
  data.curve.thresholds.forEach((cutoff, i) => {
    points.push({ cutoff, alerts: data.curve.alerts[i], recall: data.curve.recall[i] })
  })
  const unique = new Map()
  for (const point of points) {
    const key = `${point.alerts}/${point.recall}`
    if (!unique.has(key)) unique.set(key, point)
  }
  return [...unique.values()].sort((a, b) => b.recall - a.recall || a.alerts - b.alerts)
}

export default function ReviewCapacity({ data, current, requested, onPreview }) {
  const [input, setInput] = useState(String(data.at_default.alerts))
  const [showChart, setShowChart] = useState(false)
  const options = useMemo(() => capacityOptions(data), [data])
  const details = useRef(null)
  const { key } = useLocation()
  useEffect(() => {
    if (requested) {
      details.current.open = true
      details.current.querySelector('summary').focus({ preventScroll: true })
      details.current.scrollIntoView({ block: 'nearest' })
    }
  }, [key, requested])
  const id = useId()
  const limit = Number(input)
  const valid = input.trim() !== '' && Number.isSafeInteger(limit) && limit >= 0 && limit <= data.validation_rows
  const match = valid ? options.find(point => point.alerts <= limit) : null
  return (
    <details className="capacity-planner" ref={details}>
      <summary>Plan for a review budget</summary>
      <div className="capacity-planner__body">
        <p>How many of these {formatNumber(data.validation_rows)} validation payments could your team review? {data.validation_frauds > 0
          ? 'Find the cutoff that caught the largest share of known fraud within that limit.'
          : 'This validation set contains no known fraud, so the candidate uses the fewest reviews within your limit.'}</p>
        <label htmlFor={id}>Maximum payments to review</label>
        <input className="control" id={id} type="number" inputMode="numeric" min="0" max={data.validation_rows}
          step="1" value={input} onChange={event => setInput(event.target.value)}
          aria-invalid={!valid} aria-describedby={id + '-result'} />
        <div id={id + '-result'} aria-live="polite">
          {!valid ? <p>Enter a whole number from 0 to {formatNumber(data.validation_rows)}.</p> :
            !match ? <p>None of the sampled cutoffs fit this budget. Increase the limit to explore the available cutoffs.</p> :
              <dl className="capacity-planner__metrics">
                <div><dt>Candidate cutoff</dt><dd>{formatScore(match.cutoff, data.score_kind)}</dd></div>
                <div><dt>Review slots used</dt><dd>{formatNumber(match.alerts)} / {formatNumber(limit)}</dd></div>
                <div><dt>Known fraud caught</dt><dd>{data.validation_frauds ? formatPercent(match.recall) : 'No known fraud'}</dd></div>
              </dl>}
        </div>
        <div className="capacity-planner__actions">
          {match && <Button size="sm" onClick={() => onPreview(match.cutoff)} disabled={match.cutoff === current}>
            {match.cutoff === current ? 'Already in preview' : 'Preview this cutoff'}
          </Button>}
          <Button size="sm" aria-controls={id + '-chart'} aria-expanded={showChart} onClick={() => setShowChart(!showChart)}>
            {showChart ? 'Hide capacity chart' : 'Show capacity chart'}
          </Button>
        </div>
        <div id={id + '-chart'} hidden={!showChart}>
          {showChart && (data.validation_frauds > 0
            ? <CapacityChart options={options} data={data} limit={valid ? limit : null} match={match} onSelect={alerts => setInput(String(alerts))} />
            : <p>Recall cannot be calculated because this validation set contains no known fraud. You can still explore review counts using the budget field.</p>)}
        </div>
      </div>
    </details>
  )
}
