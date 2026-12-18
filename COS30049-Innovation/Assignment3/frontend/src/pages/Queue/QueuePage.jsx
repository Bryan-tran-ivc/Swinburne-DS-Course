/**
 * QueuePage.jsx - "Review queue" (route /queue): every saved result of one
 * dataset, with filters, sorting, paging, a detail drawer, a CSV batch check and a CSV export.
 *
 * This page owns the data and the URL. The filters live in the address bar
 * (see queueQuery.js), so a view can be shared and the back button steps through the views
 * the analyst saw. The dataset comes from the URL, then the choice remembered by the other
 * pages. The table, filters, drawer and batch dialog are presentation components.
 *
 * Saving a review is OPTIMISTIC, like on the result page: the row changes at once and is
 * rolled back with a message if the server refuses. Changes are kept in `reviewOverrides`
 * so the row updates in place without reloading (and re-sorting) the whole page.
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { deletePrediction, exportPredictionsFile, listPredictions, saveReview } from '../../api/predictions.js'
import Button from '../../components/Button.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Panel from '../../components/Panel.jsx'
import Pagination from '../../components/Pagination.jsx'
import { useWorkspacePreferences } from '../../preferences/WorkspacePreferences.jsx'
import Modal from '../../components/Modal.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useToast } from '../../components/Toast.jsx'
import { refreshContestedReview, useReviewUndo } from '../../hooks/useReviewUndo.js'
import { useAsync } from '../../hooks/useAsync.js'
import { useDatasetChoice } from '../../hooks/useDatasetChoice.js'
import { useKeepPrevious } from '../../hooks/useKeepPrevious.js'
import { downloadFile } from '../../lib/csv.js'
import BatchModal from './BatchModal.jsx'
import QueueDrawer from './QueueDrawer.jsx'
import QueueFilters from './QueueFilters.jsx'
import QueueTable from './QueueTable.jsx'
import QueueComparison from './QueueComparison.jsx'
import { EMPTY_FILTERS, PAGE_SIZE, activeFilterCount, filterQuery, filtersFromParams, paramsFromFilters } from './queueQuery.js'
import './queue.css'
import '../Check/intake-header.css'

/**
 * @returns {JSX.Element}
 */
export default function QueuePage() {
  const [params, setParams] = useSearchParams()
  const { catalog, datasets, dataset } = useDatasetChoice({ dataset: params.get('dataset') })
  return <PortfolioQueue key={dataset?.key ?? ''} {...{ catalog, datasets, dataset, params, setParams }} />
}

