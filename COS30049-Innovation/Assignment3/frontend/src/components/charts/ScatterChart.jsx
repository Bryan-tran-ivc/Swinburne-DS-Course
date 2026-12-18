/**
 * ScatterChart.jsx - points on two numeric axes. Clicking a point calls `onPointClick`
 * with its `customdata` (for example the prediction id, to open the result).
 *
 * Risk is never shown by colour alone: a series with `riskLevel` gets the token colour
 * for that level AND a different marker shape (circle = low, diamond = medium,
 * triangle = high), and the legend names the level in words.
 */
import { useMemo } from 'react'
import PlotlyChart from './PlotlyChart.jsx'
import { RISK_SYMBOLS, axisTitle, useChartColors, seriesColor } from './chartTheme.js'

/**
 * @param {object} props
 * @param {Array<{name: string, x: number[], y: number[], riskLevel?: 'low'|'medium'|'high', color?: string,
 *                customdata?: unknown[], text?: string[]}>} props.series
 *        one entry per group of points (usually one per risk level)
 * @param {string} props.xTitle - x axis title, e.g. "Amount"
 * @param {string} props.yTitle - y axis title, e.g. "Score ratio"
 * @param {string} [props.xUnit]
 * @param {string} [props.yUnit]
 * @param {boolean} [props.xLog=false] - logarithmic x axis (amounts span several orders of magnitude)
 * @param {boolean} [props.yLog=false] - logarithmic y axis
 * @param {boolean} [props.legendAbove=false] - put the legend above the plot (for short or narrow charts)
 * @param {string} props.ariaLabel - one-sentence description for screen readers
 * @param {object} [props.chartProps] - any other PlotlyChart prop (onPointClick, horizontalLines, height, ...)
 * @returns {JSX.Element}
 */
export default function ScatterChart({ series, xTitle, yTitle, xUnit, yUnit, xLog = false, yLog = false, legendAbove = false, ariaLabel, ...chartProps }) {
  const colors = useChartColors()
  const data = useMemo(() => {
    return series.map((s, index) => ({
      type: 'scatter',
      mode: 'markers',
      name: s.name,
      x: s.x,
      y: s.y,
      customdata: s.customdata,
      text: s.text,
      marker: {
        color: seriesColor(s, index, colors),
        symbol: s.riskLevel ? RISK_SYMBOLS[s.riskLevel] : 'circle',
        size: 9,
        opacity: 0.85,
        line: { color: colors.panel, width: 1 },
      },
      hovertemplate: `${s.name}<br>${xTitle}: %{x}<br>${yTitle}: %{y}${s.text ? '<br>%{text}' : ''}<extra></extra>`,
    }))
  }, [colors, series, xTitle, yTitle])

  const layout = useMemo(
    () => ({
      xaxis: { title: { text: axisTitle(xTitle, xUnit), standoff: 10 }, type: xLog ? 'log' : 'linear' },
      yaxis: { title: { text: axisTitle(yTitle, yUnit), standoff: 10 }, type: yLog ? 'log' : 'linear' },
      showlegend: true,
      // A short or narrow chart has no room under the axis title, so its legend can go above the plot.
      ...(legendAbove ? { legend: { orientation: 'h', yanchor: 'bottom', y: 1.04, x: 0 }, margin: { t: 56 } } : {}),
    }),
    [xTitle, xUnit, yTitle, yUnit, xLog, yLog, legendAbove],
  )

  return (
    <PlotlyChart
      data={data}
      layout={layout}
      ariaLabel={ariaLabel}
      isEmpty={series.every((s) => s.x.length === 0)}
      fileName="fraudlens-scatter-chart"
      {...chartProps}
    />
  )
}
