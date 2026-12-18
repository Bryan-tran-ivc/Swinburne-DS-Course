/**
 * countUp.js - split a formatted number ("1,234", "3.7%", "49 ms") so it can be counted up and
 * shown again with the same decimals, separators, prefix and suffix.
 */

/**
 * @param {string} text - a value already formatted for display
 * @returns {{prefix: string, suffix: string, target: number, decimals: number, grouped: boolean} | null}
 *   null when the text holds no number (e.g. "—")
 */
export function splitNumber(text) {
  const match = /-?\d[\d,]*(\.\d+)?/.exec(text)
  if (!match) return null
  return {
    prefix: text.slice(0, match.index),
    suffix: text.slice(match.index + match[0].length),
    target: Number(match[0].replace(/,/g, '')),
    decimals: match[1] ? match[1].length - 1 : 0,
    grouped: match[0].includes(','),
  }
}

/**
 * Write `n` the way the original number was written.
 * @param {number} n
 * @param {{prefix: string, suffix: string, decimals: number, grouped: boolean}} parts - from splitNumber
 * @returns {string}
 */
export function formatLike(n, { prefix, suffix, decimals, grouped }) {
  const number = n.toLocaleString('en-AU', {
    minimumFractionDigits: decimals, maximumFractionDigits: decimals, useGrouping: grouped,
  })
  return prefix + number + suffix
}