// Portfolio changes (including browser history navigation) start a new list and comparison.
function PortfolioQueue({ catalog, datasets, dataset, params, setParams }) {
  const toast = useToast()
  const notifyReview = useReviewUndo()
  const [reviewVersion, setReviewVersion] = useState(0)
  const { userId, remember } = useWorkspacePreferences()
  const memoryKey = 'fraudlens.workspace.' + userId + '.queue.' + (dataset?.key || '')
  const filters = useMemo(() => {
    const explicit = [...params.keys()].some(k => k !== 'dataset' && k !== 'upload')
    if (!explicit && remember === 'on') {
      try { return filtersFromParams(new URLSearchParams(localStorage.getItem(memoryKey) || '')) } catch { /* private browser */ }
    }
    return filtersFromParams(params)
  }, [params, remember, memoryKey])
  useEffect(() => {
    if (!dataset || remember !== 'on') return
    const saved = paramsFromFilters({...filters, q:'', batch_id:'', page:1}, dataset.key)
    try { localStorage.setItem(memoryKey, saved.toString()) } catch { /* URL still holds this visit */ }
  }, [dataset, filters, remember, memoryKey])
  const datasetKey = dataset ? dataset.key : null
  const batchOpen = params.get('upload') === '1'

  const [selectedId, setSelectedId] = useState(null)
  const [initialStatus, setInitialStatus] = useState(null)
  const [shortcuts, setShortcuts] = useState(false)
  const [compareIds, setCompareIds] = useState([])
  const [comparisonOpen, setComparisonOpen] = useState(false)
  function toggleCompare(id) {
    setCompareIds(current => {
      if (current.includes(id)) return current.filter(value => value !== id)
      return current.length < 2 ? [...current, id] : current
    })
  }
  const [reviewOverrides, setReviewOverrides] = useState({}) // id -> review shown instead of the loaded one
  const [exporting, setExporting] = useState(false)

  const list = useAsync(
    ({ signal }) =>
      listPredictions(
        { ...filterQuery(filters, datasetKey), sort: filters.sort, order: filters.order, page: filters.page, page_size: PAGE_SIZE },
        { signal },
      ),
    [datasetKey, filters.risk_level, filters.status, filters.flagged, filters.source, filters.batch_id, filters.q, filters.from, filters.to, filters.category_field, filters.category_value, filters.sort, filters.order, filters.page, filters.score_bins, filters.min_ratio, filters.utc_slot],
    { enabled: datasetKey !== null },
  )
  const data = useKeepPrevious(list.data)
  const rows = useMemo(
    () => (data ? data.items.map((item) => (reviewOverrides[item.id] ? { ...item, review: reviewOverrides[item.id] } : item)) : []),
    [data, reviewOverrides],
  )
  const selected = rows.find((row) => row.id === selectedId) || null

  /**
   * Change filters. Any change except paging goes back to page 1, because the old page
   * number may not exist in the new result.
   * @param {object} patch - filter fields to change
   * @param {{replace?: boolean}} [options] - replace the history entry instead of adding one
   */
  const updateFilters = useCallback(
    (patch, options = {}) => {
      const next = { ...filters, ...patch }
      if (!('page' in patch)) next.page = 1
      const query = paramsFromFilters(next, datasetKey)
      if (remember === 'on') query.set('view', 'queue')
      setParams(query, { replace: Boolean(options.replace) })
    },
    [filters, datasetKey, setParams, remember],
  )

  /** Remove every filter but keep the dataset and the sort order. */
  function clearFilters() {
    updateFilters({ ...EMPTY_FILTERS, sort: filters.sort, order: filters.order })
  }

  /** Open or close the batch dialog through the address, so the back button closes it. */
  function setBatchOpen(open) {
    const next = new URLSearchParams(params)
    if (open) next.set('upload', '1')
    else next.delete('upload')
    setParams(next, { replace: !open })
  }

  /**
   * Save a review with an optimistic update.
   * @param {{status: string, note: string}} draft
   * @returns {Promise<string|null>} an error message, or null when saved
   */
  async function handleSave(draft) {
    const id = selected.id
    const previous = selected.review
    setReviewOverrides((current) => ({ ...current, [id]: { ...previous, ...draft } }))
    try {
      const updated = await saveReview(id, { ...draft, expected: previous })
      setReviewOverrides((current) => ({ ...current, [id]: updated.review }))
      list.reload()
      notifyReview(id, previous, updated.review, review => {
        setReviewOverrides(current => ({...current, [id]: review})); setInitialStatus(null); setReviewVersion(v => v + 1); list.reload()
      })
      return null
    } catch (error) {
      setReviewOverrides((current) => ({ ...current, [id]: previous }))
      if (error.status === 409) return refreshContestedReview(id, review => setReviewOverrides(current => ({ ...current, [id]: review })))
      toast.error('The review was not saved.')
      return `${error.message} Your changes are still in the form; try again.`
    }
  }

  /**
   * Delete the open result, close the drawer and reload the list.
   * @returns {Promise<string|null>} an error message, or null when deleted
   */
  async function handleDelete() {
    const id = selected.id
    try {
      await deletePrediction(id)
      setCompareIds(current => current.filter(value => value !== id))
      toast.success(`Result ${id} deleted.`)
      setSelectedId(null)
      list.reload()
      return null
    } catch (error) {
      return error.message
    }
  }

  /** Download the current filtered view (all pages) as a CSV file. */
  async function handleExport() {
    setExporting(true)
    try {
      const { blob, filename } = await exportPredictionsFile(filterQuery(filters, datasetKey))
      downloadFile(blob, filename)
      toast.success(`Exported ${data ? data.total.toLocaleString('en-AU') : ''} results to ${filename}.`)
    } catch (error) {
      toast.error(`The export failed. ${error.message}`)
    } finally {
      setExporting(false)
    }
  }

  const count = activeFilterCount(filters)
  const total = data ? data.total : 0
  const emptyTitle = count > 0 ? 'No results match these filters' : `Nothing saved for ${dataset ? dataset.name : 'this portfolio'} yet`
  const emptyMessage =
    count > 0
      ? 'Try removing a filter. Results from other portfolios are not listed here.'
      : 'Results appear here when you check a payment, upload a CSV file or run the live monitor.'
  const emptyAction =
    count > 0 ? (
      <Button onClick={clearFilters}>Clear filters</Button>
    ) : (
      <div className="row">
        <Button variant="primary" to={`/check?dataset=${datasetKey}`}>
          Check a payment
        </Button>
        <Button onClick={() => setBatchOpen(true)}>Check a CSV file</Button>
      </div>
    )

  return (
    <div className="page intake-page">
      <PageHeader
        title="CSV upload & queue"
        illustration="queue"
        description="Check a batch of payments, then review and record decisions."
        actions={
          dataset && (
            <>
              <Button variant="primary" icon="upload" onClick={() => setBatchOpen(true)}>
                Upload CSV
              </Button>
              <Button icon="download" onClick={handleExport} loading={exporting}>
                Export results
              </Button>
            </>
          )
        }
      />
      {catalog.error && <ErrorState error={catalog.error} onRetry={catalog.reload} title="The portfolios could not be loaded" />}
      {datasets?.length === 0 && <EmptyState title="No portfolios available" message="The queue needs a portfolio to show saved results." />}
      {catalog.loading && (
        <div className="stack" aria-busy="true" aria-label="Loading portfolios">
          <Skeleton height="9rem" />
          <Skeleton height="16rem" />
        </div>
      )}
      {dataset && (
        <div className="stack">
          <QueueFilters
            datasets={datasets}
            datasetKey={dataset.key}
            filters={filters}
            onDatasetChange={(key) => {
              setSelectedId(null)
              setParams(paramsFromFilters({ ...EMPTY_FILTERS, sort: filters.sort, order: filters.order }, key))
            }}
            onChange={updateFilters}
            onClear={clearFilters}
          />
          <Panel title="Review queue" actions={<Button size="sm" variant="ghost" onClick={() => setShortcuts(true)}>Keyboard shortcuts</Button>}>
            {list.error && !data ? (
              <ErrorState error={list.error} onRetry={list.reload} title="The queue could not be loaded" />
            ) : (
              <div className="stack" aria-busy={list.loading || undefined}>
                <div className="queue-count">
                  <p className="queue-count__text" aria-live="polite">
                    {data ? (
                      <>
                        <strong>{total.toLocaleString('en-AU')}</strong> result{total === 1 ? '' : 's'} in {dataset.name}
                        {count > 0 ? `, with ${count} filter${count === 1 ? '' : 's'} on` : ''}
                        {list.loading ? ' · updating…' : ''}
                      </>
                    ) : (
                      'Loading results…'
                    )}
                  </p>
                  {compareIds.length > 0 && <Button disabled={compareIds.length !== 2} onClick={() => setComparisonOpen(true)}>
                    Compare results ({compareIds.length}/2)
                  </Button>}
                </div>
                {compareIds.length > 0 && (
                  <div className="queue-picks" aria-label="Comparison selection" role="group">
                    {compareIds.map(id => (
                      <button type="button" key={id} aria-label={`Remove result ${id} from comparison`} onClick={() => toggleCompare(id)}>
                        Result {id} <span aria-hidden="true">×</span>
                      </button>
                    ))}
                    <span role="status">{compareIds.length === 1 ? 'Select one more result from any page.' : 'Ready to compare.'}</span>
                  </div>
                )}
                {list.error && <ErrorState error={list.error} onRetry={list.reload} title="The queue could not be refreshed" />}
                <div className="queue-table-wrap">
                  <QueueTable
                    rows={rows}
                    compareIds={compareIds}
                    onToggleCompare={toggleCompare}
                    refreshing={list.loading}
                    loading={!data}
                    sort={{ key: filters.sort, order: filters.order }}
                    onSortChange={({ key, order }) => updateFilters({ sort: key, order })}
                    onOpen={(row) => { setInitialStatus(null); setSelectedId(row.id) }}
                    onRowShortcut={(key, row) => {
                      if (key === '?') { setShortcuts(true); return }
                      setInitialStatus(key === 'a' ? 'escalated' : 'cleared')
                      setSelectedId(row.id)
                    }}
                    emptyTitle={emptyTitle}
                    emptyMessage={emptyMessage}
                    emptyAction={emptyAction}
                  />
                </div>
                {data && <Pagination page={filters.page} pageSize={PAGE_SIZE} total={total} onPageChange={(page) => updateFilters({ page })} />}
              </div>
            )}
          </Panel>
        </div>
      )}

      <QueueDrawer key={reviewVersion} prediction={selected} initialStatus={initialStatus} onClose={() => setSelectedId(null)} onSave={handleSave} onDelete={handleDelete} />
      <Modal open={shortcuts} onClose={() => setShortcuts(false)} title="Queue shortcuts">
        <p>Focus a result row. J and K move down and up. Enter opens the payment. A prepares an escalation for attention. D prepares a cleared decision. Choose Save review to record it. ? opens this help.</p>
        <p>Ctrl+K or Command+K opens workspace search.</p>
      </Modal>
      {comparisonOpen && <QueueComparison ids={compareIds} dataset={dataset} onClose={() => setComparisonOpen(false)} />}

      {batchOpen && datasets && dataset && (
        <BatchModal
          datasets={datasets}
          initialDataset={dataset.key}
          onClose={() => setBatchOpen(false)}
          onScored={(result, scoredDataset) => {
            toast.success(`${result.summary.rows} rows scored in batch ${result.batch_id}.`)
            if (scoredDataset === dataset.key) list.reload()
          }}
          onShowBatch={(batchId, batchDataset) => {
            setBatchOpen(false)
            setParams(paramsFromFilters({ ...EMPTY_FILTERS, batch_id: batchId }, batchDataset))
          }}
        />
      )}
    </div>
  )
}
