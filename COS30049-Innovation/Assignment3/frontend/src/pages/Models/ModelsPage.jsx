/**
 * ModelsPage.jsx - "Models" (route /models): every model of the chosen
 * dataset with its Assignment 2 metrics, a grouped bar chart, and a heat map of test F1
 * for its held-out and validation splits.
 *
 * The page loads everything once through modelsData.js and passes plain props to its
 * children. The chosen dataset lives in the URL (?dataset=), so a link opens the same view.
 * Datasets are never combined: the table, chart and facts always show ONE dataset, and the
 * heat map uses the selected portfolio's validation and test splits.
 */
import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import Tabs from '../../components/Tabs.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Button from '../../components/Button.jsx'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import { formatPercent } from '../../lib/format.js'
import Skeleton from '../../components/Skeleton.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { loadChoice, saveChoice } from '../../lib/preferences.js'
import F1HeatMap from './F1HeatMap.jsx'
import FactsPanel from './FactsPanel.jsx'
import MetricsChart from './MetricsChart.jsx'
import { loadModelOverview } from './modelsData.js'
import ModelsTable from './ModelsTable.jsx'
import { useReportPortfolio } from '../../layout/PortfolioScope.jsx'
import { useAuth } from '../../auth/AuthContext.jsx'
import './models.css'

/**
 * @returns {JSX.Element}
 */
const views = [
  { id: 'performance', label: 'Model performance' },
  { id: 'facts', label: 'Portfolio facts' },
  { id: 'map', label: 'F1 heat map' },
]
const summaryMetrics = [
  { key: 'precision', label: 'Test precision', meaning: 'Share of flags that were fraud' },
  { key: 'recall', label: 'Test recall', meaning: 'Share of known fraud flagged' },
]

export default function ModelsPage() {
  const [params, setParams] = useSearchParams()
  const overview = useAsync(({ signal }) => loadModelOverview({ signal }), [])
  const datasets = overview.data
  const view = views.find(item => item.id === params.get('view'))?.id || 'performance'

  // Use the same portfolio order as Check, Queue and Overview.
  const { user } = useAuth()
  const wanted = params.get('dataset') || loadChoice(user.id).dataset
  const selected = datasets?.find(d => d.key === wanted) || datasets?.find(d => d.key === 'xente') || datasets?.[0]
  const selectedKey = selected?.key
  useEffect(() => {
    if (selectedKey && loadChoice(user.id).dataset !== selectedKey) {
      saveChoice({ dataset: selectedKey, model: null }, user.id)
    }
  }, [selectedKey, user.id])

  useReportPortfolio(selected?.name, selected?.key)
  const finalModel = selected?.models.find((model) => model.key === selected.finalModel)

  /** Select a dataset (from the picker or a heat map cell). `replace` keeps the back button useful. */
  function selectDataset(key, nextView = view) {
    setParams(nextView === 'performance' ? { dataset: key } : { dataset: key, view: nextView }, { replace: true })
  }

  return (
    <div className="page">
      <PageHeader
        back={selected && { to: `/visualization?dataset=${selected.key}&view=benchmarks`, label: 'Model benchmarks' }}
        title="Models"
        description="Inspect the final model and compare how each model performed on held-out data."
      />

      {overview.error && <ErrorState error={overview.error} onRetry={overview.reload} title="The model results could not be loaded" />}

      {overview.loading && (
        <div className="stack" aria-busy="true" aria-label="Loading model results">
          <Skeleton height="10rem" />
          <Skeleton height="16rem" />
          <Skeleton height="20rem" />
        </div>
      )}

      {datasets?.length === 0 && <EmptyState title="No model results available" message="Model evaluations appear here when a research portfolio is available." />}
      {selected && (
        <div className="stack">
          <div className="models-filter">
            <DatasetSelect datasets={datasets} value={selected.key} onChange={selectDataset} showHelp={false} />
          </div>
          {finalModel && (
            <section className="models-default" aria-label={`Default model for ${selected.name}`}>
              <div>
                <p className="models-default__label">Default model for {selected.name}</p>
                <h2>{finalModel.name}</h2>
                <div className="models-default__actions">
                  <Button variant="primary" to={`/check?${new URLSearchParams({ dataset: selected.key, model: finalModel.key })}`} size="sm">
                    Check a payment
                  </Button>
                  <Button to={`/thresholds?${new URLSearchParams({ dataset: selected.key, model: finalModel.key })}`} size="sm" variant="ghost">
                    Explore cutoff
                  </Button>
                </div>
              </div>
              <dl>
                {summaryMetrics.map(({ key, label, meaning }) => {
                  const value = finalModel.test?.[key]
                  return <div key={key}>
                    <dt>{label}</dt>
                    <dd>{formatPercent(value)}
                      {Number.isFinite(value) && <span className="models-default__meter" aria-hidden="true">
                        <span style={{ width: `${value * 100}%` }} />
                      </span>}
                    </dd>
                    <dd className="models-default__meaning">{meaning}</dd>
                  </div>
                })}
              </dl>
            </section>
          )}
          <Tabs tabs={views} value={view} label="Model research views" onChange={next => selectDataset(selected.key, next)}>
            {view === 'performance' && <div className="stack"><MetricsChart dataset={selected} /><ModelsTable dataset={selected} /></div>}
            {view === 'facts' && <FactsPanel dataset={selected} />}
            {view === 'map' && <F1HeatMap dataset={selected} />}
          </Tabs>
        </div>
      )}
    </div>
  )
}
