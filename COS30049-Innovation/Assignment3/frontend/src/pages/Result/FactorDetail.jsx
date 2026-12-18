import { formatScore, formatScoreChange } from '../../lib/format.js'
import { formatInput } from './InputsPanel.jsx'
import { scoreWithTypicalInput } from './factorScores.js'

export default function FactorDetail({ prediction, factor, fields }) {
  const { inputs, score, score_kind: kind } = prediction
  const field = fields?.find(item => item.name === factor.field)
  const raw = inputs?.[factor.field]
  const typicalScore = scoreWithTypicalInput(score, factor)
  return (
    <section className="factor-detail" aria-label="Selected factor details" aria-live="polite">
      <h3>{factor.label}</h3>
      <dl key={factor.field}>
        <div><dt>Saved input · <code>{factor.field}</code></dt>
          <dd>{raw == null || raw === '' ? 'Value unavailable' : formatInput(field, raw)}</dd></div>
        <div><dt>Payment score</dt><dd>{formatScore(score, kind)}</dd></div>
        <div><dt>Score with typical input</dt><dd>{formatScore(typicalScore, kind)}</dd></div>
      </dl>
      <p>{factor.label} {factor.direction} the score by <strong>{formatScoreChange(Math.abs(factor.delta), kind)}</strong>.</p>
    </section>
  )
}
