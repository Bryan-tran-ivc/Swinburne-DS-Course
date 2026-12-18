/**
 * ScorePanel.jsx - how far above or below its alert threshold each saved payment scored
 * (histogram of score ratio), and how many fell in each risk level.
 *
 * Score ratio = score / the model's threshold, so 1 means "exactly at the threshold" for
 * every model and score type. The server sends one count per bin, and
 * the last bin is open-ended ("10 and above"), so the bins are drawn as labelled
 * categories rather than as a numeric axis. Bars at or above 1 are dark: those payments
 * were flagged.
 */
import { useMemo, useState } from 'react'
import Panel from '../../components/Panel.jsx'
import RiskComposition from '../../components/design/RiskComposition.jsx'
import BarChart from '../../components/charts/BarChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import ScoreDistribution from './ScoreDistribution.jsx'

/**
 * Label for each bin: "0.25 to 0.5", and "10 and above" for the open-ended last bin.
 * @param {number[]} edges - lower edge of each bin (same length as the counts)
 * @returns {string[]}
 */
function binLabels(edges) {
  return edges.map((edge, i) => (i === edges.length - 1 ? `${edge} and above` : `${edge} to ${edges[i + 1]}`))
}

/**
 * @param {object} props
 * @param {{bin_edges: number[], counts: number[]}} props.histogram - `score_histogram` of the overview
 * @param {{low: number, medium: number, high: number}} props.byRiskLevel
 * @param {number} props.scored - total results, for the percentages
 * @returns {JSX.Element}
 */
export default function ScorePanel({ histogram, byRiskLevel, selectedBins = '', onSelectBins }) {
  const colors = useChartColors()
  const [view, setView] = useState(onSelectBins ? 'bars' : 'map')
  const selected = selectedBins ? selectedBins.split(',').map(Number) : []
  const labels = binLabels(histogram.bin_edges)
  const lo = selected.length ? Math.min(...selected) : 0
  const hi = selected.length ? Math.max(...selected) : labels.length - 1
  function selectRange(start, end) {
    onSelectBins(Array.from({ length: end - start + 1 }, (_, i) => start + i).join(','))
  }
  const series = useMemo(() => {
    const edges = histogram.bin_edges
    return [
      {
        name: 'Payments',
        x: binLabels(edges),
        y: histogram.counts,
        // Bins that start at 1 or higher are flagged payments.
        colors: edges.map((edge, i) => selectedBins && !selectedBins.split(',').includes(String(i))
          ? colors.grid : edge >= 1 ? colors.series[0] : colors.series[1]),
      },
    ]
  }, [colors, histogram, selectedBins])

  return (
    <Panel
      title="How close did payments come to being flagged?"
      subtitle="Compare each payment’s score with its model’s alert threshold. A ratio of 1× marks the cutoff."
    >
      <div className="stack">
        <div className="score-view-switch" role="group" aria-label="Score distribution view">
          <button type="button" aria-pressed={view === 'map'} onClick={() => setView('map')}>Block map</button>
          <button type="button" aria-pressed={view === 'bars'} onClick={() => setView('bars')}>Histogram</button>
        </div>
        {onSelectBins && labels.length > 0 && <fieldset className="score-brush"><legend>Score bands for this investigation</legend>
          <p>Drag across histogram bars or use the range controls to filter the numbers, scatter and review list.</p>
          <label>First band · {labels[lo]}<input type="range" min="0" max={labels.length - 1} value={lo}
            aria-valuetext={labels[lo]} onChange={e => selectRange(e.target.valueAsNumber, Math.max(e.target.valueAsNumber, hi))} /></label>
          <label>Last band · {labels[hi]}<input type="range" min="0" max={labels.length - 1} value={hi}
            aria-valuetext={labels[hi]} onChange={e => selectRange(Math.min(lo, e.target.valueAsNumber), e.target.valueAsNumber)} /></label>
        </fieldset>}
        {view === 'map' ? <ScoreDistribution histogram={histogram} scored={histogram.counts.reduce((a, b) => a + b, 0)} /> : <BarChart
          series={series}
          xTitle="Score ratio (score ÷ threshold)"
          yTitle="Payments"
          {...(onSelectBins && {layout: { dragmode: 'select', selectdirection: 'h', xaxis: { title: { text: 'Score ÷ cutoff' } }, yaxis: { title: { text: 'Payments' } } },
            onSelectPoints: event => {
              const bins = [...new Set((event?.points || []).map(p => p.pointIndex ?? p.pointNumber).filter(Number.isInteger))].sort((a, b) => a - b)
              if (bins.length) onSelectBins(bins.join(','))
            }})}
          showValues
          height={300}
          ariaLabel="Bar chart of saved payments by score ratio. Bars from 1 upwards are flagged. The risk level list below gives the totals."
          fileName="fraudlens-overview-score-ratio"
        />}
        <div>
          <h3 className="overview-subtitle">By risk level</h3>
          <RiskComposition counts={byRiskLevel} />
        </div>
      </div>
    </Panel>
  )
}
