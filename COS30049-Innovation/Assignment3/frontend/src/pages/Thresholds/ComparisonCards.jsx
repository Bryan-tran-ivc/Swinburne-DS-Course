import { useState } from 'react'
import Button from '../../components/Button.jsx'
import OutcomeMatrix from '../../components/design/OutcomeMatrix.jsx'
import Panel from '../../components/Panel.jsx'
import { formatPercent, formatScore } from '../../lib/format.js'
import { changeInWords, rateChangeInWords } from './thresholdMath.js'

const MEASURES = [
  { key: 'alerts', label: 'Alerts raised', meaning: 'Payments flagged for review' },
  { key: 'tp', label: 'Fraud caught', meaning: 'Known fraud flagged' },
  { key: 'fn', label: 'Fraud missed', meaning: 'Known fraud left unflagged' },
  { key: 'fp', label: 'False alerts', meaning: 'Legitimate payments flagged' },
  { key: 'precision', label: 'Precision', meaning: 'Share of alerts that were fraud', rate: true },
  { key: 'recall', label: 'Recall', meaning: 'Share of known fraud flagged', rate: true },
  { key: 'f1', label: 'F1 score', meaning: 'Balance between precision and recall', rate: true },
]

function displayValue(value, rate) {
  if (rate) return formatPercent(value)
  return value == null ? '—' : value.toLocaleString('en-AU')
}

export default function ComparisonCards({ threshold, defaultThreshold, at, atDefault, updating, scoreKind }) {
  const [showMatrix, setShowMatrix] = useState(false)
  const compare = threshold !== defaultThreshold
  const defaultLabel = formatScore(defaultThreshold, scoreKind)
  return (
    <Panel title="Impact on reviews"
      subtitle={showMatrix
        ? `Validation outcomes at ${formatScore(threshold, scoreKind)}. Each bar shows a share of its row. Select a count to inspect it.`
        : compare ? 'Both columns use the same validation payments.' : 'Move the preview cutoff to compare it with the recommendation.'}
      actions={<Button size="sm" onClick={() => setShowMatrix(!showMatrix)}>{showMatrix ? 'Show measures table' : 'Explore outcome matrix'}</Button>}>
      {showMatrix ? <div aria-busy={updating || undefined}><OutcomeMatrix counts={at} /></div> :
      <table className="threshold-impact" aria-busy={updating || undefined}>
        <caption className="visually-hidden">Review outcomes at the selected threshold</caption>
        <thead>
          <tr>
            <th scope="col">Measure</th>
            {compare && <th scope="col">Preview<span>{formatScore(threshold, scoreKind)}</span></th>}
            <th scope="col">Recommended<span>{defaultLabel}</span></th>
          </tr>
        </thead>
        <tbody>
          {MEASURES.map(({ key, label, meaning, rate }) => {
            const delta = rate ? rateChangeInWords(at[key], atDefault[key]) : changeInWords(at[key], atDefault[key])
            return (
              <tr key={key}>
                <th scope="row">{label}<span>{meaning}</span></th>
                {compare && (
                  <td>
                    {displayValue(at[key], rate)}
                    <span>{delta.text}</span>
                  </td>
                )}
                <td>{displayValue(atDefault[key], rate)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>}
    </Panel>
  )
}
