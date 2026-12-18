/**
 * ResultHeader.jsx - the strongest recorded factor and facts about the saved check.
 *
 * The known outcome (`actual_label`) exists only for demonstration payments (samples
 * and replayed rows). It is shown as a separate fact with its own wording and is never
 * mixed into the risk badge, because it is what really happened and not the model's verdict.
 */
import { useState } from 'react'
import Panel from '../../components/Panel.jsx'
import Icon from '../../components/Icon.jsx'
import FactorDetail from './FactorDetail.jsx'
import FactorsPanel from './FactorsPanel.jsx'
import { entityIdLabel } from '../../lib/datasetInfo.js'
import { REVIEW_STATUS_LABELS, SOURCE_LABELS } from '../../lib/describe.js'
import { formatDateTime, formatScoreChange } from '../../lib/format.js'

/** Words for the known outcome of a demonstration payment. */
const OUTCOME_WORDS = { fraud: 'Fraud', legit: 'Legitimate' }

/**
 * @param {object} props
 * @param {object} props.prediction - the Prediction object
 * @param {string|null} [props.entityLabel] - schema `entity_label`, used to name the entity ID
 * @returns {JSX.Element}
 */
export default function ResultHeader({ prediction, entityLabel, fields }) {
  const p = prediction
  const [showFactors, setShowFactors] = useState(false)
  const [selectedField, setSelectedField] = useState(null)
  const [direction, setDirection] = useState('all')
  const factors = p.factors ?? []
  const strongest = factors[0]
  const selected = factors.find(factor => factor.field === selectedField)
  const facts = [
    ['Checked', formatDateTime(p.created_at)],
    ['Source', SOURCE_LABELS[p.source] || p.source],
    ['Review status', REVIEW_STATUS_LABELS[p.review.status] || p.review.status],
  ]
  if (p.created_by) facts.push(['Checked by', p.created_by])
  if (p.entity_id) facts.push([entityIdLabel(entityLabel), p.entity_id])
  if (p.base_sample_id != null) facts.push(['Started from', `Sample ${p.base_sample_id}`])
  if (p.actual_label) facts.push(['Recorded outcome', OUTCOME_WORDS[p.actual_label] || p.actual_label])

  const recordDetails = (
    <dl className="result-facts">
      {facts.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )

  return (
    <Panel className="result-header">
      <div className="result-header__grid">
        <div>
          <h2 className="result-header__title">Strongest recorded factor</h2>
          {strongest ? <>
            <p className="result-top-factor"><strong>{strongest.label}</strong> {strongest.direction} the model score by <strong>{formatScoreChange(Math.abs(strongest.delta), p.score_kind)}</strong> compared with its typical value.</p>
            <details className="result-impact" onToggle={event => setShowFactors(event.currentTarget.open)}>
              <summary>Inspect factor impacts</summary>
              {showFactors && <>
                <FactorsPanel prediction={p} selectedField={selectedField} onSelect={setSelectedField}
                  direction={direction} onDirectionChange={setDirection} />
                {selected && <FactorDetail prediction={p} fields={fields} factor={selected} />}
              </>}
            </details>
          </> : <p className="result-top-factor">No individual input produced a material change in the recorded comparisons.</p>}
        </div>

        <details className="result-record">
          <summary><span>Check details<small>{formatDateTime(p.created_at)}</small></span> <Icon name="chevronDown" size={16} /></summary>
          {recordDetails}
        </details>
      </div>
    </Panel>
  )
}
