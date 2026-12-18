/**
 * describe.js - turns API values into short sentences for the risk result page.
 *
 * Kept as pure functions (no React) so the wording rules are easy to read and
 * explain. Wording rule: a flag means "review this", and a
 * behaviour group or an amount gap is never described as a verdict.
 */
import { formatNumber } from './format.js'

/** Words for a review status. */
export const REVIEW_STATUS_LABELS = {
  new: 'New (not reviewed)',
  confirmed_fraud: 'Confirmed fraud',
  cleared: 'Cleared',
  escalated: 'Escalated',
}

/** Words for where a prediction came from. */
export const SOURCE_LABELS = {
  form: 'Checked in the form',
  batch: 'CSV upload',
  monitor: 'Live monitor',
}

/**
 * Say how far the actual amount is from the expected one, in words.
 * @param {{expected: number, actual: number, ratio: number, currency?: string}} amount - `extras.expected_amount`
 * @returns {string}
 */
export function amountGapInWords(amount) {
  const ratio = Math.abs(amount.ratio)
  if (!Number.isFinite(ratio)) return 'The amounts cannot be compared.'
  if (ratio >= 1.5) {
    const times = ratio >= 10 ? formatNumber(ratio, 0) : formatNumber(ratio, 1)
    return `The payment is about ${times} times the expected amount.`
  }
  if (ratio >= 0.9) return 'The payment is about the same as the expected amount.'
  return `The payment is about ${formatNumber(ratio * 100, 0)}% of the expected amount.`
}

/**
 * Explain where the history values came from (`history_source`).
 * @param {string} source - provided | server | sample | none
 * @param {{entityLabel?: string|null, entityId?: string|null}} [context]
 * @returns {string}
 */
export function historySourceInWords(source, { entityLabel, entityId } = {}) {
  switch (source) {
    case 'provided':
      return 'The history values were typed in by the analyst.'
    case 'server': {
      const who = entityId ? `${entityLabel || 'entity'} ${entityId}` : 'the same ID'
      return `The server built the history from earlier payments it scored for ${who}.`
    }
    case 'sample':
      return 'The history values come from the loaded sample.'
    default:
      return 'No earlier payments were known, so the history was treated as empty, as it is in the training data.'
  }
}

/**
 * Describe the KMeans behaviour group in neutral words.
 * @param {{group: number, distance: number, threshold: number, flagged: boolean}} cluster - `extras.cluster`
 * @returns {string}
 */
export function clusterInWords(cluster) {
  const position = cluster.flagged
    ? 'further from the group centre than the group’s usual limit'
    : 'within the usual distance of the group centre'
  return `This payment is closest to behaviour group ${cluster.group} and sits ${position}. A group describes a pattern of behaviour; it is not a verdict.`
}
