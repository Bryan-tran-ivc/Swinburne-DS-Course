/**
 * BarChart.jsx - vertical or horizontal bars; several series are grouped or stacked.
 * Clicking a bar calls `onPointClick` (for example "click a category to filter").
 */
import { useMemo } from 'react'
import PlotlyChart from './PlotlyChart.jsx'
import { axisTitle, useChartColors, seriesColor } from './chartTheme.js'

/**
 * @param {object} props
 * @param {Array<{name: string, x: Array<string|number>, y: Array<string|number>, color?: string,
 *                colors?: string[], customdata?: unknown[]}>} props.series
 *        one entry per group of bars. For vertical bars x holds categories and y values;
 *        for orientation="h" swap them. `colors` colours bars one by one (e.g. by risk level).
 * @param {string} props.xTitle - x axis title
 * @param {string} props.yTitle - y axis title
 * @param {string} [props.xUnit]
 * @param {string} [props.yUnit]
 * @param {'v'|'h'} [props.orientation='v']
 * @param {'group'|'stack'|'relative'} [props.barmode='group']
 * @param {boolean} [props.showValues=false] - print each value on its bar
 * @param {string} props.ariaLabel - one-sentence description for screen readers
 * @param {object} [props.chartProps] - any other PlotlyChart prop (onPointClick, height, loading, ...)
 * @returns {JSX.Element}
 */
export default function BarChart({
  series,
  xTitle,
  yTitle,
  xUnit,
  yUnit,
  orientation = 'v',
  barmode = 'group',
  showValues = false,
  ariaLabel,
  ...chartProps
}) {
  const colors = useChartColors()
  const data = useMemo(() => {
    return series.map((s, index) => ({
      type: 'bar',
      name: s.name,
      orientation,
      x: s.x,
      y: s.y,
      customdata: s.customdata,
      marker: { color: s.colors || seriesColor(s, index, colors) },
      text: showValues ? (orientation === 'h' ? s.x : s.y) : undefined,
      textposition: showValues ? 'auto' : undefined,
      hovertemplate: orientation === 'h' ? `${s.name}<br>%{y}: %{x}<extra></extra>` : `${s.name}<br>%{x}: %{y}<extra></extra>`,
    }))
  }, [colors, series, orientation, showValues])

  const layout = useMemo(
    () => ({
      barmode,
      xaxis: { title: { text: axisTitle(xTitle, xUnit), standoff: 10 }, automargin: true },
      yaxis: { title: { text: axisTitle(yTitle, yUnit), standoff: 10 }, automargin: true },
      showlegend: series.length > 1,
    }),
    [barmode, xTitle, xUnit, yTitle, yUnit, series.length],
  )

  return (
    <PlotlyChart
      data={data}
      layout={layout}
      ariaLabel={ariaLabel}
      isEmpty={series.every((s) => s.x.length === 0)}
      fileName="fraudlens-bar-chart"
      {...chartProps}
    />
  )
}
