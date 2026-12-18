/**
 * Toast.jsx - short pop-up messages ("Review saved") with a provider and a hook.
 *
 * Wrap the app once in <ToastProvider>, then in any component:
 *
 *   const toast = useToast()
 *   toast.success('Review saved')
 *   toast.error('Could not save the review')
 *
 * Why a live region: messages are placed in a container with role="status" /
 * aria-live="polite", so screen readers announce them without moving focus. Errors
 * stay a little longer than other messages, and every toast has a close button so it
 * can be dismissed by keyboard.
 */
import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'
import Icon from './Icon.jsx'

const ToastContext = createContext(null)

/** How long each tone stays on screen, in milliseconds. */
const DURATIONS = { info: 4000, success: 4000, error: 8000 }

/** Icon for each tone (shape differs, so tone is not colour alone). */
const TONE_ICONS = { info: 'info', success: 'check', error: 'error' }

/**
 * Provides the toast functions to the whole app and renders the toast stack.
 * @param {object} props
 * @param {import('react').ReactNode} props.children
 * @returns {JSX.Element}
 */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const nextId = useRef(1)

  const dismiss = useCallback((id) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const show = useCallback(
    (message, tone = 'info', action = null) => {
      const id = nextId.current++
      setToasts((current) => [...current, { id, message, tone, action }])
      if (!action) window.setTimeout(() => dismiss(id), DURATIONS[tone] || DURATIONS.info)
      return id
    },
    [dismiss],
  )

  // useMemo keeps the object identical between renders so consumers do not re-render needlessly.
  const api = useMemo(
    () => ({
      show,
      info: (message) => show(message, 'info'),
      success: (message) => show(message, 'success'),
      error: (message) => show(message, 'error'),
      dismiss,
    }),
    [show, dismiss],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map((toast) => (
          <div key={toast.id} className={`toast toast--${toast.tone}`}>
            <Icon name={TONE_ICONS[toast.tone] || 'info'} />
            <p className="toast__message">{toast.message}</p>
            {toast.action && <button className="btn btn--secondary btn--sm" onClick={async () => {
              dismiss(toast.id)
              try { await toast.action() } catch (err) { show(err.message || 'The action could not be completed.', 'error') }
            }}>Undo</button>}
            <button type="button" className="icon-button" onClick={() => dismiss(toast.id)} aria-label="Dismiss message">
              <Icon name="close" size={16} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

/**
 * Get the toast functions: show(message, tone), info, success, error, dismiss(id).
 * Must be used inside <ToastProvider>.
 * @returns {{show: (message: string, tone?: 'info'|'success'|'error') => number,
 *            info: (message: string) => number, success: (message: string) => number,
 *            error: (message: string) => number, dismiss: (id: number) => void}}
 */
export function useToast() {
  const context = useContext(ToastContext)
  if (!context) throw new Error('useToast must be used inside <ToastProvider>.')
  return context
}
