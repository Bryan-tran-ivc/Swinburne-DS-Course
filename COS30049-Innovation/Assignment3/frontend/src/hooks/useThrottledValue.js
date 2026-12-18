/**
 * useThrottledValue.js - a copy of a fast-changing value that updates at most once per
 * period.
 *
 * Used by the live charts: Plotly redraws the whole figure when its data changes, which is
 * far more expensive than updating a table row. The table can follow every flush from the
 * stream, while the charts redraw once a second, which still looks live.
 */
import { useEffect, useRef, useState } from 'react'

/**
 * @template T
 * @param {T} value - the fast-changing value
 * @param {number} periodMs - the shortest time between updates of the returned value
 * @returns {T} the value as of the last tick
 */
export function useThrottledValue(value, periodMs) {
  const [shown, setShown] = useState(value)
  // The newest value is kept in a ref so the timer never needs restarting.
  const latest = useRef(value)
  useEffect(() => {
    latest.current = value
  })
  useEffect(() => {
    const timer = window.setInterval(() => setShown(latest.current), periodMs)
    return () => window.clearInterval(timer)
  }, [periodMs])
  return shown
}
