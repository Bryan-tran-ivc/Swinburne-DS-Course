/**
 * Histogram.jsx - a histogram drawn from counts the SERVER already binned.
 *
 * The API returns `bin_edges` (n + 1 numbers) and one `counts` array per series (n
 * numbers), for example the score histogram of /api/analytics/overview or the legit and
 * fraud histograms of /api/thresholds. Binning on the server keeps the payload small,
 * so this component only draws bars at the bin centres. Use `verticalLines` (a
 * PlotlyChart prop) to mark a threshold.
 */
import { useMemo } from 'react'
import PlotlyChart from './PlotlyChart.jsx'
import { axisTitle, useChartColors, seriesColor } from './chartTheme.js'

/**
 * @param {object} props
 * @param {number[]} props.binEdges - bin boundaries, one more than each counts array
 * @param {Array<{name: string, counts: number[], color?: string}>} props.series - one entry per histogram
 * @param {string} props.xTitle - x axis title, e.g. "Score"
 * @param {string} [props.yTitle='Payments'] - y axis title
 * @param {string} [props.xUnit]
 * @param {string} [props.yUnit]
 * @param {'overlay'|'stack'} [props.barmode='overlay'] - overlay lets two classes be compared
 * @param {boolean} [props.yLog=false] - logarithmic counts (useful when fraud is rare)
 * @param {string} [props.xTickFormat] - Plotly tick format for the x axis, e.g. '.0%' when the bins are probabilities
 * @param {string} props.ariaLabel - one-sentence description for screen readers
 * @param {object} [props.chartProps] - any other PlotlyChart prop (verticalLines, onPointClick, height, ...)
 * @returns {JSX.Element}
 */
/**
 * One bin boundary as text: "12.5%" on a percentage axis, otherwise four significant digits.
 * @param {number} edge
 * @param {boolean} percent
 * @returns {string}
 */
function edgeText(edge, percent) {
  return percent ? `${Number((edge * 100).toFixed(2))}%` : String(Number(edge.toPrecision(4)))
}

export default function Histogram({
  binEdges,
  series,
  xTitle,
  yTitle = 'Payments',
  xUnit,
  yUnit,
  barmode = 'overlay',
  yLog = false,
  xTickFormat,
  ariaLabel,
  ...chartProps
}) {
  const colors = useChartColors()
  const data = useMemo(() => {
    // Bar centre and width for each bin. The hover text names the bin in the same unit as the axis.
    const percent = typeof xTickFormat === 'string' && xTickFormat.includes('%')
    const centres = []
    const widths = []
    const ranges = []
    for (let i = 0; i + 1 < binEdges.length; i += 1) {
      centres.push((binEdges[i] + binEdges[i + 1]) / 2)
      widths.push(binEdges[i + 1] - binEdges[i])
      ranges.push(`${edgeText(binEdges[i], percent)} to ${edgeText(binEdges[i + 1], percent)}`)
    }
    return series.map((s, index) => ({
      type: 'bar',
      name: s.name,
      x: centres,
      y: s.counts,
      width: widths,
      customdata: ranges,
      opacity: barmode === 'overlay' ? 0.7 : 1,
      marker: { color: seriesColor(s, index, colors) },
      hovertemplate: `${s.name}<br>Score %{customdata}<br>Count: %{y}<extra></extra>`,
    }))
  }, [colors, binEdges, series, barmode, xTickFormat])

  const layout = useMemo(
    () => ({
      barmode,
      bargap: 0.02,
      xaxis: { title: { text: axisTitle(xTitle, xUnit), standoff: 10 }, tickformat: xTickFormat },
      yaxis: { title: { text: axisTitle(yTitle, yUnit), standoff: 10 }, type: yLog ? 'log' : 'linear' },
      showlegend: series.length > 1,
    }),
    [barmode, xTitle, xUnit, yTitle, yUnit, yLog, xTickFormat, series.length],
  )

  return (
    <PlotlyChart
      data={data}
      layout={layout}
      ariaLabel={ariaLabel}
      isEmpty={binEdges.length < 2 || series.every((s) => s.counts.every((c) => c === 0))}
      fileName="fraudlens-histogram"
      {...chartProps}
    />
  )
}
