/**
 * useAutoRefresh.js - call a function every few seconds, but only while the browser tab
 * is visible.
 *
 * Why pause when hidden: a dashboard in a background tab would keep asking the server for
 * numbers nobody sees. When the tab becomes visible again the function is called once
 * straight away so the page is not stale.
 */
import { useEffect, useRef } from 'react'

/**
 * @param {() => void} callback - what to run (for example a reload)
 * @param {boolean} enabled - switch the timer on or off
 * @param {number} [intervalMs=10000] - time between calls
 */
export function useAutoRefresh(callback, enabled, intervalMs = 10000) {
  // Keep the newest callback without restarting the timer on every render.
  const callbackRef = useRef(callback)
  useEffect(() => {
    callbackRef.current = callback
  })

  useEffect(() => {
    if (!enabled) return undefined
    const tick = () => {
      if (!document.hidden) callbackRef.current()
    }
    const timer = window.setInterval(tick, intervalMs)
    const onVisible = () => {
      if (!document.hidden) callbackRef.current()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [enabled, intervalMs])
}
