/**
 * AuditPanel.jsx - the security log, for administrators (part of the account page).
 *
 * Shows the latest sign-ins, failed and blocked sign-ins, sign-outs, password and account
 * changes, refused admin actions and deleted results: who, what, when and from which
 * address. Read-only: the application never edits or deletes log entries.
 */
import { listAudit } from '../../api/auth.js'
import Button from '../../components/Button.jsx'
import DataTable from '../../components/DataTable.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Panel from '../../components/Panel.jsx'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'
import Icon from '../../components/Icon.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { formatDateTime } from '../../lib/format.js'

/** Plain words for each event code. */
const EVENT_LABELS = {
  sign_in: 'Signed in',
  sign_in_failed: 'Failed sign-in',
  sign_in_blocked: 'Sign-in blocked (too many failures)',
  sign_out: 'Signed out',
  password_changed: 'Changed own password',
  password_change_failed: 'Wrong current password',
  user_created: 'Account created',
  user_updated: 'Account changed',
  forbidden: 'Refused: administrators only',
  prediction_deleted: 'Result deleted',
}

/** Events worth drawing attention to. */
const WARNING_EVENTS = new Set(['sign_in_failed', 'sign_in_blocked', 'password_change_failed', 'forbidden'])

const COLUMNS = [
  { key: 'at', header: 'When', render: (e) => formatDateTime(e.at) },
  {
    key: 'event',
    header: 'Event',
    render: (e) => (WARNING_EVENTS.has(e.event) ? <strong>{EVENT_LABELS[e.event] || e.event}</strong> : EVENT_LABELS[e.event] || e.event),
  },
  { key: 'actor', header: 'By', render: (e) => e.actor || <span className="muted">unknown</span> },
  { key: 'target', header: 'About', render: (e) => e.target || '' },
  { key: 'details', header: 'Details', render: (e) => e.details || '' },
  { key: 'address', header: 'Address', render: (e) => e.address || '' },
]

const COMPACT_COLUMNS = [{
  key: 'event', header: 'Event',
  render: e => (
    <details className="account-record">
      <summary>
        <span><strong>{EVENT_LABELS[e.event] || e.event}</strong>
          <small>{e.actor || 'Unknown user'} · {formatDateTime(e.at)}</small></span>
        <Icon name="chevronDown" size={16} />
      </summary>
      <dl>
        <div><dt>About</dt><dd>{e.target || '—'}</dd></div>
        <div><dt>Details</dt><dd>{e.details || '—'}</dd></div>
        <div><dt>Address</dt><dd>{e.address || '—'}</dd></div>
      </dl>
    </details>
  ),
}]

/**
 * @returns {JSX.Element}
 */
export default function AuditPanel() {
  const narrow = useNarrowScreen(680)
  const { data, error, loading, reload } = useAsync(({ signal }) => listAudit({ limit: 100, signal }), [])
  return (
    <Panel
      title="Security log"
      subtitle="The latest 100 security events, newest first. Passwords are never recorded."
      actions={
        <Button size="sm" icon="refresh" onClick={reload}>
          Refresh
        </Button>
      }
    >
      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : (
        <DataTable caption="Security log" columns={narrow ? COMPACT_COLUMNS : COLUMNS} rows={data || []} loading={loading && !data} emptyTitle="Nothing logged yet" />
      )}
    </Panel>
  )
}
