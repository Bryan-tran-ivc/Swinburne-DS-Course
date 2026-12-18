/**
 * useDelayedFlag.js - becomes true only if something stays active for a while.
 *
 * Used for "this is taking longer than usual" hints: the first request for a dataset
 * loads its models on the server and takes a couple of seconds, but a normal request
 * finishes in well under a second and should not flash a message.
 */
import { useEffect, useState } from 'react'

/**
 * @param {boolean} active - true while the slow thing (a request) is running
 * @param {number} [delayMs=1000] - how long to wait before the flag turns on
 * @returns {boolean} true once `active` has lasted `delayMs`
 */
export function useDelayedFlag(active, delayMs = 1000) {
  const [late, setLate] = useState(false)
  useEffect(() => {
    if (!active) return undefined
    const timer = window.setTimeout(() => setLate(true), delayMs)
    return () => {
      window.clearTimeout(timer)
      setLate(false) // reset for the next time something becomes active
    }
  }, [active, delayMs])
  return active && late
}
