/**
 * time.js - time helpers shared by the Overview chart, the live monitor and the queue.
 *
 * Two jobs:
 *  1. Show times in the viewer's own clock (the API sends UTC ISO strings ending in "Z").
 *  2. Convert between ISO strings and the text Plotly uses on a date axis. Plotly has no
 *     time zone: it prints and returns "YYYY-MM-DD HH:MM:SS" wall-clock text. We feed it
 *     LOCAL wall-clock text so the axis matches every other time on screen, and turn the
 *     text it returns after a zoom back into a real instant before asking the server.
 */

/**
 * Pad a number to two digits.
 * @param {number} n
 * @returns {string}
 */
function two(n) {
  return String(n).padStart(2, '0')
}

/**
 * Clock time with seconds in the viewer's time zone, for example "14:03:27".
 * @param {string|null|undefined} iso - ISO timestamp
 * @returns {string}
 */
export function formatClock(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return `${two(date.getHours())}:${two(date.getMinutes())}:${two(date.getSeconds())}`
}

/**
 * ISO timestamp to the local wall-clock text a Plotly date axis expects.
 * @param {string} iso - e.g. "2026-11-10T03:10:00Z"
 * @returns {string} e.g. "2026-11-10 13:10:00" (in a UTC+10 time zone)
 */
export function isoToPlotly(iso) {
  const date = new Date(iso)
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())} ${two(date.getHours())}:${two(date.getMinutes())}:${two(date.getSeconds())}`
}

/**
 * The text Plotly returns after a zoom, back to an ISO instant (UTC) for the API.
 * @param {string} text - e.g. "2026-11-10 13:10:22.4567" in local wall-clock time
 * @returns {string|null} ISO string without milliseconds, or null if it cannot be read
 */
export function plotlyToIso(text) {
  const date = new Date(String(text).replace(' ', 'T')) // no zone in the text, so it is read as local time
  if (Number.isNaN(date.getTime())) return null
  return date.toISOString().replace(/\.\d{3}Z$/, 'Z')
}
