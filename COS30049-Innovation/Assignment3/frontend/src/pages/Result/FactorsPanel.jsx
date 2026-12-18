import { useMemo } from 'react'
import Select from '../../components/Select.jsx'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { formatScoreChange } from '../../lib/format.js'
import { factorEffect } from './factorScores.js'

function signed(factor, kind) {
  return (factor.direction === 'lowered' ? '−' : '+') + formatScoreChange(Math.abs(factor.delta), kind)
}

const DIRECTIONS = [
  { key: 'all', label: 'All' }, { key: 'raised', label: 'Raised' }, { key: 'lowered', label: 'Lowered' },
]

export default function FactorsPanel({ prediction, selectedField, onSelect, direction, onDirectionChange }) {
  const { factors, score_kind: kind } = prediction
  const sorted = useMemo(() => [...(factors || [])].sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta)), [factors])
  const visible = useMemo(() => sorted.filter(f => direction === 'all' || f.direction === direction), [sorted, direction])
  const colors = useChartColors()
  const factorKey = visible.find(f => f.field === selectedField)?.field
  const { data, layout } = useMemo(() => {
    const multiplier = kind === 'probability' ? 100 : 1
    const span = (Math.abs(sorted[0]?.delta || 0) || 1) * multiplier * 1.12
    return {
      data: [{
        type: 'bar', orientation: 'h',
        x: visible.map(f => factorEffect(f) * multiplier), y: visible.map(f => f.field),
        customdata: visible.map(f => f.field),
        text: visible.map(f => f.label + ' · ' + f.direction + ' ' + signed(f, kind)),
        textposition: 'none', hovertemplate: '%{text}<extra></extra>',
        marker: {
          color: visible.map(f => colors.series[f.direction === 'raised' ? 0 : 1]),
          pattern: { shape: visible.map(f => f.direction === 'lowered' ? '/' : ''), solidity: .35 },
          line: { color: colors.ink, width: visible.map(f => f.field === factorKey ? 2 : 0) },
        },
      }],
      layout: {
        showlegend: false, bargap: .42,
        xaxis: { range: [-span, span], zeroline: true, zerolinewidth: 2,
          title: { text: kind === 'probability' ? 'Score change (percentage points)' : 'Change in model score', standoff: 8 } },
        yaxis: { type: 'category', categoryorder: 'array', categoryarray: visible.map(f => f.field),
          autorange: 'reversed', tickmode: 'array', tickvals: visible.map(f => f.field),
          ticktext: visible.map(f => f.label.length > 18 ? f.label.slice(0, 16) + '…' : f.label), automargin: true },
        margin: { l: 12, r: 22, t: 12, b: 52 },
        uirevision: direction,
      },
    }
  }, [colors, sorted, visible, kind, factorKey, direction])

  return (
    <section className="factor-impact" aria-label="What moved the score">
      {sorted.length > 0 ? (
        <>
          {sorted.some(f => f.direction === 'raised') && sorted.some(f => f.direction === 'lowered') && (
            <div className="factor-directions" role="group" aria-label="Filter factors by direction">
              {DIRECTIONS.map(item => (
                <button key={item.key} type="button" aria-pressed={direction === item.key} onClick={() => {
                  onDirectionChange(item.key)
                  const next = sorted.filter(f => item.key === 'all' || f.direction === item.key)
                  if (!next.some(f => f.field === selectedField)) onSelect(next[0].field)
                }}>
                  {item.label}
                </button>
              ))}
            </div>
          )}
          <PlotlyChart data={data} layout={layout} height={100 + visible.length * 43}
            onPointClick={point => onSelect(point.customdata)}
            ariaLabel="Change in score by payment input, strongest first. Choose a bar or select a factor below to inspect the comparison."
            fileName={`fraudlens-result-${prediction.id}-factors`} />
          <div className="factor-inspector">
            <Select label="Inspect a factor" value={factorKey ?? ''} onChange={onSelect} placeholder="Choose a factor"
              options={visible.map(f => ({ value: f.field, label: f.label + ' · ' + f.direction + ' ' + signed(f, kind) }))} />
          </div>
          <p className="muted text-sm factor-note">The model tested each input separately. Interactions can change their combined effect. Assessing customer intent requires other evidence.</p>
        </>
      ) : <p className="muted">This result has no recorded factor comparisons.</p>}
    </section>
  )
}
