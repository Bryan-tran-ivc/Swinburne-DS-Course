/**
 * risk.js - the three risk levels and the rules that map a score to a level.
 *
 * The server decides the official risk level and returns it (`risk_level`). The helper
 * here exists so the interface can draw a gauge and the threshold explorer can show
 * "what would the level be at this threshold" without another request. It mirrors
 * Assignment 2's `risk_level`: low below the threshold, high at or
 * above the high threshold, medium in between.
 */

/** Display order, lowest to highest. */
export const RISK_LEVELS = ['low', 'medium', 'high']

/**
 * Words and short help for each level. The wording never claims fraud happened:
 * a flag means "review this".
 */
export const RISK_META = {
  low: { label: 'Low risk', short: 'Low', help: 'Below the alert threshold.' },
  medium: { label: 'Medium risk', short: 'Medium', help: 'Above the alert threshold. Worth a look.' },
  high: { label: 'High risk', short: 'High', help: 'Well above the alert threshold. Review first.' },
}

/**
 * Work out the risk level for a score.
 * @param {number} score - model score
 * @param {number} threshold - alert threshold of the model
 * @param {number} highThreshold - level at which risk becomes high
 * @returns {'low'|'medium'|'high'}
 */
export function riskLevelFromScore(score, threshold, highThreshold) {
  if (score >= highThreshold) return 'high'
  if (score >= threshold) return 'medium'
  return 'low'
}

/**
 * Compare scores of different kinds through score_ratio = score / threshold.
 * Falls back to computing the ratio when the server did not send one.
 * @param {number} score
 * @param {number} threshold
 * @param {number} [scoreRatio] - value from the API, preferred when present
 * @returns {number}
 */
export function scoreRatioOf(score, threshold, scoreRatio) {
  if (typeof scoreRatio === 'number' && Number.isFinite(scoreRatio)) return scoreRatio
  return threshold > 0 ? score / threshold : 0
}
