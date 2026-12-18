/**
 * The unreviewed results for the selected risk level, newest first,
 * with links to each result and to the review queue.
 *
 * "Unreviewed" means the review status is still "New". The server applies the source and
 * time range, so `items` is the first page of exactly what the table describes and `total`
 * is the true number of matches. The table shows those rows; the queue is the place to work
 * through the rest, and the panel says how many there are so a short list is never mistaken
 * for a short queue.
 */
import { Link, useNavigate } from 'react-router-dom'
import DataTable from '../../components/DataTable.jsx'
import Button from '../../components/Button.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Panel from '../../components/Panel.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import { formatDateTime, formatRatio, formatScore } from '../../lib/format.js'

/** Columns of the table. */
const COLUMNS = [
  {
    key: 'id',
    header: 'Result',
    render: (row) => (
      <Link to={`/predictions/${row.id}`} onClick={(event) => event.stopPropagation()}>
        Result {row.id}
      </Link>
    ),
  },
  { key: 'risk', header: 'Risk level', render: (row) => <RiskBadge level={row.risk_level} /> },
  {
    key: 'score',
    header: 'Score against threshold',
    align: 'right',
    render: (row) => (
      <>
        {formatScore(row.score, row.score_kind)} <span className="muted">of {formatScore(row.threshold, row.score_kind)}</span>
        <span className="table-sub">{formatRatio(row.score_ratio)} the threshold</span>
      </>
    ),
  },
  { key: 'model', header: 'Model', render: (row) => row.model.name },
  { key: 'created_at', header: 'Checked', render: (row) => formatDateTime(row.created_at) },
]

/**
 * @param {object} props
 * @param {object[]} props.items - the newest unreviewed results that match the page's filters
 * @param {number} props.total - how many results match those filters (can be more than `items`)
 * @param {boolean} props.loading
 * @param {object|null} props.error
 * @param {() => void} props.onRetry
 * @param {string} props.risk
 * @param {(level: string) => void} props.onRiskChange
 * @param {string} props.queueLink
 * @returns {JSX.Element}
 */
export default function PendingReviews({ items, total, loading, error, onRetry, risk, onRiskChange, queueLink }) {
  const navigate = useNavigate()

  return (
    <Panel
      title="Payments to review"
      subtitle="Payments awaiting a decision, newest first."
      actions={
        <Link className="link-arrow" to={queueLink}>
          Open review queue
        </Link>
      }
    >
      <div className="stack">
        <div className="review-risk-options" role="group" aria-label="Review list risk filter">
          {[['high', 'High risk'], ['medium', 'Medium risk'], ['', 'All risk levels']].map(([level, label]) =>
            <button key={label} type="button" aria-pressed={risk === level} onClick={() => onRiskChange(level)}>{label}</button>
          )}
        </div>
        {error ? (
          <ErrorState error={error} onRetry={onRetry} title="The waiting results could not be loaded" />
        ) : (
          <DataTable
            caption="Payments waiting for review at the selected risk level"
            columns={COLUMNS}
            rows={items}
            loading={loading}
            onRowClick={(row) => navigate(`/predictions/${row.id}`)}
            emptyTitle={risk ? `No ${risk}-risk payments awaiting review in this view` : 'No payments awaiting review in this view'}
            emptyMessage={risk ? 'You can check the other risk levels in this portfolio.' : 'New checks appear here until a reviewer records a decision.'}
            emptyAction={risk ? <Button size="sm" onClick={() => onRiskChange('')}>Show all risk levels</Button> : null}
          />
        )}
        {!loading && !error && (
          <p className="muted text-sm">
            Showing {items.length} of {total.toLocaleString('en-AU')} matching {total === 1 ? 'result' : 'results'}.
            {total > items.length && ' The queue lists the rest.'}
          </p>
        )}
      </div>
    </Panel>
  )
}
