/**
 * TrendPanel.jsx - line chart of payments scored and flagged per minute.
 *
 * Interaction: drag a box on the chart to zoom. The zoom is reported to the page, which
 * turns it into the time-range filter for every other panel; double-clicking the chart
 * (Plotly's own reset) or pressing "Reset zoom" clears it.
 *
 * Why the layout is rebuilt from `range`: the page owns the filter, so the chart must
 * show whatever the page says. `uirevision` is set to the range text; when it changes,
 * Plotly adopts the axis range from the layout instead of its own remembered one.
 * (PlotlyChart uses a constant uirevision otherwise, so zoom would survive data refreshes.)
 */
import { useMemo } from 'react'
import Button from '../../components/Button.jsx'
import Panel from '../../components/Panel.jsx'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors, getXRange } from '../../components/charts/chartTheme.js'
import { isoToPlotly, plotlyToIso } from '../../lib/time.js'

/**
 * @param {object} props
 * @param {Array<{t: string, scored: number, flagged: number}>} props.timeseries - one entry per minute with data
 * @param {{from: string, to: string}|null} props.range - the current zoom, or null
 * @param {(range: {from: string, to: string}|null) => void} props.onZoom - called with the new range, or null on reset
 * @param {() => void} props.onResetZoom
 * @returns {JSX.Element}
 */
export default function TrendPanel({ datasetKey, timeseries, range, onZoom, onResetZoom }) {
  const colors = useChartColors()
  const data = useMemo(() => {
    const x = timeseries.map((point) => isoToPlotly(point.t))
    const trace = (name, key, color, dash) => ({
      type: 'scatter',
      mode: 'lines+markers',
      name,
      x,
      y: timeseries.map((point) => point[key]),
      line: { color, width: 2, dash },
      marker: { size: 6, color },
      hovertemplate: `%{x|%d %b, %H:%M}<br>${name}: %{y}<extra></extra>`,
    })
    return [
      trace('Scored per minute', 'scored', colors.series[0], 'solid'),
      trace('Flagged per minute', 'flagged', colors.series[1], 'dot'),
    ]
  }, [colors, timeseries])

  const layout = useMemo(
    () => ({
      xaxis: {
        type: 'date',
        title: { text: 'Time (your local time)', standoff: 10 },
        ...(range ? { range: [isoToPlotly(range.from), isoToPlotly(range.to)], autorange: false } : { autorange: true }),
      },
      yaxis: { title: { text: 'Payments per minute', standoff: 10 }, rangemode: 'tozero', dtick: undefined },
      showlegend: true,
      uirevision: range ? `${range.from}|${range.to}` : 'all',
    }),
    [range],
  )

  /** Turn a Plotly zoom into the page's time range. */
  function handleRelayout(update) {
    const zoom = getXRange(update)
    if (zoom === undefined) return // some other relayout (for example a y-axis change)
    if (zoom === null) {
      onZoom(null)
      return
    }
    const from = plotlyToIso(zoom.from)
    const to = plotlyToIso(zoom.to)
    if (from && to) onZoom({ from, to })
  }

  return (
    <Panel
      title="Payment activity"
      subtitle="Payments scored and flagged per minute. Drag across the chart to filter the payment charts to that time range."
      actions={
        <>
          {range && <Button size="sm" onClick={onResetZoom}>Reset time range</Button>}
          <Button size="sm" to={`/check?mode=live&dataset=${encodeURIComponent(datasetKey)}`} icon="monitor">Open live monitor</Button>
        </>
      }
    >
      <PlotlyChart
        data={data}
        layout={layout}
        height={320}
        ariaLabel="Line chart of payments scored and flagged per minute."
        fileName="fraudlens-overview-timeline"
        onRelayout={handleRelayout}
        isEmpty={timeseries.length === 0}
        emptyMessage="No results were saved in this time range."
      />
    </Panel>
  )
}
