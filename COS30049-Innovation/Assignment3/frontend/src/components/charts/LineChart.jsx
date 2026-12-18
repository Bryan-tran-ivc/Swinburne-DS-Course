/**
 * LineChart.jsx - one or more lines over x (usually time). Drag on the plot to zoom,
 * double-click to reset; pass `onRelayout` (with getXRange) to react to a zoom.
 */
import { useMemo } from 'react'
import PlotlyChart from './PlotlyChart.jsx'
import { axisTitle, useChartColors, seriesColor } from './chartTheme.js'

/**
 * @param {object} props
 * @param {Array<{name: string, x: Array<number|string>, y: number[], color?: string, dash?: 'solid'|'dash'|'dot', markers?: boolean}>} props.series
 *        one entry per line; x may be ISO timestamps (a time axis is used when xType="date")
 * @param {string} props.xTitle - x axis title, e.g. "Time"
 * @param {string} props.yTitle - y axis title, e.g. "Payments per minute"
 * @param {string} [props.xUnit] - unit shown after the x title
 * @param {string} [props.yUnit] - unit shown after the y title
 * @param {'date'|'linear'|'category'} [props.xType='linear'] - kind of x axis
 * @param {boolean} [props.showLegend] - defaults to true when there is more than one line
 * @param {string} props.ariaLabel - one-sentence description for screen readers
 * @param {object} [props.chartProps] - any other PlotlyChart prop (onPointClick, onRelayout, height, loading, ...)
 * @returns {JSX.Element}
 */
export default function LineChart({ series, xTitle, yTitle, xUnit, yUnit, xType = 'linear', showLegend, ariaLabel, ...chartProps }) {
  const colors = useChartColors()
  const data = useMemo(() => {
    return series.map((s, index) => ({
      type: 'scatter',
      mode: s.markers ? 'lines+markers' : 'lines',
      name: s.name,
      x: s.x,
      y: s.y,
      line: { color: seriesColor(s, index, colors), width: 2, dash: s.dash || 'solid' },
      marker: { size: 6 },
      hovertemplate: `${s.name}<br>%{x}<br>%{y}<extra></extra>`,
    }))
  }, [colors, series])

  const layout = useMemo(
    () => ({
      xaxis: { title: { text: axisTitle(xTitle, xUnit), standoff: 10 }, type: xType },
      yaxis: { title: { text: axisTitle(yTitle, yUnit), standoff: 10 }, rangemode: 'tozero' },
      showlegend: showLegend ?? series.length > 1,
    }),
    [xTitle, xUnit, yTitle, yUnit, xType, showLegend, series.length],
  )

  return (
    <PlotlyChart
      data={data}
      layout={layout}
      ariaLabel={ariaLabel}
      isEmpty={series.every((s) => s.x.length === 0)}
      fileName="fraudlens-line-chart"
      {...chartProps}
    />
  )
}
