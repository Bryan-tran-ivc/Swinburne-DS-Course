/**
 * UsersPanel.jsx - the team's accounts, for administrators (part of the account page).
 *
 * A table of every account with the actions an administrator needs, and a form to add one.
 * Each action is one request; the table reloads afterwards so it always shows the server's
 * state. The administrator's own row has no role or deactivate button, because the server
 * would refuse it.
 */
import { useState } from 'react'
import { createUser, listUsers, updateUser } from '../../api/auth.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import Button from '../../components/Button.jsx'
import DataTable from '../../components/DataTable.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import Modal from '../../components/Modal.jsx'
import Panel from '../../components/Panel.jsx'
import Select from '../../components/Select.jsx'
import TextField from '../../components/TextField.jsx'
import { useToast } from '../../components/Toast.jsx'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'
import { useAsync } from '../../hooks/useAsync.js'
import { formatDateTime } from '../../lib/format.js'
import { fieldErrors } from './fieldErrors.js'

const ROLE_OPTIONS = [
  { value: 'analyst', label: 'Analyst' },
  { value: 'admin', label: 'Administrator' },
]
const EMPTY_NEW = { username: '', display_name: '', password: '', role: 'analyst' }

/**
 * Form for a new account.
 * @param {{onCreated: () => void}} props
 * @returns {JSX.Element}
 */
function NewUserForm({ onCreated }) {
  const toast = useToast()
  const [draft, setDraft] = useState(EMPTY_NEW)
  const [saving, setSaving] = useState(false)
  const [errors, setErrors] = useState({ byField: {}, message: null })
  const set = (key) => (value) => setDraft((current) => ({ ...current, [key]: value }))

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setErrors({ byField: {}, message: null })
    try {
      const user = await createUser(draft)
      setDraft(EMPTY_NEW)
      toast.success(`Account “${user.username}” created.`)
      onCreated()
    } catch (error) {
      setErrors(fieldErrors(error))
    }
    setSaving(false)
  }

  return (
    <form className="account-new" onSubmit={handleSubmit} noValidate>
      <h3 className="account-new__title">Add an account</h3>
      <div className="account-new__fields">
        <TextField
          id="new-username"
          label="Username"
          value={draft.username}
          onChange={set('username')}
          help="3 to 40 letters, digits, dots, dashes or underscores."
          autoComplete="off"
          error={errors.byField.username}
          required
        />
        <TextField
          id="new-display-name"
          label="Name shown in the app"
          value={draft.display_name}
          onChange={set('display_name')}
          error={errors.byField.display_name}
          required
        />
        <TextField
          id="new-user-password"
          label="First password"
          type="password"
          value={draft.password}
          onChange={set('password')}
          help="15 to 128 characters, not a common password and without their name. Tell the person, and ask them to change it."
          autoComplete="new-password"
          error={errors.byField.password}
          required
        />
        <Select id="new-role" label="Role" value={draft.role} onChange={set('role')} options={ROLE_OPTIONS} />
      </div>
      {errors.message && (
        <p className="field__message field__message--error" role="alert">
          <Icon name="error" size={16} />
          <span>{errors.message}</span>
        </p>
      )}
      <div className="row">
        <Button type="submit" variant="primary" loading={saving} disabled={!draft.username || !draft.display_name || !draft.password}>
          Add account
        </Button>
      </div>
    </form>
  )
}

/**
 * Dialog to set another account's password.
 * @param {{user: object|null, onClose: () => void}} props
 * @returns {JSX.Element|null}
 */
function PasswordDialog({ user, onClose }) {
  const toast = useToast()
  const [password, setPassword] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  function close() {
    setPassword('')
    setError(null)
    onClose()
  }

  async function handleSave() {
    setSaving(true)
    setError(null)
    try {
      await updateUser(user.id, { password })
      toast.success(`New password set for “${user.username}”. They have been signed out everywhere.`)
      setSaving(false)
      close()
    } catch (failure) {
      const { byField, message } = fieldErrors(failure)
      setError(byField.password || message)
      setSaving(false)
    }
  }

  return (
    <Modal
      open={Boolean(user)}
      onClose={close}
      title={user ? `Set a new password for ${user.display_name}` : ''}
      size="sm"
      footer={
        <>
          <Button onClick={close}>Cancel</Button>
          <Button variant="primary" loading={saving} disabled={!password} onClick={handleSave}>
            Set password
          </Button>
        </>
      }
    >
      <TextField
        id="reset-password"
        label="New password"
        type="password"
        value={password}
        onChange={setPassword}
        autoComplete="new-password"
        help="15 to 128 characters. Every browser where they are signed in will be signed out."
        error={error}
      />
    </Modal>
  )
}

