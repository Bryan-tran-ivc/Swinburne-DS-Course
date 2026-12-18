/**
 * ScoreGauge.jsx - a horizontal gauge that places one score against the model's
 * alert threshold and high threshold.
 *
 * It works for every kind of score (probability, KMeans distance, isolation-forest
 * anomaly score) because it draws in units of `score_ratio = score / threshold`.
 * In those units the alert threshold is always 1.0 and the high
 * threshold is highThreshold / threshold, so the three zones look the same for every
 * model and the marker position is directly comparable.
 *
 * Accessibility: the gauge is one image with a text description, the zones are
 * labelled with words (Low / Medium / High), and the marker is a shape, not just a colour.
 */
import { formatScore, formatRatio } from '../lib/format.js'
import { riskLevelFromScore, scoreRatioOf, RISK_META } from '../lib/risk.js'

/**
 * @param {object} props
 * @param {number} props.score - the model score
 * @param {number} props.threshold - alert threshold (medium starts here)
 * @param {number} props.highThreshold - high risk starts here
 * @param {number} [props.scoreRatio] - score / threshold from the API (computed if omitted)
 * @param {'probability'|'distance'|'anomaly'} [props.scoreKind='probability'] - decides how the numbers are written (a probability is shown as a percentage)
 * @returns {JSX.Element}
 */
export default function ScoreGauge({ score, threshold, highThreshold, scoreRatio, scoreKind = 'probability' }) {
  const ratio = scoreRatioOf(score, threshold, scoreRatio)
  const highRatio = threshold > 0 ? highThreshold / threshold : 2
  const level = riskLevelFromScore(score, threshold, highThreshold)

  // The scale ends a little beyond whichever is larger: the high threshold or the score.
  const max = Math.max(highRatio * 1.25, ratio * 1.08, 1.5)
  const pct = (value) => `${Math.min(100, Math.max(0, (value / max) * 100))}%`

  const description =
    `${scoreKind} score ${formatScore(score, scoreKind)}, which is ${formatRatio(ratio)} the alert threshold of ${formatScore(threshold, scoreKind)}. ` +
    `High risk starts at ${formatScore(highThreshold, scoreKind)}. Result: ${RISK_META[level].label}.`

  return (
    <div className="gauge">
      <div className="gauge__track" role="img" aria-label={description}>
        {/* Each zone carries its own WORD so the zones are not told apart by colour only. */}
        <div className="gauge__zone gauge__zone--low" style={{ width: pct(1) }}>
          <span>Low</span>
        </div>
        <div className="gauge__zone gauge__zone--medium" style={{ left: pct(1), width: `calc(${pct(highRatio)} - ${pct(1)})` }}>
          <span>Medium</span>
        </div>
        <div className="gauge__zone gauge__zone--high" style={{ left: pct(highRatio), right: 0 }}>
          <span>High</span>
        </div>
        <div className={`gauge__marker gauge__marker--${level}`} style={{ left: pct(ratio) }} />
      </div>

      {/* Tick labels. Positions use the same scale as the track. */}
      <div className="gauge__ticks" aria-hidden="true">
        <span className="gauge__tick" style={{ left: pct(1) }}>
          Threshold {formatScore(threshold, scoreKind)}
        </span>
        <span className="gauge__tick gauge__tick--high" style={{ left: pct(highRatio) }}>
          High {formatScore(highThreshold, scoreKind)}
        </span>
      </div>

      <dl className="gauge__legend">
        <div>
          <dt>Score</dt>
          <dd className="num">{formatScore(score, scoreKind)}</dd>
        </div>
        <div>
          <dt>Compared with threshold</dt>
          <dd className="num">{formatRatio(ratio)}</dd>
        </div>
        <div>
          <dt>Result</dt>
          <dd>{RISK_META[level].label}</dd>
        </div>
      </dl>
    </div>
  )
}
