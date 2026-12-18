/**
 * ReviewPanel.jsx - the analyst's decision on a result: a status and a short note.
 *
 * The panel keeps a DRAFT (status and note being edited) separate from the SAVED review
 * it receives as a prop. "Save review" is enabled only when they differ. The parent does
 * the saving (optimistic update with rollback), so this component only reports the
 * outcome: `onSave` resolves to null on success or to a message to show here.
 *
 * The status buttons are toggle buttons (`aria-pressed`) in a labelled group, so keyboard
 * and screen-reader users hear which decision is selected.
 */
import { useState } from 'react'
import { useAuth } from '../auth/AuthContext.jsx'
import Button from './Button.jsx'
import Icon from './Icon.jsx'
import Panel from './Panel.jsx'
import TextField from './TextField.jsx'
import { REVIEW_STATUS_LABELS } from '../lib/describe.js'
import { formatDateTime } from '../lib/format.js'
import './ReviewPanel.css'

/** Maximum note length enforced by the API. */
const NOTE_LIMIT = 500

/** The decision buttons: status value and the action wording. */
const STATUS_ACTIONS = [
  { status: 'confirmed_fraud', label: 'Confirm fraud' },
  { status: 'cleared', label: 'Clear' },
  { status: 'escalated', label: 'Escalate' },
  { status: 'new', label: 'Back to new' },
]

/**
 * @param {object} props
 * @param {{status: string, note: string, reviewed_at: string|null, reviewed_by?: string|null}} props.review - the saved review
 * @param {(draft: {status: string, note: string}) => Promise<string|null>} props.onSave - resolves to an error message, or null when saved
 * @param {() => void} props.onDelete - open the delete confirmation (the button is shown to administrators only)
 * @returns {JSX.Element}
 */
export default function ReviewPanel({ review, onSave, onDelete, initialStatus }) {
  const { user } = useAuth()
  const canDelete = user && user.role === 'admin'   // the server refuses deletes from analysts too
  const [status, setStatus] = useState(initialStatus || review.status)
  const [note, setNote] = useState(review.note || '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  const changed = status !== review.status || note !== (review.note || '')

  async function handleSave(event) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    const message = await onSave({ status, note })
    setError(message)
    setSaving(false)
  }

  return (
    <Panel title="Your decision" subtitle="The model only suggests. What you record here is what counts.">
      <form className="stack" onSubmit={handleSave}>
        <p className="review-current">
          Current decision: <strong>{REVIEW_STATUS_LABELS[review.status] || review.status}</strong>
          {review.reviewed_at && (
            <span className="muted">
              {' '}
              · saved {formatDateTime(review.reviewed_at)}
              {review.reviewed_by && ` by ${review.reviewed_by}`}
            </span>
          )}
        </p>

        <div role="group" aria-label="Decision" className="status-buttons">
          {STATUS_ACTIONS.map((action) => (
            <Button
              key={action.status}
              variant={status === action.status ? 'primary' : 'secondary'}
              aria-pressed={status === action.status}
              icon={status === action.status ? 'check' : undefined}
              onClick={() => setStatus(action.status)}
            >
              {action.label}
            </Button>
          ))}
        </div>

        <TextField
          id="review-note"
          label="Note (optional)"
          multiline
          rows={4}
          maxLength={NOTE_LIMIT}
          value={note}
          onChange={setNote}
          help="For example who you spoke to, or why you escalated."
        />

        {error && (
          <p className="field__message field__message--error" role="alert">
            <Icon name="error" size={16} />
            <span>{error}</span>
          </p>
        )}

        <div className="row">
          <Button type="submit" variant="primary" loading={saving} disabled={!changed}>
            Save review
          </Button>
          {canDelete && (
            <Button variant="danger" icon="close" onClick={onDelete}>
              Delete result
            </Button>
          )}
        </div>
      </form>
    </Panel>
  )
}