/**
 * @returns {JSX.Element}
 */
export default function UsersPanel() {
  const { user: me, updateUser: replaceMe } = useAuth()
  const toast = useToast()
  const { data: users, error, loading, reload } = useAsync(({ signal }) => listUsers({ signal }), [])
  const narrow = useNarrowScreen(680)
  const [busyId, setBusyId] = useState(null)
  const [passwordFor, setPasswordFor] = useState(null)

  async function change(user, changes, done) {
    setBusyId(user.id)
    try {
      const saved = await updateUser(user.id, changes)
      if (saved.id === me.id) replaceMe(saved)
      toast.success(done)
      reload()
    } catch (failure) {
      toast.error(failure.message)
    }
    setBusyId(null)
  }

  function accountActions(u) {
    return (
      <div className="row account-actions">
        <Button size="sm" onClick={() => setPasswordFor(u)} disabled={busyId === u.id}>
          Set password
        </Button>
        {u.id !== me.id && (
          <>
            <Button
              size="sm"
              loading={busyId === u.id}
              onClick={() =>
                change(u, { role: u.role === 'admin' ? 'analyst' : 'admin' }, `“${u.username}” is now ${u.role === 'admin' ? 'an analyst' : 'an administrator'}.`)
              }
            >
              {u.role === 'admin' ? 'Make analyst' : 'Make administrator'}
            </Button>
            <Button
              size="sm"
              variant={u.active ? 'danger' : 'secondary'}
              disabled={busyId === u.id}
              onClick={() => change(u, { active: !u.active }, `“${u.username}” is ${u.active ? 'deactivated and signed out' : 'active again'}.`)}
            >
              {u.active ? 'Deactivate' : 'Reactivate'}
            </Button>
          </>
        )}
      </div>
    )
  }

  const compactColumns = [{
    key: 'account', header: 'Account',
    render: u => (
      <details className="account-record">
        <summary>
          <span><strong>{u.display_name}{u.id === me.id && ' (you)'}</strong>
            <small>{u.role === 'admin' ? 'Administrator' : 'Analyst'} · {u.active ? 'Active' : 'Deactivated'}</small></span>
          <Icon name="chevronDown" size={16} />
        </summary>
        <dl><div><dt>Username</dt><dd>{u.username}</dd></div><div><dt>Created</dt><dd>{formatDateTime(u.created_at)}</dd></div></dl>
        {accountActions(u)}
      </details>
    ),
  }]

  const columns = [
    {
      key: 'display_name',
      header: 'Name',
      render: (u) => (
        <span>
          <strong>{u.display_name}</strong>
          <span className="muted"> · {u.username}</span>
          {u.id === me.id && <span className="muted"> (you)</span>}
        </span>
      ),
    },
    { key: 'role', header: 'Role', render: (u) => (u.role === 'admin' ? 'Administrator' : 'Analyst') },
    {
      key: 'active',
      header: 'Status',
      render: (u) => (u.active ? 'Active' : <span className="muted">Deactivated</span>),
    },
    { key: 'created_at', header: 'Created', render: (u) => formatDateTime(u.created_at) },
    { key: 'actions', header: 'Actions', render: accountActions },
  ]

  return (
    <Panel title="Team accounts" subtitle="Accounts are never deleted, so the names on saved results keep their meaning. Deactivate an account instead.">
      <div className="stack">
        {error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : (
          <DataTable caption="Team accounts" columns={narrow ? compactColumns : columns} rows={users || []} loading={loading && !users} emptyTitle="No accounts yet" />
        )}
        <NewUserForm onCreated={reload} />
      </div>
      <PasswordDialog user={passwordFor} onClose={() => setPasswordFor(null)} />
    </Panel>
  )
}
