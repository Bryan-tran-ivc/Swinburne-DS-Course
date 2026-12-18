import { useState } from 'react'
import { Link } from 'react-router-dom'
import { getSchema } from '../../api/datasets.js'
import { getPrediction } from '../../api/predictions.js'
import ErrorState from '../../components/ErrorState.jsx'
import Modal from '../../components/Modal.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { REVIEW_STATUS_LABELS, SOURCE_LABELS } from '../../lib/describe.js'
import { formatDateTime, formatMoney, formatRatio, formatScore } from '../../lib/format.js'

function CutoffComparison({ payments }) {
  const ratios = payments.map(p => p.threshold > 0 ? p.score_ratio : null)
  const measured = ratios.filter(Number.isFinite)
  const min = Math.min(0, ...measured)
  const max = Math.max(1.2, ...measured) * 1.04
  const position = value => (value - min) / (max - min) * 100 + '%'
  return (
    <figure className="queue-cutoffs">
      <figcaption>Score relative to each model’s review cutoff</figcaption>
      <p>1× marks the cutoff. A score of 2× is twice that model’s cutoff.</p>
      {payments.map((p, index) => {
        const ratio = ratios[index]
        return <div className="queue-cutoffs__row" key={p.id}>
          <span>Result {p.id}</span>
          <span className="queue-cutoffs__track" aria-hidden="true">
            {Number.isFinite(ratio) && <i style={{
              left: position(Math.min(0, ratio)),
              width: Math.abs(ratio) / (max - min) * 100 + '%',
            }} />}
            <b style={{ left: position(1) }} />
          </span>
          <strong>{Number.isFinite(ratio) ? formatRatio(ratio) : 'Unavailable'}</strong>
        </div>
      })}
    </figure>
  )
}

const details = [
  ['Risk level', p => <RiskBadge level={p.risk_level} />],
  ['Review status', p => REVIEW_STATUS_LABELS[p.review.status] ?? p.review.status],
  ['Model', p => p.model.name],
  ['Model score', p => formatScore(p.score, p.score_kind)],
  ['Review cutoff', p => formatScore(p.threshold, p.score_kind)],
  ['Leading factor', p => {
    const lead = p.factors?.[0]
    return lead ? `${lead.label} ${lead.direction} the score` : 'None recorded'
  }],
  ['Entity ID', p => p.entity_id || 'None recorded'],
  ['Source', p => SOURCE_LABELS[p.source] ?? p.source],
  ['Checked', p => formatDateTime(p.created_at)],
]

function recordedValue(value, unit) {
  if (value == null || value === '') return 'Unrecorded'
  if (typeof value === 'number' && unit === 'UGX') return formatMoney(value, unit)
  if (typeof value === 'number') return unit ? `${value} ${unit}` : String(value)
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

function PaymentColumns({ payments }) {
  return (
    <thead><tr><th scope="col">Field</th>{payments.map(p => (
      <th scope="col" key={p.id}><Link to={`/predictions/${p.id}`}>Result {p.id}</Link></th>
    ))}</tr></thead>
  )
}

function InputComparison({ payments, fields }) {
  const [onlyChanges, setOnlyChanges] = useState(true)
  const [left, right] = payments.map(p => p.inputs ?? {})
  const recorded = Array.from(new Set([...Object.keys(left), ...Object.keys(right)]))
  const displayed = onlyChanges ? recorded.filter(name => recordedValue(left[name]) !== recordedValue(right[name])) : recorded
  const byName = new Map(fields.map(field => [field.name, field]))
  return (
    <section aria-label="Recorded payment inputs">
      <div className="queue-inputs__bar">
        <h3>Payment inputs</h3>
        <label><input type="checkbox" checked={onlyChanges} onChange={e => setOnlyChanges(e.target.checked)} /> Differences only</label>
      </div>
      {displayed.length > 0 ? (
        <table className="queue-compare-table">
          <caption className="visually-hidden">Recorded inputs for both payments</caption>
          <PaymentColumns payments={payments} />
          <tbody>{displayed.map(name => {
            const field = byName.get(name)
            return <tr key={name}>
              <th scope="row">{field?.label || name}</th>
              <td>{recordedValue(left[name], field?.unit)}</td>
              <td>{recordedValue(right[name], field?.unit)}</td>
            </tr>
          })}</tbody>
        </table>
      ) : <p>{recorded.length ? 'All recorded input values match.' : 'Neither result has recorded input values.'}</p>}
    </section>
  )
}

export default function QueueComparison({ ids, dataset, onClose }) {
  const predictions = useAsync(({ signal }) => Promise.all(ids.map(id => getPrediction(id, { signal }))), ids)
  const schema = useAsync(({ signal }) => getSchema(dataset.key, { signal }), [dataset.key])
  const payments = predictions.data
  return (
    <Modal open onClose={onClose} title="Compare payments" size="lg">
      {predictions.loading && <p role="status">Loading selected payments…</p>}
      {predictions.error && <ErrorState error={predictions.error} onRetry={predictions.reload} title="A selected result could not be loaded" />}
      {payments && (payments.every(p => p.dataset === dataset.key) ? (
        <div className="queue-compare-body">
          <CutoffComparison payments={payments} />
          <table className="queue-compare-table">
            <caption className="visually-hidden">Review details for both payments in {dataset.name}</caption>
            <PaymentColumns payments={payments} />
            <tbody>{details.map(([label, render]) => <tr key={label}>
              <th scope="row">{label}</th>
              {payments.map(p => <td key={p.id}>{render(p)}</td>)}
            </tr>)}</tbody>
          </table>
          <InputComparison payments={payments} fields={schema.data?.fields ?? []} />
        </div>
      ) : <p role="alert">These results belong to different portfolios. Choose two from the current portfolio.</p>)}
    </Modal>
  )
}
