/**
 * OverviewBody.jsx - the Overview page for one dataset: headline, controls, numbers, charts.
 *
 * The headline is written from the data ("4 high-risk payments are waiting for review"),
 * because that is what an analyst opening the page wants to know first. The page says it
 * in words before it shows any chart.
 *
 * This component owns the page's data and its filters; each panel it renders is a small
 * presentation component that receives plain props.
 *
 * Filters and how they reach the panels:
 *   source        server-side: sent to /api/analytics/overview
 *   time range    server-side (from, to). It is set by dragging on the line chart, and
 *                 then applies to every other panel too. The line chart keeps the FULL
 *                 timeline (a second request) so the analyst can still see where the
 *                 zoomed window sits.
 *   category      selecting a bar filters the amount chart locally. Every point carries its category.
 *
 * Refreshing never blanks the page: useKeepPrevious shows the last data while the new
 * data loads, with a small "Updating" note.
 */
import { useState } from 'react'
import { getOverview } from '../../api/analytics.js'
import { listPredictions } from '../../api/predictions.js'
import { useWorkspacePreferences } from '../../preferences/WorkspacePreferences.jsx'
import Chip from '../../components/Chip.jsx'
import Button from '../../components/Button.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { useAutoRefresh } from '../../hooks/useAutoRefresh.js'
import { useKeepPrevious } from '../../hooks/useKeepPrevious.js'
import CategoryPanel from './CategoryPanel.jsx'
import CategoryAnalysis from './CategoryAnalysis.jsx'
import FirstRun from './FirstRun.jsx'
import PendingReviews from './PendingReviews.jsx'
import KpiRow from './KpiRow.jsx'
import OverviewHero from './OverviewHero.jsx'
import OverviewToolbar from './OverviewToolbar.jsx'
import ScatterPanel from './ScatterPanel.jsx'
import ReviewPatterns from './ReviewPatterns.jsx'
import ScorePanel from './ScorePanel.jsx'
import TrendPanel from './TrendPanel.jsx'
import PortfolioBenchmarks from './PortfolioBenchmarks.jsx'
import Notice from '../../components/Notice.jsx'
import { paramsFromFilters } from '../Queue/queueQuery.js'

/** Seconds between automatic refreshes. */
const REFRESH_MS = 10000
/** Rows of the high-risk table; the server is asked for exactly this many (the queue lists the rest). */
const REVIEW_ROWS = 10

/**
 * @param {object} props
 * @param {object} props.dataset - catalog entry of the chosen dataset
 * @param {Array<object>} props.datasets - every dataset, for the chooser
 * @param {(key: string) => void} props.onDatasetChange
 * @returns {JSX.Element}
 */
