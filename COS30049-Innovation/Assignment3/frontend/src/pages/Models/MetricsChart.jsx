/**
 * MetricsChart.jsx - rank models on a held-out metric or compare several metrics together.
 *
 * Showing only some metrics makes the chart easier to read when ten models sit side by
 * side. A model with no value for a metric simply has no bar (the table says why).
 *
 * On a phone the bars lie down (models on the vertical axis): ten long model names do not fit under
 * vertical bars at 390 px and were cut off.
 */
import { useState } from 'react'
import BarChart from '../../components/charts/BarChart.jsx'
import MetricRange from '../../components/design/MetricRange.jsx'
import Checkbox from '../../components/Checkbox.jsx'
import Panel from '../../components/Panel.jsx'
import Select from '../../components/Select.jsx'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'

/** The metrics that can be shown. `key` is the field of `model.test`. */
const METRICS = [
  { key: 'f1', label: 'F1', meaning: 'F1 balances the share of flags that were correct with the share of known fraud caught.' },
  { key: 'precision', label: 'Precision', meaning: 'Precision is the share of flagged payments that were confirmed fraud.' },
  { key: 'recall', label: 'Recall', meaning: 'Recall is the share of known fraudulent payments the model flagged.' },
  { key: 'pr_auc', label: 'PR-AUC', meaning: 'PR-AUC summarizes precision and recall across the available thresholds.' },
]
const VIEWS = [
  ...METRICS.map(({ key, label }) => ({ value: key, label })),
  { value: 'grouped', label: 'Multiple metrics together' },
  { value: 'split', label: 'Validation vs. held-out test' },
]

function SplitComparison({ dataset }) {
  const [choice, setChoice] = useState(() => {
    const comparable = dataset.models.filter(model => METRICS.some(({ key }) =>
      Number.isFinite(model.validation?.[key]) && Number.isFinite(model.test?.[key])))
    return (comparable.find(model => model.key === dataset.finalModel) ?? comparable[0])?.key ?? dataset.finalModel
  })
  const model = dataset.models.find(item => item.key === choice) ?? dataset.models[0]
  if (!model) return <p className="muted">This portfolio has no scoring models.</p>
  return (
    <div className="stack">
      <Select label="Model to compare" value={model.key} onChange={setChoice}
        options={dataset.models.map(item => ({ value: item.key, label: item.name }))} />
      <MetricRange firstLabel="Validation" secondLabel="Held-out test" rows={METRICS.map(({ key, label }) => ({
        label, first: model.validation?.[key], second: model.test?.[key],
      }))} />
    </div>
  )
}

/**
 * @param {object} props
 * @param {object} props.dataset - normalised dataset (see modelsData.js)
 * @returns {JSX.Element}
 */
export default function MetricsChart({ dataset }) {
  const [view, setView] = useState('f1')
  const [shown, setShown] = useState({ precision: true, recall: true, f1: true, pr_auc: false })
  const narrow = useNarrowScreen()
  const metric = METRICS.find((item) => item.key === view)
  const ranked = metric
    ? dataset.models.filter((model) => Number.isFinite(model.test?.[view])).sort((a, b) => b.test[view] - a.test[view])
    : []
  const names = dataset.models.map((m) => (m.isFinal ? `${m.name} (final)` : m.name))
  const series = METRICS.filter((metric) => shown[metric.key]).map((metric) => {
    const values = dataset.models.map((m) => (m.test && m.test[metric.key] != null ? m.test[metric.key] : null))
    // Horizontal bars list the first category at the bottom, so reverse both to keep the table's order top to bottom.
    return narrow
      ? { name: metric.label, x: [...values].reverse(), y: [...names].reverse() }
      : { name: metric.label, x: names, y: values }
  })

  return (
    <Panel
      title="Model performance"
      subtitle={view === 'split' ? `Compare the same model across two evaluation samples for ${dataset.name}.` : `Held-out test results for ${dataset.name}.`}
      actions={<Select label="Compare by" value={view} options={VIEWS} onChange={setView} />}
    >
      {view === 'split' && <SplitComparison key={dataset.key} dataset={dataset} />}
      {metric && (
        <>
          <p className="model-ranking__help">{metric.meaning} Scores run from 0 to 1. Higher is better.</p>
          {ranked.length > 0 && (
            <ol className="model-ranking" aria-label={`Models ranked by test ${metric.label}, highest first`}>
              {ranked.map((model) => (
                <li key={model.key} className={model.isFinal ? 'model-ranking__default' : undefined}>
                  <span className="model-ranking__name">{model.name} {model.isFinal && <small>Default</small>}</span>
                  <span aria-hidden="true" className="model-ranking__track"><span style={{ width: `${model.test[view] * 100}%` }} /></span>
                  <strong>{model.test[view].toFixed(3)}</strong>
                </li>
              ))}
            </ol>
          )}
          {ranked.length < dataset.models.length && (
            <p className="muted text-sm">Test {metric.label} was recorded for {ranked.length} of {dataset.models.length} models.</p>
          )}
          {dataset.models.length === 0 && <p className="muted">This portfolio has no scoring models.</p>}
        </>
      )}
      {view === 'grouped' && (
        <>
          <fieldset className="metric-toggles">
            <legend className="visually-hidden">Metrics shown in the chart</legend>
            {METRICS.map((metric) => (
              <Checkbox
                key={metric.key}
                label={metric.label}
                checked={shown[metric.key]}
                onChange={(checked) => setShown((current) => ({ ...current, [metric.key]: checked }))}
              />
            ))}
          </fieldset>
          <BarChart
            series={series}
            orientation={narrow ? 'h' : 'v'}
            xTitle={narrow ? 'Test score (0 to 1)' : 'Model'}
            yTitle={narrow ? 'Model' : 'Test score (0 to 1)'}
            height={narrow ? 120 + dataset.models.length * 22 * Math.max(series.length, 1) : 380}
            isEmpty={series.length === 0}
            emptyMessage="Tick at least one metric to draw the chart."
            ariaLabel={`Grouped bar chart of test metrics for ${dataset.models.length} models of ${dataset.name}. The results table lists the same numbers.`}
            fileName="fraudlens-model-metrics"
          />
        </>
      )}
    </Panel>
  )
}
