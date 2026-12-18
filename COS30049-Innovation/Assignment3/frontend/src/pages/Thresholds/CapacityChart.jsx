import { useId, useMemo, useState } from 'react'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { formatScore } from '../../lib/format.js'

const countLabel = new Intl.NumberFormat('en-AU', { notation: 'compact' })

export default function CapacityChart({ options, data, limit, match, onSelect }) {
  const [spread, setSpread] = useState(data.validation_rows >= 1000)
  const id = useId()
  const colors = useChartColors()
  const traces = useMemo(() => {
    // Adding one on the log scale allows zero alerts to appear and remain selectable.
    function markers(name, points, marker) {
      return {
        type: 'scatter', mode: 'markers', name, marker, cliponaxis: false,
        x: points.map(p => spread ? Math.log10(1 + p.alerts) : p.alerts),
        y: points.map(p => p.recall),
        customdata: points.map(p => [p.alerts, formatScore(p.cutoff, data.score_kind)]),
        hovertemplate: '%{customdata[0]:,d} reviews<br>Known fraud caught: %{y:.1%}<br>Cutoff: %{customdata[1]}<extra>%{fullData.name}</extra>',
      }
    }
    const points = [
      markers('Sampled cutoffs', options, { color: colors.series[1], symbol: 'circle', size: 8 }),
      markers('Recommended', [{ cutoff: data.default_threshold, ...data.at_default }], {
        color: colors.series[3], symbol: 'circle-open', size: 18, line: { width: 2 },
      }),
    ]
    if (match) points.push(markers('Budget candidate', [match], { color: colors.ink, symbol: 'diamond', size: 9 }))
    return points
  }, [options, data, colors, match, spread])
  const layout = useMemo(() => {
    const max = Math.max(1, data.validation_rows)
    const xMax = spread ? Math.log10(1 + max) : max
    const ticks = [0]
    for (let n = 1; n <= max; n *= 10) ticks.push(n)
    const budgetX = spread ? Math.log10(1 + limit) : limit
    return {
      uirevision: spread ? 'capacity-log' : 'capacity-linear',
      showlegend: true,
      legend: { orientation: 'h', x: 0, y: -0.27, yanchor: 'top', font: { size: 11 } },
      margin: { l: 58, r: 16, t: 18, b: 105 },
      xaxis: {
        title: { text: 'Payments to review', standoff: 10 },
        range: [-xMax * .025, xMax * 1.025],
        ...(spread ? { tickvals: ticks.map(n => Math.log10(1 + n)), ticktext: ticks.map(n => countLabel.format(n)) } : { tickformat: '~s', nticks: 5, dtick: max < 5 ? 1 : undefined }),
      },
      yaxis: { title: { text: 'Known fraud caught', standoff: 8 }, tickformat: '.0%', range: [-.04, 1.04], dtick: .25 },
      shapes: limit === null ? [] : [{ type: 'line', xref: 'x', yref: 'paper', x0: budgetX, x1: budgetX, y0: 0, y1: 1, layer: 'below', line: { color: colors.ink, dash: 'dot', width: 2 } }],
    }
  }, [data.validation_rows, spread, limit, colors])
  return (
    <div className="capacity-chart">
      <h3>Review workload and fraud caught</h3>
      <p>Select a point to use its review count as your budget. The dotted line marks your limit. If cutoffs catch the same share of fraud, the candidate uses the fewest reviews. An exact tie favours the recommended cutoff.</p>
      <label className="capacity-chart__scale" htmlFor={id}>
        <input id={id} type="checkbox" checked={spread} onChange={event => setSpread(event.target.checked)} />
        Spread small workloads (log scale)
      </label>
      <PlotlyChart data={traces} layout={layout} height={370} fileName="fraudlens-review-capacity"
        ariaLabel="Known fraud caught by number of validation payments to review. Circles are sampled cutoffs, the ring is the recommendation, and the diamond is the candidate."
        onPointClick={point => onSelect(point.customdata[0])} />
    </div>
  )
}
