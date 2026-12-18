/**
 * chartTheme.js - colours, fonts and layout helpers shared by all chart wrappers.
 *
 * Plotly needs real colour strings, not CSS variables, so we read the design tokens
 * from the page's computed style at render time. The tokens stay the single source of
 * truth (styles/tokens.css): change a colour there and the charts follow.
 */

import { useSyncExternalStore } from 'react'

/** Fallbacks used only if a token cannot be read (for example during tests). */
const FALLBACKS = {
  '--color-ink': '#151d39',
  '--color-ink-soft': '#414c68',
  '--color-panel': '#ffffff',
  '--color-risk-high': '#bf3650',
  '--color-risk-medium': '#ad670b',
  '--color-risk-low': '#617796',
  '--chart-1': '#374ed9',
  '--chart-2': '#087f83',
  '--chart-3': '#7a4ba6',
  '--chart-4': '#a96117',
  '--chart-5': '#557199',
  '--chart-6': '#85627d',
  '--chart-grid': '#dfe4f0',
  '--chart-sequential-low': '#eef1ff',
  '--chart-sequential-high': '#26378b',
}

/**
 * Read one CSS custom property from :root.
 * @param {string} name - e.g. "--color-risk-high"
 * @returns {string} the colour/value
 */
export function cssVar(name) {
  if (typeof window === 'undefined') return FALLBACKS[name] || ''
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || FALLBACKS[name] || ''
}

/**
 * Marker shapes per risk level. Used with the risk colours so that points can be told
 * apart without relying on colour (circle = low, diamond = medium, triangle = high).
 */
export const RISK_SYMBOLS = { low: 'circle', medium: 'diamond', high: 'triangle-up' }

/**
 * The colour set for the current theme.
 * @returns {{ink: string, soft: string, panel: string, grid: string, series: string[],
 *            risk: {low: string, medium: string, high: string}, seqLow: string, seqHigh: string, font: string}}
 */
function readColors() {
  return {
    ink: cssVar('--color-ink'),
    soft: cssVar('--color-ink-soft'),
    panel: cssVar('--color-panel'),
    grid: cssVar('--chart-grid'),
    series: ['--chart-1', '--chart-2', '--chart-3', '--chart-4', '--chart-5', '--chart-6'].map(cssVar),
    risk: {
      low: cssVar('--color-risk-low'),
      medium: cssVar('--color-risk-medium'),
      high: cssVar('--color-risk-high'),
    },
    seqLow: cssVar('--chart-sequential-low'),
    seqHigh: cssVar('--chart-sequential-high'),
    font: getComputedStyle(document.body).fontFamily,
  }
}

export function chartLayout(colors, height = 360) {
  return {
    autosize: true, height,
    margin: { l: 56, r: 16, t: 16, b: 48 },
    paper_bgcolor: colors.panel, plot_bgcolor: colors.panel,
    font: { family: colors.font, size: 13, color: colors.ink }, colorway: colors.series,
    hovermode: 'closest', dragmode: 'zoom', uirevision: 'keep',
    legend: { orientation: 'h', yref: 'container', yanchor: 'bottom', y: 0, x: 0 }, // bottom of the figure so it never covers wrapped date ticks on phones
    xaxis: baseAxis(colors), yaxis: baseAxis(colors),
    modebar: { bgcolor: colors.panel, color: colors.soft, activecolor: colors.series[0] },
    hoverlabel: { bgcolor: colors.panel, bordercolor: colors.soft, font: { family: colors.font, color: colors.ink } },
  }
}

// Plotly expects concrete colors. Read them after the preference has been applied to the document.
let appliedTheme
let palette

function getPalette() {
  const theme = document.documentElement.dataset.theme || 'public'
  if (theme !== appliedTheme) {
    palette = readColors()
    appliedTheme = theme
  }
  return palette
}

function subscribeToTheme(notify) {
  const observer = new MutationObserver(notify)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  return () => observer.disconnect()
}

export function useChartColors() {
  return useSyncExternalStore(subscribeToTheme, getPalette)
}

/**
 * Colour for a series: its own colour if given, otherwise the next palette colour.
 * @param {{color?: string, riskLevel?: string}} series
 * @param {number} index - position of the series
 * @param {ReturnType<typeof readColors>} colors
 * @returns {string}
 */
export function seriesColor(series, index, colors) {
  if (series.riskLevel && colors.risk[series.riskLevel]) return colors.risk[series.riskLevel]
  return series.color || colors.series[index % colors.series.length]
}

/**
 * Build an axis title with its unit, e.g. ("Amount", "UGX") -> "Amount (UGX)".
 * Charts must always say what the axis is and in what unit (brief requirement).
 * @param {string} [title]
 * @param {string} [unit]
 * @returns {string|undefined}
 */
export function axisTitle(title, unit) {
  if (!title) return undefined
  return unit ? `${title} (${unit})` : title
}

/**
 * Base axis settings: grid colour, title with some distance from the tick labels, and
 * automatic margin so long labels are never cut off.
 * @param {ReturnType<typeof readColors>} colors
 * @param {string} [title] - already including the unit
 * @param {object} [extra] - more Plotly axis options
 * @returns {object}
 */
export function baseAxis(colors, title, extra = {}) {
  return {
    title: title ? { text: title, standoff: 10 } : undefined,
    gridcolor: colors.grid,
    zerolinecolor: colors.grid,
    linecolor: colors.grid,
    tickfont: { color: colors.soft },
    automargin: true,
    ...extra,
  }
}

/**
 * Turn the Plotly relayout event of a zoom into a simple range.
 * Plotly sends {"xaxis.range[0]": a, "xaxis.range[1]": b} after a drag-zoom and
 * {"xaxis.autorange": true} after a reset (double click).
 * @param {object} update - the object received by onRelayout
 * @returns {{from: number|string, to: number|string}|null} range for a zoom, null for a reset, undefined for unrelated events
 */
export function getXRange(update) {
  if (!update) return undefined
  if ('xaxis.range[0]' in update && 'xaxis.range[1]' in update) {
    return { from: update['xaxis.range[0]'], to: update['xaxis.range[1]'] }
  }
  if (update['xaxis.autorange'] === true) return null
  return undefined
}