export default function OverviewBody({ dataset, datasets, onDatasetChange, view, investigation, updateInvestigation }) {
  const { source = '', range = null, categoryField = '', reviewRisk = 'high' } = investigation
  const [category, setCategory] = useState(null) // {field, value} or null
  const { pins } = useWorkspacePreferences()
  const [exploring, setExploring] = useState(Boolean(investigation.scoreBins) || ['bands','both'].includes(pins))
  const scoreBins = view === 'dashboard' ? investigation.scoreBins || '' : ''
  const [auto, setAuto] = useState(false)
  const [updatedAt, setUpdatedAt] = useState(null)

  const from = range ? range.from : ''
  const to = range ? range.to : ''

  // The main request: every panel except the full timeline.
  const overview = useAsync(
    async ({ signal }) => {
      const result = await getOverview({ dataset: dataset.key, source, from, to, category_field: categoryField, score_bins: scoreBins }, { signal })
      if (!signal.aborted) setUpdatedAt(new Date())
      return { ...result, scope: { source, from, to, score_bins: scoreBins } }
    },
    [dataset.key, source, from, to, categoryField, scoreBins],
  )
  // The full timeline, only needed while zoomed.
  const timeline = useAsync(
    ({ signal }) => getOverview({ dataset: dataset.key, source, category_field: categoryField }, { signal }),
    [dataset.key, source, categoryField],
    { enabled: range !== null && view === 'charts' },
  )
  // The overview table requests its own total so pagination never changes the number awaiting review.
  const reviewFilters = { risk_level: reviewRisk, status: 'new', source, from, to, score_bins: scoreBins }
  const reviewQuery = paramsFromFilters(reviewFilters, dataset.key).toString()
  const pendingReviews = useAsync(
    async ({ signal }) => {
      const page = await listPredictions({ dataset: dataset.key, ...reviewFilters, sort: 'created_at', order: 'desc', page_size: REVIEW_ROWS }, { signal })
      return { ...page, query: reviewQuery }
    },
    [reviewQuery],
    { enabled: view === 'dashboard' },
  )

  const data = useKeepPrevious(overview.data)
  const fullTimeline = useKeepPrevious(timeline.data)
  const lastReviews = useKeepPrevious(pendingReviews.data)
  const reviews = lastReviews?.query === reviewQuery ? lastReviews : null
  const updating = overview.loading && data !== null

  /** Reload every request (button and timer). */
  function refresh() {
    overview.reload()
    timeline.reload()
    pendingReviews.reload()
  }
  useAutoRefresh(refresh, auto, REFRESH_MS)

  const filtersActive = source !== '' || range !== null || categoryField !== '' || Boolean(scoreBins)

  /** Clear every filter in one go. */
  function clearFilters() {
    updateInvestigation({ source: '', range: null, categoryField: '', selection: null, minimum: '1', scoreBins: '' })
    setCategory(null)
  }

  function changeField(field) {
    updateInvestigation({ categoryField: field, selection: null })
    setCategory(null)
  }

  const empty = data ? data.kpis.scored === 0 : false

  // The queue link carries the same filters as this page, so its list matches the headline's count.
  function queueLink(filters = {}) {
    return '/queue?' + paramsFromFilters({ ...data?.scope, ...filters }, dataset.key)
  }

  const header = view === 'dashboard' && (
    <OverviewHero dataset={dataset} kpis={data?.kpis} filtersActive={filtersActive} queueLink={queueLink({ risk_level: 'high', status: 'new' })} />
  )
  const toolbar = (
    <OverviewToolbar
      datasets={datasets}
      datasetKey={dataset.key}
      onDatasetChange={onDatasetChange}
      source={source}
      onSourceChange={(value) => {
        updateInvestigation({ source: value })
        setCategory(null)
      }}
      range={range}
      onResetZoom={() => updateInvestigation({ range: null })}
      auto={auto}
      onAutoChange={setAuto}
      onRefresh={refresh}
      refreshing={updating}
      updatedAt={updatedAt}
      refreshSeconds={REFRESH_MS / 1000}
    />
  )

  if (overview.error && !data) {
    return (
      <>
        {header}
        <div className="stack">
          {toolbar}
          <ErrorState error={overview.error} onRetry={overview.reload} title="The overview could not be loaded" />
        </div>
      </>
    )
  }
  if (!data) {
    return (
      <>
        {header}
        <div className="stack" aria-busy="true" aria-label="Loading the overview">
          {toolbar}
          <Skeleton height="6rem" />
          <Skeleton height="20rem" />
        </div>
      </>
    )
  }

  if (view === 'categories' || (empty && !filtersActive)) {
    return (
      <>
        {header}
        <div className="stack">
          {toolbar}
          {overview.error && <ErrorState error={overview.error} onRetry={overview.reload} title="The overview could not be refreshed" />}
          {view === 'categories' && (
            <CategoryAnalysis data={data} chosenField={categoryField} onFieldChange={changeField}
              investigation={investigation} updateInvestigation={updateInvestigation} />
          )}
          {view === 'charts' && <>
            <Notice title="No saved payments yet">
              <p>Score a payment or upload a CSV to see this portfolio’s activity. The charts below use the model’s original evaluation data.</p>
              <div className="row">
                <Button size="sm" to={`/check?dataset=${dataset.key}`}>Check a payment</Button>
                <Button size="sm" to={`/queue?dataset=${dataset.key}&upload=1`}>Upload CSV</Button>
              </div>
            </Notice>
            <PortfolioBenchmarks dataset={dataset} />
          </>}
          {view === 'dashboard' && <FirstRun dataset={dataset} />}
        </div>
      </>
    )
  }

  return (
    <>
      {header}
      <div className="stack" aria-busy={updating || undefined}>
        {toolbar}
        {overview.error && <ErrorState error={overview.error} onRetry={overview.reload} title="The overview could not be refreshed" />}
        {view === 'dashboard' && <KpiRow kpis={data.kpis} allLink={queueLink()} flaggedLink={queueLink({ flagged: 'true' })} />}
        {view === 'dashboard' && <>
          {['activity','both'].includes(pins) && <TrendPanel datasetKey={dataset.key} timeseries={data.timeseries} range={range}
            onZoom={r => updateInvestigation({ range:r })} onResetZoom={() => updateInvestigation({range:null})} />}
          <div className="row"><Button icon={exploring ? 'chevronUp' : 'chevronDown'} aria-expanded={exploring} aria-controls="overview-score-bands" onClick={() => setExploring(!exploring)}>
              {exploring ? 'Hide score bands' : 'Explore score bands'}
            </Button>
            {scoreBins && <Chip removeLabel="Clear score selection" onRemove={() => updateInvestigation({ scoreBins: '' })}>
              {scoreBins.split(',').length} {scoreBins.includes(',') ? 'bands selected' : 'band selected'}
            </Chip>}
          </div>
          <div id="overview-score-bands" hidden={!exploring}>{exploring && <div className="stack">
            <ScorePanel histogram={data.brush_histogram || data.score_histogram} byRiskLevel={data.by_risk_level}
              selectedBins={scoreBins} onSelectBins={bins => updateInvestigation({ scoreBins: bins, reviewRisk: '' })} />
            {dataset.key !== 'baf' && <ScatterPanel dataset={dataset} points={data.scatter} />}
          </div>}</div>
        </>}
        {empty ? (
          <div className="panel overview-nomatch">
            <p>
              <strong>Nothing matches these filters.</strong> Try a wider time range or another source.
            </p>
            <Button onClick={clearFilters}>Clear filters</Button>
          </div>
        ) : view === 'dashboard' ? (
          <PendingReviews
            items={reviews?.items ?? []}
            total={reviews?.total ?? 0}
            loading={pendingReviews.loading && !reviews}
            error={pendingReviews.error}
            onRetry={pendingReviews.reload}
            risk={reviewRisk}
            onRiskChange={risk => updateInvestigation({ reviewRisk: risk })}
            queueLink={'/queue?' + reviewQuery}
          />
        ) : (
          <>
            <TrendPanel
              datasetKey={dataset.key}
              timeseries={range && fullTimeline ? fullTimeline.timeseries : data.timeseries}
              range={range}
              onZoom={(nextRange) => updateInvestigation({ range: nextRange })}
              onResetZoom={() => updateInvestigation({ range: null })}
            />
            <ReviewPatterns dataset={dataset} source={source} from={from} to={to} revision={updatedAt} />
            <div className={data.by_category ? 'layout-2 overview-pair' : 'stack'}>
              {data.by_category && <CategoryPanel
                byCategory={data.by_category}
                categoryFields={data.category_fields}
                chosenField={categoryField}
                onFieldChange={changeField}
                category={category}
                onCategoryChange={setCategory}
                datasetName={dataset.name}
              />}
              <ScorePanel histogram={data.score_histogram} byRiskLevel={data.by_risk_level} scored={data.kpis.scored} />
            </div>
            {dataset.key !== 'baf' && <ScatterPanel
              dataset={dataset}
              points={data.scatter}
              category={category}
              onClearCategory={() => setCategory(null)}
            />}
          </>
        )}
      </div>
    </>
  )
}
