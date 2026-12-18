/**
 * LatestAlert.jsx - a card with the plain-English explanation of the most recent flagged
 * payment of the session.
 *
 * Wording: "alert" and "flagged" always mean "worth a review". The
 * known outcome is shown only as demonstration data, apart from the model's verdict.
 */
import { Link } from 'react-router-dom'
import EmptyState from '../../components/EmptyState.jsx'
import Panel from '../../components/Panel.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import { formatRatio, formatScore } from '../../lib/format.js'
import { formatClock } from '../../lib/time.js'

/** Words for the known outcome. */
const OUTCOME_WORDS = { fraud: 'Fraud', legit: 'Legitimate' }

/**
 * @param {object} props
 * @param {object|null} props.alert - the latest flagged Prediction, or null
 * @returns {JSX.Element}
 */
export default function LatestAlert({ alert }) {
  return (
    <Panel title="Latest alert" subtitle="The most recent payment flagged for review.">
      {alert ? (
        <div className="stack">
          <div className="row">
            <RiskBadge level={alert.risk_level} />
            <span className="muted text-sm">at {formatClock(alert.created_at)}</span>
          </div>
          <p className="latest-alert__score num">
            Score {formatScore(alert.score, alert.score_kind)} against a threshold of {formatScore(alert.threshold, alert.score_kind)} ({formatRatio(alert.score_ratio)} the threshold).
          </p>
          <blockquote className="latest-alert__text">{alert.explanation ? alert.explanation.text : 'No explanation was returned.'}</blockquote>
          <p className="muted text-sm">
            Known outcome (demonstration data): <strong>{OUTCOME_WORDS[alert.actual_label] || 'not recorded'}</strong>. This comes from the
            replayed dataset; it is not the model’s verdict.
          </p>
          <Link to={`/predictions/${alert.id}`} target="_blank" rel="noopener noreferrer">
            Open result {alert.id}
            <span className="visually-hidden"> in a new tab</span>
          </Link>
        </div>
      ) : (
        <EmptyState icon="monitor" title="No alert yet" message="Flagged payments are rare. The latest one appears here with its explanation." />
      )}
    </Panel>
  )
}
