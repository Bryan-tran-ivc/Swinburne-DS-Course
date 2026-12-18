/**
 * useDialog.js - shared behaviour of Modal and Drawer.
 *
 * What an accessible dialog must do, and what this hook does for it:
 *  1. Move keyboard focus into the dialog when it opens.
 *  2. Keep Tab and Shift+Tab inside the dialog (a "focus trap").
 *  3. Close on Escape.
 *  4. Give focus back to the element that opened it when it closes.
 *  5. Stop the page behind from scrolling while it is open.
 *
 * Dialogs can stack (a delete confirmation opened from the queue's detail drawer). Only
 * the newest dialog reacts to the keyboard, otherwise Escape would close both and the lower
 * dialog's focus trap would pull focus out of the upper one.
 */
import { useEffect, useRef } from 'react'

/** CSS selector for everything that can receive keyboard focus. */
const FOCUSABLE =
  'a[href], button, input, select, textarea, summary, [tabindex], [contenteditable=true]'

/** Open dialog containers, oldest first. The last one is the one that owns the keyboard. */
const openDialogs = []
let originalOverflow = ''

function availableControls(container) {
  return Array.from(container.querySelectorAll(FOCUSABLE)).filter(element =>
    !element.matches(':disabled, [tabindex="-1"]') && !element.closest('[inert]') &&
    element.getClientRects().length && getComputedStyle(element).visibility === 'visible')
}

/**
 * Attach dialog behaviour to a container element.
 * @param {boolean} open - whether the dialog is showing
 * @param {() => void} onClose - called when Escape is pressed
 * @returns {import('react').RefObject<HTMLElement|null>} ref to put on the dialog container
 */
export function useDialog(open, onClose) {
  const containerRef = useRef(null)
  // Keep the newest onClose without re-running the effect (and re-stealing focus) each render.
  const onCloseRef = useRef(onClose)
  useEffect(() => {
    onCloseRef.current = onClose
  })

  useEffect(() => {
    if (!open) return undefined
    const container = containerRef.current
    const previouslyFocused = document.activeElement

    // 1. Focus the first control, or the container itself when it has none.
    const controls = container ? availableControls(container) : []
    const first = controls.find(el => el.hasAttribute('data-initial-focus')) || controls[0]
    if (first) first.focus()
    else if (container) container.focus()

    // 5. Lock page scroll.
    if (!openDialogs.length) originalOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    if (container) openDialogs.push(container)

    /** @param {KeyboardEvent} event */
    function handleKeyDown(event) {
      if (openDialogs[openDialogs.length - 1] !== container) return // a newer dialog is on top
      if (event.key === 'Escape') {
        event.stopPropagation()
        onCloseRef.current()
        return
      }
      if (event.key !== 'Tab' || !container) return
      // 2. Trap focus: wrap from last to first and from first to last.
      const items = availableControls(container)
      if (items.length === 0) {
        event.preventDefault()
        return
      }
      const firstItem = items[0]
      const lastItem = items[items.length - 1]
      if (event.shiftKey && (document.activeElement === firstItem || document.activeElement === container)) {
        event.preventDefault()
        lastItem.focus()
      } else if (!event.shiftKey && document.activeElement === lastItem) {
        event.preventDefault()
        firstItem.focus()
      } else if (!container.contains(document.activeElement)) {
        event.preventDefault()
        firstItem.focus()
      }
    }
    document.addEventListener('keydown', handleKeyDown)

    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      const position = openDialogs.indexOf(container)
      if (position >= 0) openDialogs.splice(position, 1)
      if (!openDialogs.length) document.body.style.overflow = originalOverflow
      // 4. Return focus to whatever opened the dialog.
      if (previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected &&
          (document.activeElement === document.body || container?.contains(document.activeElement))) {
        previouslyFocused.focus({ preventScroll: true })
      }
    }
  }, [open])

  return containerRef
}
