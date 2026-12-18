/**
 * BatchSummary.jsx - the result of a successful batch: how many rows were scored, how many
 * were flagged for review, and the split by risk level.
 *
 * Wording: flagged means "worth a review", not "fraud".
 */
import Icon from '../../components/Icon.jsx'
import RiskComposition from '../../components/design/RiskComposition.jsx'
import { formatNumber } from '../../lib/format.js'

/**
 * @param {object} props
 * @param {string} props.batchId
 * @param {{rows: number, flagged: number, by_risk_level: {low: number, medium: number, high: number}}} props.summary
 * @returns {JSX.Element}
 */
export default function BatchSummary({ batchId, summary }) {
  return (
    <div className="stack">
      <div className="batch-banner batch-banner--ok" role="status">
        <Icon name="check" size={20} />
        <div>
          <p className="batch-banner__title">
            {formatNumber(summary.rows)} row{summary.rows === 1 ? '' : 's'} scored and saved.
          </p>
          <p>
            Batch <code>{batchId}</code>. {formatNumber(summary.flagged)} {summary.flagged === 1 ? 'payment was' : 'payments were'} flagged
            for review.
          </p>
        </div>
      </div>
      <RiskComposition counts={summary.by_risk_level} />
    </div>
  )
}
