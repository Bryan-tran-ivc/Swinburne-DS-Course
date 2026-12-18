import RiskBadge from '../../components/RiskBadge.jsx'
import AnimatedScore from '../../components/AnimatedScore.jsx'
import { formatScore } from '../../lib/format.js'

export default function PaymentScore({ prediction }) {
  const { score, threshold, high_threshold: high, score_kind: kind } = prediction
  const lower = Math.min(0, score, threshold, high)
  const upper = Math.max(score, threshold, high, kind === 'probability' ? 1 : high * 1.15)
  const position = value => ((value - lower) / (upper - lower || 1)) * 100 + '%'

  return (
    <section className="result-score-card" aria-labelledby="saved-score-title">
      <h2 id="saved-score-title">{kind === 'probability' ? 'Model probability score' : 'Model score'}</h2>
      <div className="result-header__assessment">
        <strong className="result-header__score"><AnimatedScore score={score} kind={kind} /></strong>
        <RiskBadge level={prediction.risk_level} size="lg" />
      </div>
      <div className="result-score-rule" aria-hidden="true" style={{
        '--review-mark': position(threshold), '--high-mark': position(high), '--score-mark': position(score),
      }}><span /></div>
      <dl className="result-cutoffs">
        <div><dt>Review cutoff</dt><dd>{formatScore(threshold, kind)}</dd></div>
        <div><dt>High-risk cutoff</dt><dd>{formatScore(high, kind)}</dd></div>
      </dl>
    </section>
  )
}
