/**
 * QueueTable.jsx - the review queue's table: one row per saved result.
 *
 * Sorting is done by the server (the table only shows the arrow and reports clicks), so
 * the order is right across all pages and not just the 25 rows on screen. A row opens the
 * detail drawer by click, Enter or Space; the arrow keys move between rows (see DataTable).
 *
 * The "reason" column gives a one-line answer to "why is this here": the first factor
 * that moved the score, or the start of the written explanation.
 */
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'
import Button from '../../components/Button.jsx'
import DataTable from '../../components/DataTable.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import { REVIEW_STATUS_LABELS, SOURCE_LABELS } from '../../lib/describe.js'
import { formatDateTime, formatRatio, formatScore } from '../../lib/format.js'

/** Longest reason shown in a cell before it is cut with an ellipsis. */
const REASON_LENGTH = 90

/**
 * A one-line reason for a result.
 * @param {object} prediction
 * @returns {string}
 */
export function reasonOf(prediction) {
  const factor = prediction.factors && prediction.factors[0]
  if (factor) return `${factor.label} ${factor.direction} the score`
  const text = prediction.explanation ? prediction.explanation.text : ''
  if (!text) return 'No reason recorded'
  return text.length > REASON_LENGTH ? `${text.slice(0, REASON_LENGTH - 1).trimEnd()}…` : text
}

function CaseLink({ row }) {
  const { search } = useLocation()
  return <Link to={`/predictions/${row.id}`} state={{ queueSearch: search || '?dataset=' + encodeURIComponent(row.dataset) }}
    onClick={event => event.stopPropagation()}>Result {row.id}</Link>
}

/** Table columns. `key` equals the API sort name for the sortable ones. */
const COLUMNS = [
  { key: 'risk', header: 'Risk level', render: (row) => <RiskBadge level={row.risk_level} /> },
  {
    key: 'id',
    header: 'Result',
    render: (row) => (
      <CaseLink row={row} />
    ),
  },
  {
    key: 'score',
    header: 'Score against threshold',
    sortable: true,
    align: 'right',
    render: (row) => (
      <>
        {formatScore(row.score, row.score_kind)} <span className="muted">of {formatScore(row.threshold, row.score_kind)}</span>
      </>
    ),
  },
  { key: 'score_ratio', header: 'Ratio', sortable: true, align: 'right', render: (row) => formatRatio(row.score_ratio) },
  { key: 'model', header: 'Model', render: (row) => row.model.name },
  { key: 'created_at', header: 'Checked', sortable: true, render: (row) => formatDateTime(row.created_at) },
  { key: 'source', header: 'Source', render: (row) => SOURCE_LABELS[row.source] || row.source },
  { key: 'status', header: 'Review status', render: (row) => REVIEW_STATUS_LABELS[row.review.status] || row.review.status },
  {
    key: 'reason',
    header: 'Reason',
    render: (row) => (
      <span className="queue-reason" title={reasonOf(row)}>
        {reasonOf(row)}
      </span>
    ),
  },
]

const essentialColumns = COLUMNS.filter(column => ['risk', 'id', 'score'].includes(column.key)).map(column =>
  column.key === 'score'
    ? { ...column, header: 'Score', render: row => formatScore(row.score, row.score_kind) }
    : column)

/**
 * @param {object} props
 * @param {object[]} props.rows - Predictions of the current page
 * @param {boolean} props.loading
 * @param {{key: string, order: 'asc'|'desc'}} props.sort - current sort
 * @param {(sort: {key: string, order: 'asc'|'desc'}) => void} props.onSortChange
 * @param {(row: object) => void} props.onOpen - open the detail drawer
 * @param {import('react').ReactNode} props.emptyAction - shown when there are no rows
 * @param {string} props.emptyTitle
 * @param {string} props.emptyMessage
 * @returns {JSX.Element}
 */
export default function QueueTable({ rows, loading, sort, onSortChange, onOpen, emptyAction, emptyTitle, emptyMessage,
  compareIds, onToggleCompare, refreshing, onRowShortcut }) {
  const narrow = useNarrowScreen(560)
  const [expanded, setExpanded] = useState(false)
  const selectionColumn = {
    key: 'compare', header: 'Compare',
    render: row => (
      <label className="queue-compare-check" onClick={event => event.stopPropagation()} onKeyDown={event => event.stopPropagation()}>
        <input type="checkbox" checked={compareIds.includes(row.id)}
          disabled={refreshing || (compareIds.length === 2 && !compareIds.includes(row.id))}
          onChange={() => onToggleCompare(row.id)} aria-label={`Compare result ${row.id}`} />
      </label>
    ),
  }
  const columns = narrow && !expanded ? essentialColumns : [selectionColumn, ...COLUMNS]
  return <>
    {narrow && <Button size="sm" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>{expanded ? 'Show essential columns' : 'Show all columns and compare'}</Button>}
    <DataTable
      caption="Saved results in the review queue"
      columns={columns}
      rows={rows}
      loading={loading}
      sort={sort}
      onSortChange={onSortChange}
      onRowClick={onOpen}
      onRowShortcut={onRowShortcut}
      emptyTitle={emptyTitle}
      emptyMessage={emptyMessage}
      emptyAction={emptyAction}
    />
  </>
}
