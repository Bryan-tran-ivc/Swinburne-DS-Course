import { useState } from 'react'
import { previewScenario } from '../../api/predictions.js'
import { useKeepPrevious } from '../../hooks/useKeepPrevious.js'
import { useAsync } from '../../hooks/useAsync.js'
import { useDebouncedValue } from '../../hooks/useDebouncedValue.js'
import AnimatedScore from '../../components/AnimatedScore.jsx'
import Button from '../../components/Button.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Panel from '../../components/Panel.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { formatScore, formatScoreChange } from '../../lib/format.js'

function Waterfall({ scenario, prediction }) {
  const colors = useChartColors()
  const probability = prediction.score_kind === 'probability'
  const unit = probability ? 'Score (%)' : 'Model score'
  const steps = scenario.steps
  const labels = ['Typical inputs', ...steps.map(s => s.label), 'Scenario score']
  const values = [scenario.reference_score, ...steps.map(s => s.delta), 0]
  return <>
    <h3>How the model reached this score</h3>
    <p className="muted">Start with the model’s score for typical training inputs. Each step restores inputs from this case. The order can affect individual steps.</p>
    <PlotlyChart height={320} fileName={`fraudlens-${prediction.id}-waterfall`}
      ariaLabel="Waterfall of model scores. The ordered values are listed below."
      data={[{ type: 'waterfall', orientation: 'h', y: labels, x: values.map(v => probability ? 100 * v : v),
        measure: ['absolute', ...steps.map(() => 'relative'), 'total'],
        increasing: { marker: { color: colors.series[0] } }, decreasing: { marker: { color: colors.series[1] } },
        totals: { marker: { color: colors.ink } }, connector: { line: { color: colors.soft, dash: 'dot' } },
        hovertemplate: '%{y}<br>%{x:.3g}<extra></extra>' }]}
      layout={{ showlegend: false, yaxis: { autorange: 'reversed', automargin: true }, xaxis: { title: { text: unit } } }} />
    <details><summary>Read waterfall values</summary><ol>
      <li>Typical inputs · {formatScore(scenario.reference_score, prediction.score_kind)}</li>
      {steps.map((step, i) => <li key={i}>{step.label} · {step.delta > 0 ? '+' : ''}{formatScoreChange(step.delta, prediction.score_kind)}</li>)}
      <li>Scenario score · {formatScore(scenario.score, prediction.score_kind)}</li>
    </ol></details>
  </>
}

export default function ScenarioPanel({ prediction, schema }) {
  const [open, setOpen] = useState(false)
  const [changes, setChanges] = useState({})
  const settled = useDebouncedValue(changes, 220)
  const ready = changes === settled
  const request = useAsync(({ signal }) => previewScenario(prediction.id, settled, { signal }),
    [prediction.id, settled], { enabled: open && ready })
  const data = useKeepPrevious(ready ? request.data : null)
  const pending = !ready || request.loading
  const rank = new Map(prediction.factors.map((f, i) => [f.field, i]))
  const fields = (schema.data?.fields || []).filter(f => ['number', 'integer'].includes(f.type)
    && [prediction.inputs[f.name], f.min, f.max].every(Number.isFinite) && f.min < f.max)
    .sort((a, b) => (rank.get(a.name) ?? 100) - (rank.get(b.name) ?? 100)).slice(0, 4)
  function change(name, value) {
    setChanges(previous => {
      const next = { ...previous, [name]: value }
      if (value === prediction.inputs[name]) delete next[name]
      return next
    })
  }
  return <Panel title="Explore a scenario" subtitle="Test the saved model and inspect its score waterfall. Scenario changes stay out of the review queue.">
    <Button aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close scenario' : 'Open model workbench'}</Button>
    {open && <div className="scenario stack">
      {schema.error && <ErrorState error={schema.error} onRetry={schema.reload} title="Input controls could not be loaded" />}
      {fields.map(f => {
        const value = changes[f.name] ?? prediction.inputs[f.name]
        return <label className="field" key={f.name}><span>{f.label}{f.unit && ` (${f.unit})`} <strong>{value}</strong></span>
          <input type="range" min={Math.min(f.min, prediction.inputs[f.name])} max={Math.max(f.max, prediction.inputs[f.name])}
            step={f.type === 'integer' ? 1 : 'any'} value={value} onChange={e => change(f.name, e.target.valueAsNumber)} />
        </label>
      })}
      {schema.data && fields.length === 0 && <p>This case has no adjustable numeric inputs. Its saved score can still be explored below.</p>}
      {Object.keys(changes).length > 0 && <Button onClick={() => setChanges({})}>Restore saved inputs</Button>}
      <div role="status">{pending ? (data ? 'Updating. Showing the previous scenario below.' : 'Calculating with the saved model…') : request.error ? 'The latest scenario could not be calculated.' : data &&
        <p className="scenario-score" key={data.score}>Saved {formatScore(prediction.score, prediction.score_kind)} → Scenario <strong><AnimatedScore from={prediction.score} score={data.score} kind={prediction.score_kind} /></strong>
          {' '}({data.score > prediction.score ? '+' : ''}{formatScoreChange(data.score - prediction.score, prediction.score_kind)}) <RiskBadge level={data.risk_level} /></p>}</div>
      {ready && request.error && <ErrorState title="Scenario unavailable" error={request.error} onRetry={request.reload} />}
      {data && !request.error && <>
        <h3>Factors in this scenario</h3>
        {data.factors.length ? <ol>{data.factors.map(f => <li key={f.field}>{f.label} · {f.direction} the score by {formatScoreChange(Math.abs(f.delta), prediction.score_kind)}</li>)}</ol> : <p>No individual swap materially changed the score.</p>}
        <Waterfall prediction={prediction} scenario={data} />
      </>}
    </div>}
  </Panel>
}
