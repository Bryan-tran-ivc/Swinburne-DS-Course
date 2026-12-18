/**
 * Modal.jsx - a centred dialog that blocks the page behind it.
 *
 * Accessibility comes from the shared `useDialog` hook: focus moves in, Tab is trapped,
 * Escape closes, and focus returns to the opener. The dialog is labelled by its title
 * and marked `aria-modal`. It is rendered in a portal on <body> so no parent's
 * overflow or z-index can clip it.
 */
import { useId } from 'react'
import { createPortal } from 'react-dom'
import { useDialog } from '../hooks/useDialog.js'
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {boolean} props.open - whether the modal is showing
 * @param {() => void} props.onClose - called on Escape, backdrop click or the close button
 * @param {string} props.title - dialog heading (also its accessible name)
 * @param {import('react').ReactNode} props.children - dialog body
 * @param {import('react').ReactNode} [props.footer] - buttons shown at the bottom
 * @param {'sm'|'md'|'lg'} [props.size='md'] - dialog width
 * @returns {JSX.Element|null}
 */
export default function Modal({ open, onClose, title, children, footer, size = 'md' }) {
  const titleId = useId()
  const dialogRef = useDialog(open, onClose)
  if (!open) return null

  return createPortal(
    <div
      className="overlay"
      onMouseDown={(event) => {
        // Only a click on the dark backdrop itself closes; clicks inside the dialog do not.
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div
        className={`dialog dialog--${size}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        ref={dialogRef}
      >
        <header className="dialog__header">
          <h2 id={titleId} className="dialog__title">
            {title}
          </h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close dialog">
            <Icon name="close" />
          </button>
        </header>
        <div className="dialog__body">{children}</div>
        {footer && <footer className="dialog__footer">{footer}</footer>}
      </div>
    </div>,
    document.body,
  )
}
