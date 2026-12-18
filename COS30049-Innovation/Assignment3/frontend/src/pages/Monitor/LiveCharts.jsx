/**
 * LiveCharts.jsx - two charts that grow as payments arrive:
 *   1. the score ratio of each payment (log axis) with the alert threshold at 1.0, and
 *   2. the running count of payments scored and flagged.
 *
 * Only the latest 300 points are kept (see monitorState.js), so the charts stay fast and
 * readable however long the session runs. The x axis is the payment's number in this
 * session, not a clock time, because the replay's own times are not meaningful.
 *
 * Risk is shown by colour AND marker shape (circle, diamond, triangle). Scores of exactly
 * 0 cannot be drawn on a log axis, so ratios are drawn no lower than 0.000001 (the hover text
 * keeps the real value).
 */
import { useMemo } from 'react'
import Panel from '../../components/Panel.jsx'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { RISK_SYMBOLS, useChartColors } from '../../components/charts/chartTheme.js'
import { useThrottledValue } from '../../hooks/useThrottledValue.js'
import { formatRatio } from '../../lib/format.js'
import { RISK_LEVELS, RISK_META } from '../../lib/risk.js'

/** The charts redraw at most this often; Plotly rebuilds the figure each time, which is the costly part. */
const CHART_REFRESH_MS = 1000
/** Lowest ratio drawn on the log axis. */
const RATIO_FLOOR = 1e-6
/** The alert threshold in ratio units; a constant so Plotly does not redraw for it. */
const THRESHOLD_LINE = [{ value: 1, label: 'Alert threshold (1.0)' }]

/** Layout of the ratio chart (constant: nothing in it depends on the data). */
const RATIO_LAYOUT = {
  xaxis: { title: { text: 'Payment number in this session', standoff: 10 } },
  yaxis: { type: 'log', title: { text: 'Score ratio (log scale)', standoff: 10 }, tickformat: '~g' },
  showlegend: true,
}
/** Layout of the running-count chart. */
const COUNT_LAYOUT = {
  xaxis: { title: { text: 'Payment number in this session', standoff: 10 } },
  yaxis: { title: { text: 'Payments so far (count)', standoff: 10 }, rangemode: 'tozero' },
  showlegend: true,
  legend: { orientation: 'h', yanchor: 'top', y: -0.4, x: 0 }, // the chart is short, so the legend needs more room under the axis title
}

/**
 * @param {object} props
 * @param {Array<{n: number, id: number, ratio: number, level: string, scored: number, flaggedTotal: number}>} props.points
 * @returns {JSX.Element}
 */
export default function LiveCharts({ points: livePoints }) {
  const points = useThrottledValue(livePoints, CHART_REFRESH_MS)
  const colors = useChartColors()
  const ratioData = useMemo(() => {
    const connecting = {
      type: 'scatter',
      mode: 'lines',
      name: 'Score ratio',
      x: points.map((p) => p.n),
      y: points.map((p) => Math.max(p.ratio, RATIO_FLOOR)),
      line: { color: colors.grid, width: 1 },
      hoverinfo: 'skip',
      showlegend: false,
    }
    const byLevel = RISK_LEVELS.map((level) => {
      const group = points.filter((p) => p.level === level)
      return {
        type: 'scatter',
        mode: 'markers',
        name: RISK_META[level].label,
        x: group.map((p) => p.n),
        y: group.map((p) => Math.max(p.ratio, RATIO_FLOOR)),
        text: group.map((p) => `Payment ${p.n}, result ${p.id}, ${formatRatio(p.ratio)} the threshold`),
        marker: { color: colors.risk[level], symbol: RISK_SYMBOLS[level], size: 8, line: { color: colors.panel, width: 1 } },
        hovertemplate: `${RISK_META[level].label}<br>%{text}<extra></extra>`,
      }
    })
    return [connecting, ...byLevel]
  }, [colors, points])

  const countData = useMemo(() => {
    const x = points.map((p) => p.n)
    return [
      {
        type: 'scatter',
        mode: 'lines',
        name: 'Scored so far',
        x,
        y: points.map((p) => p.scored),
        line: { color: colors.series[0], width: 2 },
        hovertemplate: 'Payment %{x}<br>Scored: %{y}<extra></extra>',
      },
      {
        type: 'scatter',
        mode: 'lines',
        name: 'Flagged so far',
        x,
        y: points.map((p) => p.flaggedTotal),
        line: { color: colors.series[1], width: 2, dash: 'dot' },
        hovertemplate: 'Payment %{x}<br>Flagged: %{y}<extra></extra>',
      },
    ]
  }, [colors, points])

  return (
    <Panel
      title="Live scores"
      subtitle="Each mark is one payment. Marks above the dashed line at 1.0 were flagged for review. The charts keep the latest 300 payments."
    >
      <div className="stack">
        <PlotlyChart
          data={ratioData}
          layout={RATIO_LAYOUT}
          height={320}
          ariaLabel="Chart of the score ratio of each payment as it arrives, with the alert threshold at 1.0. The table lists the same payments."
          fileName="fraudlens-live-score-ratio"
          horizontalLines={THRESHOLD_LINE}
          isEmpty={points.length === 0}
          emptyMessage="Press Start. Each payment appears here as it is scored."
        />
        {points.length > 0 && (
          <PlotlyChart
            data={countData}
            layout={COUNT_LAYOUT}
            height={250}
            ariaLabel="Line chart of how many payments have been scored and flagged so far in this session."
            fileName="fraudlens-live-counts"
          />
        )}
      </div>
    </Panel>
  )
}
