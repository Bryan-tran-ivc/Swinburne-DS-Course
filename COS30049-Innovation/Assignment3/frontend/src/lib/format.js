/**
 * format.js - small helpers that turn numbers and dates into display text.
 *
 * All helpers accept null/undefined and return an em dash, so a table cell never
 * shows "NaN" or "undefined" while data is missing.
 */

const DASH = '—'

// Fixed reference for Xente display estimates, in Ugandan shillings per US dollar.
export const UGX_USD_REFERENCE = {
  shillingsPerDollar: 3736.82,
  period: 'FY 2018/19',
  source: 'https://finance.go.ug/sites/default/files/2023-02/Background%20to%20the%20Budget%20FY%202022-23.pdf#page=254',
}

export function ugxToUsd(shillings) {
  return shillings / UGX_USD_REFERENCE.shillingsPerDollar
}

const dollars = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const subCentDollars = new Intl.NumberFormat('en-US', { maximumSignificantDigits: 2 })

export function formatUgxAsUsd(shillings) {
  if (!Number.isFinite(shillings)) return DASH
  const amount = ugxToUsd(shillings)
  const formatter = amount !== 0 && Math.abs(amount) < 0.01 ? subCentDollars : dollars
  return (amount < 0 ? '≈ −US$' : '≈ US$') + formatter.format(Math.abs(amount))
}

/**
 * A model score or threshold, written for people.
 *
 * A probability score (between 0 and 1) is shown as a percentage with two decimals:
 * 0.9263 -> "92.63%", and a tiny score such as 6.032e-36 -> "0.00%". Other kinds of score
 * (a KMeans distance, an Isolation Forest anomaly score) are not shares of anything, so
 * they stay plain numbers. Scientific notation ("6.03e-36") is never shown.
 * The back end writes its explanation sentences with the same rule (explanation.format_score).
 * @param {number|null|undefined} value
 * @param {string} [kind] - the model's score_kind: 'probability', 'distance' or 'anomaly'
 * @returns {string}
 */
export function formatScore(value, kind) {
  if (value == null || !Number.isFinite(value)) return DASH
  if (kind === 'probability') return `${(value * 100).toFixed(2)}%`
  const abs = Math.abs(value)
  if (abs >= 100) return value.toFixed(1)
  if (abs !== 0 && abs < 0.001) return value.toFixed(6)
  return value.toFixed(3)
}

/**
 * A change in a score ("raised the score by ..."). For a probability the change is in
 * percentage points, written "12.50 points", so it is not mistaken for a relative change.
 * @param {number} size - the absolute size of the change
 * @param {string} [kind] - the model's score_kind
 * @returns {string}
 */
export function formatScoreChange(size, kind) {
  if (size == null || !Number.isFinite(size)) return DASH
  if (kind === 'probability') return `${(size * 100).toFixed(2)} points`
  return formatScore(size, kind)
}

/**
 * How many times the alert threshold a score is: "1.59×". Two decimals, no scientific notation.
 * @param {number|null|undefined} value - score divided by threshold
 * @returns {string}
 */
export function formatRatio(value) {
  if (value == null || !Number.isFinite(value)) return DASH
  return `${value.toFixed(Math.abs(value) >= 10 ? 1 : 2)}×`
}

/**
 * Format a fraction (0..1) as a percentage.
 * @param {number|null|undefined} value
 * @param {number} [digits=1]
 * @returns {string}
 */
export function formatPercent(value, digits = 1) {
  if (value == null || !Number.isFinite(value)) return DASH
  return `${(value * 100).toFixed(digits)}%`
}

/**
 * Format an integer or decimal with thousands separators.
 * @param {number|null|undefined} value
 * @param {number} [maximumFractionDigits=0]
 * @returns {string}
 */
export function formatNumber(value, maximumFractionDigits = 0) {
  if (value == null || !Number.isFinite(value)) return DASH
  return value.toLocaleString('en-AU', { maximumFractionDigits })
}

/**
 * Show a USD estimate first for UGX amounts, followed by the recorded amount.
 * @param {number|null|undefined} value
 * @param {string} [currency]
 * @returns {string}
 */
export function formatMoney(value, currency) {
  if (value == null || !Number.isFinite(value)) return DASH
  if (currency === 'UGX') return formatUgxAsUsd(value) + ' (' + formatNumber(value, 4) + ' UGX)'
  const text = value.toLocaleString('en-AU', { maximumFractionDigits: 2 })
  return currency ? `${currency} ${text}` : text
}

/**
 * Format an ISO timestamp in the viewer's local time.
 * @param {string|null|undefined} iso - e.g. "2026-11-12T08:15:30Z"
 * @returns {string}
 */
export function formatDateTime(iso) {
  if (!iso) return DASH
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return DASH
  return date.toLocaleString('en-AU', { dateStyle: 'medium', timeStyle: 'short' })
}
