/**
 * useKeepPrevious.js - remember the last non-empty value of something that is
 * temporarily empty while it reloads.
 *
 * `useAsync` returns `data: null` while a new request runs. For a refresh that would blank
 * the whole page every few seconds. This hook returns the previous data until the new
 * data arrives, so the page can show "Updating..." instead of flashing skeletons.
 */
import { useState } from 'react'

/**
 * @template T
 * @param {T|null|undefined} value - the live value (null while loading)
 * @returns {T|null} the live value, or the last one seen while it is null
 */
export function useKeepPrevious(value) {
  const [kept, setKept] = useState(null)
  // Updating state while rendering is allowed when it is guarded like this: React
  // re-renders at once with the new state, before painting.
  if (value != null && value !== kept) setKept(value)
  return value != null ? value : kept
}
