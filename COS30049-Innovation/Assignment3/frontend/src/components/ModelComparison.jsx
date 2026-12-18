/**
 * ModelComparison.jsx - the result of scoring ONE payment with EVERY model of its
 * dataset: a bar chart of score_ratio per model plus an accessible table of the same
 * numbers. Used by the Check page (in place) and the Result page (on demand).
 *
 * Why score_ratio: models score on different scales (a probability, a KMeans distance,
 * an anomaly score), so raw scores cannot sit on one axis. Dividing each score by its
 * own alert threshold puts them all on one scale where 1.0 means "at the threshold".
 *
 * Risk is never shown by colour alone: each bar is labelled with its level in words,
 * the legend names the levels, and the table has a RiskBadge (icon + word) per row.
 */
import { useMemo } from 'react'
import DataTable from './DataTable.jsx'
import RiskBadge from './RiskBadge.jsx'
import PlotlyChart from './charts/PlotlyChart.jsx'
import { useChartColors } from './charts/chartTheme.js'
import { FAMILY_LABELS, FAMILY_ORDER } from '../lib/datasetInfo.js'
import { formatRatio, formatScore } from '../lib/format.js'
import { RISK_LEVELS, RISK_META } from '../lib/risk.js'
import './ModelComparison.css'

/** The reference line at 1.0, defined once so the chart is not redrawn on every render. */
const THRESHOLD_LINE = [{ value: 1 }]

/**
 * Order results by family (fixed order), final model first inside its family.
 * @param {object[]} results - `results` of the compare response
 * @returns {object[]}
 */
function sortResults(results) {
  const rank = (r) => FAMILY_ORDER.indexOf(r.model.family) * 2 + (r.model.is_final ? 0 : 1)
  return [...results].sort((a, b) => rank(a) - rank(b))
}

/**
 * The axis label of one model: bold name (with "final" mark) and its family underneath.
 * Plotly accepts <b> and <br> in tick text.
 * @param {object} model - `result.model`
 * @returns {string}
 */
function modelTick(model) {
  const name = model.is_final ? `<b>${model.name} (final)</b>` : model.name
  return `${name}<br>${FAMILY_LABELS[model.family] || model.family}`
}

/**
 * @param {object} props
 * @param {object[]} props.results - `results` of POST /api/predictions/compare
 * @returns {JSX.Element}
 */
export default function ModelComparison({ results }) {
  const sorted = useMemo(() => sortResults(results), [results])

  const colors = useChartColors()
  const { data, layout, height } = useMemo(() => {
    const ticks = sorted.map((r) => modelTick(r.model))
    const maxRatio = Math.max(1, ...sorted.map((r) => r.score_ratio))
    // One trace per risk level: this gives the legend entries (colour key with words)
    // and lets each bar take its level colour. Other levels are null so no bar is drawn.
    const traces = RISK_LEVELS.map((level) => ({
      type: 'bar',
      orientation: 'h',
      name: RISK_META[level].label,
      y: ticks,
      x: sorted.map((r) => (r.risk_level === level ? r.score_ratio : null)),
      marker: { color: colors.risk[level] },
      text: sorted.map((r) => (r.risk_level === level ? `${RISK_META[level].short} · ${formatRatio(r.score_ratio)}` : '')),
      textposition: 'outside',
      cliponaxis: false,
      customdata: sorted.map((r) => [formatScore(r.score, r.score_kind), formatScore(r.threshold, r.score_kind), formatRatio(r.score_ratio), RISK_META[r.risk_level].label]),
      hovertemplate:
        '%{y}<br>Score: %{customdata[0]}<br>Alert threshold: %{customdata[1]}<br>Score ÷ threshold: %{customdata[2]}<br>%{customdata[3]}<extra></extra>',
    }))
    return {
      data: traces,
      height: 90 + sorted.length * 48,
      layout: {
        barmode: 'overlay',
        xaxis: { title: { text: 'Score ÷ alert threshold', standoff: 10 }, range: [0, Math.max(1.3, maxRatio * 1.7)], rangemode: 'tozero' },
        yaxis: { type: 'category', categoryorder: 'array', categoryarray: ticks, autorange: 'reversed', automargin: true },
        legend: { orientation: 'h', yanchor: 'top', y: -0.2, x: 0 },
        margin: { l: 16, r: 24, t: 34, b: 56 },
        // Label placed above the plot (not inside it) so it never covers a bar label.
        annotations: [{ xref: 'x', yref: 'paper', x: 1, y: 1, xanchor: 'left', yanchor: 'bottom', text: 'Threshold = 1.0', showarrow: false, font: { size: 12 } }],
      },
    }
  }, [colors, sorted])

  const columns = [
    {
      key: 'model',
      header: 'Model',
      sortable: true,
      sortValue: (r) => r.model.name,
      render: (r) => (
        <>
          {r.model.name}
          {r.model.is_final && <span className="comparison__final"> final model</span>}
        </>
      ),
    },
    { key: 'family', header: 'Family', sortable: true, sortValue: (r) => r.model.family, render: (r) => FAMILY_LABELS[r.model.family] || r.model.family },
    { key: 'score', header: 'Score', align: 'right', sortable: true, render: (r) => formatScore(r.score, r.score_kind) },
    { key: 'threshold', header: 'Alert threshold', align: 'right', sortable: true, render: (r) => formatScore(r.threshold, r.score_kind) },
    { key: 'score_ratio', header: 'Score ÷ threshold', align: 'right', sortable: true, render: (r) => formatRatio(r.score_ratio) },
    { key: 'risk_level', header: 'Risk level', sortable: true, sortValue: (r) => RISK_LEVELS.indexOf(r.risk_level), render: (r) => <RiskBadge level={r.risk_level} /> },
  ]

  return (
    <div className="comparison">
      <h3>{results.filter(r => r.flagged).length} of {results.length} models requested review</h3>
      <p className="comparison__caption">
        Models score on different scales (a probability, a distance, an anomaly score). That is why the chart shows each score
        divided by that model&rsquo;s own alert threshold: a bar longer than 1.0 is above the threshold and would be flagged for review.
      </p>
      <PlotlyChart
        data={data}
        layout={layout}
        height={height}
        ariaLabel={`Bar chart of score divided by alert threshold for ${sorted.length} models. The table below lists the same numbers.`}
        fileName="fraudlens-model-comparison"
        verticalLines={THRESHOLD_LINE}
      />
      <DataTable caption="Score of every model for this payment" columns={columns} rows={sorted} rowKey={(r) => r.model.key} />
    </div>
  )
}
