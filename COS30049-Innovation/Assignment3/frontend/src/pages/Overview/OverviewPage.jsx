/**
 * OverviewPage.jsx - "Overview" (route /): the analyst's dashboard for
 * ONE dataset, drawn from the results saved so far.
 *
 * This file only chooses the dataset (URL first, then the browser's remembered choice,
 * see useDatasetChoice) and hands it to OverviewBody. OverviewBody is created with
 * `key={dataset}`, so switching dataset throws away every filter, zoom and category
 * choice: a filter that made sense for one dataset must never leak into another, and
 * datasets are never mixed.
 */
import { useRef } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import { useDatasetChoice } from '../../hooks/useDatasetChoice.js'
import OverviewBody from './OverviewBody.jsx'
import OverviewHero from './OverviewHero.jsx'
import PortfolioBenchmarks from './PortfolioBenchmarks.jsx'
import './overview.css'

/**
 * @returns {JSX.Element}
 */
export default function OverviewPage({ visualization = false }) {
  const [params, setParams] = useSearchParams()
  const { state, key: historyKey } = useLocation()
  const pendingChange = useRef(null)
  const requested = params.get('view')
  const view = visualization ? (['categories', 'benchmarks'].includes(requested) ? requested : 'charts') : 'dashboard'
  const { catalog, datasets, dataset } = useDatasetChoice({ dataset: params.get('dataset') })
  const chartHeader = visualization && <PageHeader title="Visualization" illustration="visualization"
    description="Explore payment activity and risk by portfolio, or compare models against held-out data." />

  // The header can render before the portfolio's activity is available.
  if (!dataset) {
    return (
      <div className="page overview-page">
        {chartHeader || <OverviewHero />}
        {catalog.error && <ErrorState error={catalog.error} onRetry={catalog.reload} title="The portfolios could not be loaded" />}
        {datasets?.length === 0 && <EmptyState title="No portfolios available" message="A research portfolio is needed to open an overview." />}
        {catalog.loading && (
          <div className="stack" aria-busy="true" aria-label="Loading portfolios">
            <Skeleton height="6rem" />
            <Skeleton height="8rem" />
          </div>
        )}
      </div>
    )
  }

  // Keep the investigation on this history entry. Back from a queue drill restores
  // these controls, while opening another portfolio starts a fresh investigation.
  const investigation = state?.overview?.dataset === dataset.key ? state.overview : {}
  function updateInvestigation(patch) {
    // Router renders can be deferred. Fold consecutive edits to this entry together.
    const previous = pendingChange.current?.key === historyKey ? pendingChange.current.overview : investigation
    const overview = { ...previous, ...patch, dataset: dataset.key }
    pendingChange.current = { key: historyKey, overview }
    const next = new URLSearchParams(params)
    next.set('dataset', dataset.key)
    setParams(next, {
      replace: true,
      preventScrollReset: true,
      state: { ...state, overview },
    })
  }
  const viewNavigation = visualization && (
    <nav className="overview-views" aria-label="Visualization views">
      {[['charts', 'Payment charts'], ['categories', 'Category analysis'], ['benchmarks', 'Model benchmarks']].map(([key, name]) => {
        const next = new URLSearchParams(params)
        if (key === 'charts') next.delete('view')
        else next.set('view', key)
        next.set('dataset', dataset.key)
        return <Link key={key} to={{ pathname: '/visualization', search: next.toString() }} state={state} aria-current={view === key ? 'page' : undefined}>{name}</Link>
      })}
    </nav>
  )
  function changeDataset(key) {
    const next = new URLSearchParams(params)
    next.set('dataset', key)
    setParams(next, { replace: true })
  }
  return (
    <div className="page overview-page">
      {chartHeader}
      {viewNavigation}
      {view === 'benchmarks' ? <div className="stack">
        <div className="overview-bar"><DatasetSelect datasets={datasets} value={dataset.key} onChange={changeDataset} showHelp={false} /></div>
        <PortfolioBenchmarks dataset={dataset} />
      </div> : <OverviewBody
        key={dataset.key}
        dataset={dataset}
        datasets={datasets}
        view={view}
        investigation={investigation}
        updateInvestigation={updateInvestigation}
        onDatasetChange={changeDataset}
      />}
    </div>
  )
}
