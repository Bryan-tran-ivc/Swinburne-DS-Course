import { useState } from 'react'
import './outcome-matrix.css'

const outcomes = {
  tp: { title: 'Fraud caught', row: 'fraud', flagged: true },
  fn: { title: 'Fraud missed', row: 'fraud', flagged: false },
  fp: { title: 'False alerts', row: 'legitimate', flagged: true },
  tn: { title: 'Legitimate and unflagged', row: 'legitimate', flagged: false },
}
const rows = [
  { label: 'Known fraud', keys: ['tp', 'fn'] },
  { label: 'Legitimate', keys: ['fp', 'tn'] },
]
const number = new Intl.NumberFormat('en')
const percentage = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 })

/** Explore exact counts by known payment label (rows) and model decision (columns). */
export default function OutcomeMatrix({ counts }) {
  const [selected, setSelected] = useState('tp')
  if (!Object.keys(outcomes).every(key => Number.isSafeInteger(counts?.[key]) && counts[key] >= 0)) {
    return <p>Outcome counts are unavailable for this selection.</p>
  }
  const cell = outcomes[selected]
  const decisions = cell.flagged ? counts.tp + counts.fp : counts.fn + counts.tn
  const cohort = cell.row === 'fraud' ? counts.tp + counts.fn : counts.fp + counts.tn
  const value = counts[selected]
  const share = (denominator) => denominator ? percentage.format(value / denominator) : '—'
  return (
    <div className="outcome-matrix">
      <table>
        <caption className="visually-hidden">Payment outcomes. Select a count to inspect its share of each group.</caption>
        <thead><tr><th scope="col">Known outcome</th><th scope="col">Flagged</th><th scope="col">Unflagged</th></tr></thead>
        <tbody>{rows.map(({ label, keys }) => {
          const total = counts[keys[0]] + counts[keys[1]]
          return <tr key={label}>
            <th scope="row">{label}</th>
            {keys.map(key => <td key={key}>
              <button type="button" aria-pressed={selected === key}
                aria-label={`${outcomes[key].title}, ${number.format(counts[key])} payments`}
                onClick={() => setSelected(key)}>
                <strong>{number.format(counts[key])}</strong>
                <span className="outcome-matrix__track" aria-hidden="true"><i style={{ width: `${total ? counts[key] / total * 100 : 0}%` }} /></span>
              </button>
            </td>)}
          </tr>
        })}</tbody>
      </table>
      <div className="outcome-matrix__reading" aria-live="polite">
        <h3>{cell.title}</h3>
        <p>{number.format(value)} {cell.row === 'fraud' ? 'fraudulent' : 'legitimate'} {value === 1 ? 'payment' : 'payments'} {value === 1 ? 'was' : 'were'} {cell.flagged ? 'flagged for review' : 'left unflagged'}.</p>
        <dl>
          <div><dt>Of {cell.row === 'fraud' ? 'known fraud' : 'legitimate payments'}</dt><dd>{share(cohort)}</dd></div>
          <div><dt>Of {cell.flagged ? 'flagged' : 'unflagged'} payments</dt><dd>{share(decisions)}</dd></div>
        </dl>
        {(!cohort || !decisions) && <small>A dash means the group contains zero payments.</small>}
      </div>
    </div>
  )
}
