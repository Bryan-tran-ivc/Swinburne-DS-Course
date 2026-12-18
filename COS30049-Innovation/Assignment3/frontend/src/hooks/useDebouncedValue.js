/**
 * useDebouncedValue.js - a copy of a value that follows it after a quiet period.
 *
 * Used so that dragging a slider or typing in a search box does not send one request per
 * step: the request is made once the value has stopped changing for `delayMs`.
 */
import { useEffect, useState } from 'react'

/**
 * @template T
 * @param {T} value - the fast-changing value
 * @param {number} [delayMs=300] - how long it must stay unchanged
 * @returns {T} the value as it was `delayMs` ago
 */
export function useDebouncedValue(value, delayMs = 300) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(timer)
  }, [value, delayMs])
  return debounced
}
