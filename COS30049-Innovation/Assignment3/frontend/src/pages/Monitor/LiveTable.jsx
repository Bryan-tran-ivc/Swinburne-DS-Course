/**
 * LiveTable.jsx - the latest scored payments, newest first.
 *
 * Reading comfort: a table that keeps pushing rows down is hard to read or click. So while
 * the pointer is over the table or focus is inside it, the table is HELD: it keeps showing
 * the rows it had, and says how many new payments are waiting. Moving away releases it.
 * Rows never take keyboard focus by themselves. The table is not a live region, because
 * announcing every row would drown a screen-reader user; state changes are announced
 * elsewhere.
 *
 * The known outcome column is labelled as demonstration data: it comes from the replayed
 * dataset and is not something the model or a bank would know at scoring time.
 */
import { memo, useState } from 'react'
import { Link } from 'react-router-dom'
import EmptyState from '../../components/EmptyState.jsx'
import Panel from '../../components/Panel.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import { formatMoney, formatRatio, formatScore } from '../../lib/format.js'
import { formatClock } from '../../lib/time.js'
import { MAX_ROWS } from './monitorState.js'

/** Words for the known outcome. */
const OUTCOME_WORDS = { fraud: 'Fraud', legit: 'Legitimate' }

/** Column headings. Kept in one list so the header and the rows cannot drift apart. */
const HEADINGS = ['Time', 'Amount', 'Risk level', 'Score against threshold', 'Known outcome (demonstration data)', 'Result']

/**
 * One table row. It is wrapped in `memo`, so a row that has already been drawn is NOT
 * rendered again when new payments arrive: only the new rows cost anything. This is why the
 * live table does not use the shared DataTable: with 100 rows and several arrivals a
 * second, redrawing every row each time would make the page stutter.
 * @param {object} props
 * @param {object} props.row - a Prediction
 * @param {string|null} props.currency
 * @returns {JSX.Element}
 */
const LiveRow = memo(function LiveRow({ row, currency }) {
  return (
    <tr>
      <td>{formatClock(row.created_at)}</td>
      <td className="table__right num">
        {row.inputs && typeof row.inputs.amount === 'number' ? formatMoney(row.inputs.amount, currency) : '—'}
      </td>
      <td>
        <RiskBadge level={row.risk_level} />
      </td>
      <td className="table__right num">
        {formatScore(row.score, row.score_kind)} <span className="muted">of {formatScore(row.threshold, row.score_kind)}</span>
        <span className="table-sub">{formatRatio(row.score_ratio)} the threshold</span>
      </td>
      <td>{OUTCOME_WORDS[row.actual_label] || '—'}</td>
      <td>
        <Link to={`/predictions/${row.id}`} target="_blank" rel="noopener noreferrer">
          Open {row.id}
          <span className="visually-hidden"> in a new tab</span>
        </Link>
      </td>
    </tr>
  )
})

/**
 * @param {object} props
 * @param {object[]} props.rows - newest first, at most 100
 * @param {string|null} props.currency - dataset currency code, or null
 * @param {string} props.status - session status, for the empty message
 * @returns {JSX.Element}
 */
export default function LiveTable({ rows, currency, status }) {
  const [held, setHeld] = useState(null) // the rows frozen while the reader is on the table
  const shown = held || rows
  // Rows that arrived since the table was held (ids are unique and ascending in time).
  const waiting = held ? rows.filter((row) => row.id > (held[0] ? held[0].id : -1)).length : 0

  return (
    <Panel
      title="Latest payments"
      subtitle={`The newest ${MAX_ROWS} payments, newest first. Point at the table or tab into it to hold it still while you read.`}
    >
      <div
        className="live-table"
        onMouseEnter={() => setHeld((current) => current || rows)}
        onMouseLeave={() => setHeld(null)}
        onFocus={() => setHeld((current) => current || rows)}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setHeld(null)
        }}
      >
        {held && (
          <p className="live-table__held" role="note">
            Table held while you read.{' '}
            {waiting > 0 ? `${waiting} newer payment${waiting === 1 ? '' : 's'} waiting.` : 'Nothing new yet.'}
          </p>
        )}
        <div className="live-table__scroll">
          {shown.length === 0 ? (
            <EmptyState
              title="No payments yet"
              message={
                status === 'idle'
                  ? 'Press Start to replay payments through the model.'
                  : 'Waiting for the first payment. The first one after choosing a portfolio can take a few seconds while the model loads.'
              }
            />
          ) : (
            <div className="table-scroll">
              <table className="table">
                <caption className="visually-hidden">Latest scored payments, newest first</caption>
                <thead>
                  <tr>
                    {HEADINGS.map((heading, index) => (
                      <th key={heading} scope="col" className={index === 1 || index === 3 ? 'table__right' : undefined}>
                        {heading}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {shown.map((row) => (
                    <LiveRow key={row.id} row={row} currency={currency} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </Panel>
  )
}
