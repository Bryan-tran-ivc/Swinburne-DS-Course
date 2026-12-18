/**
 * DeleteDialog.jsx - asks for confirmation before a saved result is deleted.
 *
 * Deleting cannot be undone, so it is never one click. Focus starts in the dialog
 * (Modal does this), Escape cancels, and a failed delete stays open with the reason.
 */
import { useEffect, useRef, useState } from 'react'
import { useToast } from './Toast.jsx'
import Button from './Button.jsx'
import Icon from './Icon.jsx'
import Modal from './Modal.jsx'

/**
 * @param {object} props
 * @param {boolean} props.open
 * @param {number} props.id - id of the result, shown so the analyst knows what goes
 * @param {() => void} props.onCancel
 * @param {() => Promise<string|null>} props.onConfirm - resolves to an error message, or null when deleted
 * @returns {JSX.Element}
 */
export default function DeleteDialog({ open, id, onCancel, onConfirm }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [pending, setPending] = useState(false)
  const timer = useRef(null)
  const messageId = useRef(null)
  const toast = useToast()
  useEffect(() => () => {
    window.clearTimeout(timer.current)
    toast.dismiss(messageId.current)
  }, [toast, open, id])

  function cancel() {
    if (busy) return
    window.clearTimeout(timer.current)
    toast.dismiss(messageId.current)
    setPending(false)
    onCancel()
  }

  function schedule() {
    if (timer.current) window.clearTimeout(timer.current)
    setPending(true)
    messageId.current = toast.show('Deletion pending for result ' + id + '.', 'info', cancel)
    timer.current = window.setTimeout(() => {
      toast.dismiss(messageId.current)
      setPending(false)
      handleConfirm()
    }, 10000)
  }

  async function handleConfirm() {
    setBusy(true)
    setError(null)
    const message = await onConfirm()
    // On success the page navigates away; on failure we stay and explain.
    setError(message)
    setBusy(false)
  }

  return (
    <Modal
      open={open}
      onClose={cancel}
      title={`Delete result ${id}?`}
      size="sm"
      footer={
        <>
          <Button variant="ghost" disabled={busy} onClick={cancel}>
            {pending ? 'Undo deletion' : 'Cancel'}
          </Button>
          <Button variant="danger" loading={busy} disabled={pending} onClick={schedule}>
            Delete result
          </Button>
        </>
      }
    >
      <p>{pending ? 'Deletion is scheduled. Choose Undo deletion within ten seconds to keep this case.' :
        'Delete removes the result, its factors and your review after a ten-second undo period.'}</p>
      {error && (
        <p className="field__message field__message--error" role="alert">
          <Icon name="error" size={16} />
          <span>{error}</span>
        </p>
      )}
    </Modal>
  )
}
