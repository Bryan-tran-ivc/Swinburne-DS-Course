/**
 * thresholdMath.js - small pure helpers for the Threshold explorer: finding the nearest
 * point on the curve, formatting a threshold, and writing the plain-English summary.
 *
 * Pure functions (no React, no network) so the wording rules can be read and checked on
 * their own. Wording rule: an alert means "review", not "fraud".
 */
import { formatScore } from '../../lib/format.js'

/**
 * Index of the value in an ascending array that is closest to `target` (binary search).
 * The slider moves over curve points, so this maps any threshold to a slider position.
 * @param {number[]} sorted - ascending numbers
 * @param {number} target
 * @returns {number} index into `sorted` (0 for an empty array)
 */
export function nearestIndex(sorted, target) {
  if (sorted.length === 0) return 0
  let low = 0
  let high = sorted.length - 1
  while (high - low > 1) {
    const mid = (low + high) >> 1
    if (sorted[mid] < target) low = mid
    else high = mid
  }
  return Math.abs(sorted[low] - target) <= Math.abs(sorted[high] - target) ? low : high
}

/**
 * A threshold as text for inputs and labels: four significant digits, no trailing zeros.
 * @param {number} value
 * @returns {string}
 */
export function thresholdText(value) {
  return String(Number(value.toPrecision(4)))
}

/**
 * Words for what an alert threshold means for each kind of score.
 * @type {Record<string, string>}
 */
export const SCORE_KIND_HELP = {
  probability: 'The model returns a probability, displayed here as a percentage. Scores at or above the cutoff trigger a review.',
  distance: 'The score measures distance from the nearest group of similar payments. Distances at or above the cutoff trigger a review.',
  anomaly: 'Higher scores mean the payment looks more unusual. Scores at or above the cutoff trigger a review.',
}

/**
 * Describe a change between two counts in words.
 * @param {number} now - value at the chosen threshold
 * @param {number} before - value at the model's threshold
 * @param {string} [unit=''] - noun for the amount, for example "alerts"
 * @returns {{arrow: string, text: string}} arrow glyph (decorative) and the words
 */
export function changeInWords(now, before, unit = '') {
  const diff = now - before
  if (diff === 0) return { arrow: '●', text: 'no change' }
  const amount = `${Math.abs(diff).toLocaleString('en-AU')}${unit ? ` ${unit}` : ''}`
  return { arrow: diff > 0 ? '▲' : '▼', text: `${diff > 0 ? 'up' : 'down'} ${amount}` }
}

/**
 * Describe a change in a rate (0..1) in percentage points.
 * @param {number|null} now
 * @param {number|null} before
 * @returns {{arrow: string, text: string}}
 */
export function rateChangeInWords(now, before) {
  if (now == null || before == null) return { arrow: '●', text: 'not comparable' }
  const points = (now - before) * 100
  if (Math.abs(points) < 0.05) return { arrow: '●', text: 'no change' }
  return { arrow: points > 0 ? '▲' : '▼', text: `${points > 0 ? 'up' : 'down'} ${Math.abs(points).toFixed(1)} percentage points` }
}

/**
 * One or two sentences that sum up what moving the threshold does, in the style
 * "Lowering the threshold to 0.40 would raise alerts from 15 to 26 and catch 15 of 36
 * frauds instead of 13."
 * @param {object} args
 * @param {number} args.threshold - the chosen threshold
 * @param {number} args.defaultThreshold - the model's own threshold
 * @param {{alerts: number, tp: number, fp: number}} args.at - counts at the chosen threshold
 * @param {{alerts: number, tp: number, fp: number}} args.atDefault - counts at the model's threshold
 * @param {number} args.frauds - known frauds in the validation data
 * @param {string} [args.scoreKind] - the model's score_kind (a probability threshold is written as a percentage)
 * @returns {string}
 */
export function summarySentence({ threshold, defaultThreshold, at, atDefault, frauds, scoreKind }) {
  const t = formatScore(threshold, scoreKind)
  const n = (count) => count.toLocaleString('en-AU') // thousands separators for big counts
  if (threshold === defaultThreshold) {
    return `At the recommended cutoff of ${t}, the model flagged ${n(at.alerts)} payments for review. It caught ${n(at.tp)} of ${n(frauds)} known frauds and flagged ${n(at.fp)} legitimate payments.`
  }
  const verb = threshold < defaultThreshold ? 'Lowering' : 'Raising'
  const alertsPart =
    at.alerts === atDefault.alerts
      ? `leave alerts at ${n(at.alerts)}`
      : `${at.alerts > atDefault.alerts ? 'raise' : 'lower'} alerts from ${n(atDefault.alerts)} to ${n(at.alerts)}`
  const caughtPart =
    at.tp === atDefault.tp ? `catch the same ${n(at.tp)} of ${n(frauds)} frauds` : `catch ${n(at.tp)} of ${n(frauds)} frauds instead of ${n(atDefault.tp)}`
  const falsePart =
    at.fp === atDefault.fp
      ? `The number of false alerts would stay at ${n(at.fp)}.`
      : `False alerts would ${at.fp > atDefault.fp ? 'rise' : 'fall'} from ${n(atDefault.fp)} to ${n(at.fp)}.`
  return `${verb} the threshold to ${t} would ${alertsPart} and ${caughtPart}. ${falsePart}`
}
