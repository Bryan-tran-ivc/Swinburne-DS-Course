/**
 * Drawer.jsx - a panel for detail views and mobile navigation. It opens from the
 * right by default, or from the left for the workspace navigation.
 *
 * It shares all dialog behaviour (focus trap, Escape, focus return) with Modal through
 * the `useDialog` hook; only the look differs.
 */
import { useId } from 'react'
import { createPortal } from 'react-dom'
import { useDialog } from '../hooks/useDialog.js'
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {boolean} props.open - whether the drawer is showing
 * @param {() => void} props.onClose - called on Escape, backdrop click or the close button
 * @param {'left'|'right'} [props.side] - edge the drawer opens from
 * @param {string} props.title - heading (also the accessible name)
 * @param {import('react').ReactNode} props.children - drawer body
 * @param {import('react').ReactNode} [props.footer] - buttons shown at the bottom
 * @returns {JSX.Element|null}
 */
export default function Drawer({ open, onClose, title, children, footer, side = 'right' }) {
  const titleId = useId()
  const dialogRef = useDialog(open, onClose)
  if (!open) return null

  return createPortal(
    <div
      className={`overlay overlay--${side}`}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} ref={dialogRef}>
        <header className="dialog__header">
          <h2 id={titleId} className="dialog__title">
            {title}
          </h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close panel">
            <Icon name="close" />
          </button>
        </header>
        <div className="dialog__body">{children}</div>
        {footer && <footer className="dialog__footer">{footer}</footer>}
      </aside>
    </div>,
    document.body,
  )
}
