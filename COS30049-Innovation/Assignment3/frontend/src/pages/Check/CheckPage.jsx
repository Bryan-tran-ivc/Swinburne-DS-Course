import { Activity, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import ModelPicker from '../../components/ModelPicker.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import Tabs from '../../components/Tabs.jsx'
import { useDatasetChoice } from '../../hooks/useDatasetChoice.js'
import LiveMonitor from '../Monitor/LiveMonitor.jsx'
import ModelInsights from './ModelInsights.jsx'
import PaymentForm from './PaymentForm.jsx'
import RecentChecks from './RecentChecks.jsx'
import './check.css'
import './intake-header.css'

const MODES = [
  { id: 'single', label: 'Single payment' },
  { id: 'live', label: 'Live monitor' },
]

export default function CheckPage() {
  const [params, setParams] = useSearchParams()
  const [insightsOpen, setInsightsOpen] = useState(false)
  const live = params.get('mode') === 'live'
  const { catalog, datasets, dataset, modelKey } = useDatasetChoice({
    dataset: params.get('dataset'),
    model: params.get('model'),
    withModel: true,
    rememberModel: !live,
  })
  const modelName = dataset?.models.find((model) => model.key === modelKey)?.name || modelKey
  const sample = Number.parseInt(params.get('sample'), 10)
  const sampleId = sample > 0 ? sample : null

  function updateChoice(changes, replace = true) {
    const next = new URLSearchParams(params)
    // Pin the resolved selection so switching modes also works when the choices came from storage.
    const selection = dataset ? { dataset: dataset.key, model: modelKey } : {}
    for (const [key, value] of Object.entries({ ...selection, ...changes })) {
      if (value == null) next.delete(key)
      else next.set(key, value)
    }
    setParams(next, { replace })
  }

  return (
    <div className="page intake-page">
      <PageHeader
        title="Check a payment"
        illustration="payment"
        description="Score a payment or replay recorded payments with the selected model."
      />
      <Tabs
        tabs={MODES}
        label="Payment workflow"
        value={live ? 'live' : 'single'}
        onChange={(mode) => {
          if ((mode === 'live') !== live) updateChoice({ mode: mode === 'live' ? 'live' : null }, false)
        }}
      >
        {catalog.error && <ErrorState error={catalog.error} onRetry={catalog.reload} title="The portfolios could not be loaded" />}
        {catalog.loading && <Skeleton height="12rem" />}
        {datasets?.length === 0 && <EmptyState title="No portfolios available" message="A portfolio with a trained model is needed to score payments." />}
        {dataset && modelKey && (
          <div className="stack">
            <details className="check-config">
              <summary>
                <span className="check-config__icon"><Icon name="thresholds" size={21} /></span>
                <span className="check-config__choice">
                  <span className="check-config__label">Scoring setup</span>
                  <strong>{dataset.name}</strong>
                  <span className="check-config__model">{modelName}</span>
                </span>
                <span className="check-config__toggle">Change <Icon name="chevronDown" size={16} /></span>
              </summary>
              <div className="check-config__body layout-2">
                <DatasetSelect datasets={datasets} value={dataset.key} showHelp={false}
                  onChange={(key) => updateChoice({ dataset: key, model: null, sample: null })} />
                <ModelPicker dataset={dataset} value={modelKey} onChange={(model) => updateChoice({ model })} />
              </div>
              <p className="text-sm muted check-config__hint">Changing portfolios clears the payment form. Changing the portfolio or model resets the replay.</p>
            </details>
            <Activity mode={live ? 'hidden' : 'visible'}>
              <div className="layout-main-side check-layout">
                <PaymentForm
                  key={dataset.key}
                  dataset={dataset}
                  modelKey={modelKey}
                  sampleId={sampleId}
                  onSampleChange={(id) => updateChoice({ sample: id })}
                />
                <aside aria-label="Recent checks and model performance" className="stack">
                  <RecentChecks dataset={dataset} />
                  <div className="check-insights">
                    <button
                      type="button" className="check-insights__toggle" aria-expanded={insightsOpen}
                      aria-controls="check-model-insights" onClick={() => setInsightsOpen(!insightsOpen)}
                    >
                      <Icon name="models" size={19} /> Model performance <Icon name="chevronDown" size={16} />
                    </button>
                    <div id="check-model-insights" hidden={!insightsOpen}>
                      {insightsOpen && <ModelInsights dataset={dataset} modelKey={modelKey} />}
                    </div>
                  </div>
                </aside>
              </div>
            </Activity>
            <Activity mode={live ? 'visible' : 'hidden'}>
              <LiveMonitor dataset={dataset} modelKey={modelKey} />
            </Activity>
          </div>
        )}
      </Tabs>
    </div>
  )
}
