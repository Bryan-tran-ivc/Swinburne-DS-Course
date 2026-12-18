/**
 * queueQuery.js - the review queue's filters, and how they travel between the URL, the
 * page and the API.
 *
 * Why the URL holds the filters: a filtered view can then be bookmarked or sent to a
 * colleague, and the browser's back button steps through the views the analyst saw.
 * The functions are pure (no React, no network) so the rules can be read in one place.
 */
import { REVIEW_STATUS_LABELS, SOURCE_LABELS } from '../../lib/describe.js'
import { RISK_LEVELS } from '../../lib/risk.js'

/** Rows per page. */
export const PAGE_SIZE = 25

/** Sort keys the API accepts (these are also the sortable column keys). */
const SORT_KEYS = ['created_at', 'score', 'score_ratio']

/**
 * @typedef {object} QueueFilters
 * @property {string} min_ratio - '' or a multiple of each model's alert threshold (1 = the recommended cutoff)
 * @property {string} risk_level - '' or low | medium | high
 * @property {string} status - '' or a review status
 * @property {string} flagged - '' or 'true' or 'false'
 * @property {string} source - '' or form | batch | monitor
 * @property {string} batch_id
 * @property {string} q - free text (entity ID or note)
 * @property {string} from - '' or an ISO 8601 time: only results saved at or after it (no control for it here;
 *                           it arrives in the link from the Overview's zoomed view)
 * @property {string} to - '' or an ISO 8601 time: only results saved at or before it
 * @property {string} category_field - '' or the name of a category input (arrives in the link from the Overview's
 *                                   selected category; shown as a removable chip, no control)
 * @property {string} category_value - '' or the value of that input; the two are always set together
 * @property {string} sort
 * @property {'asc'|'desc'} order
 * @property {number} page
 */

/** Filters with nothing chosen. */
export const EMPTY_FILTERS = {
  score_bins: '',
  min_ratio: '',
  utc_slot: '',
  risk_level: '',
  status: '',
  flagged: '',
  source: '',
  batch_id: '',
  q: '',
  from: '',
  to: '',
  category_field: '',
  category_value: '',
  sort: 'created_at',
  order: 'desc',
  page: 1,
}

/**
 * Read the filters from the URL. Unknown or malformed values are ignored, so a mistyped
 * link shows the unfiltered queue instead of an error.
 * @param {URLSearchParams} params
 * @returns {QueueFilters}
 */
export function filtersFromParams(params) {
  const pick = (name, allowed) => (allowed.includes(params.get(name)) ? params.get(name) : '')
  // The API accepts the two category parameters only together, so a link with just one is treated as neither.
  const categoryField = (params.get('category_field') || '').slice(0, 100)
  const categoryValue = (params.get('category_value') || '').slice(0, 200)
  const hasCategory = categoryField !== '' && categoryValue !== ''
  const page = Number.parseInt(params.get('page') || '', 10)
  return {
    utc_slot: params.get('utc_slot') || '',
    score_bins: params.get('score_bins') || '',
    // A multiple of each model's cutoff (1 = recommended); anything else is ignored.
    min_ratio: /^\d+(\.\d+)?$/.test(params.get('min_ratio') || '') ? params.get('min_ratio') : '',
    risk_level: pick('risk_level', RISK_LEVELS),
    status: pick('status', Object.keys(REVIEW_STATUS_LABELS)),
    flagged: pick('flagged', ['true', 'false']),
    source: pick('source', Object.keys(SOURCE_LABELS)),
    batch_id: (params.get('batch_id') || '').slice(0, 100),
    q: (params.get('q') || '').slice(0, 100),
    // Passed through as text; the server checks the format and answers 422 for a bad one.
    from: (params.get('from') || '').slice(0, 40),
    to: (params.get('to') || '').slice(0, 40),
    category_field: hasCategory ? categoryField : '',
    category_value: hasCategory ? categoryValue : '',
    sort: SORT_KEYS.includes(params.get('sort')) ? params.get('sort') : EMPTY_FILTERS.sort,
    order: params.get('order') === 'asc' ? 'asc' : 'desc',
    page: Number.isInteger(page) && page > 0 ? page : 1,
  }
}

/**
 * Write the filters (and the dataset) into URL parameters. Defaults are left out to keep
 * links short.
 * @param {QueueFilters} filters
 * @param {string} dataset - dataset key
 * @returns {URLSearchParams}
 */
export function paramsFromFilters(filters, dataset) {
  const params = new URLSearchParams()
  params.set('dataset', dataset)
  for (const key of ['utc_slot', 'score_bins', 'min_ratio', 'risk_level', 'status', 'flagged', 'source', 'batch_id', 'q', 'from', 'to', 'category_field', 'category_value']) {
    if (filters[key]) params.set(key, filters[key])
  }
  if (filters.sort && filters.sort !== EMPTY_FILTERS.sort) params.set('sort', filters.sort)
  if (filters.order && filters.order !== EMPTY_FILTERS.order) params.set('order', filters.order)
  if (filters.page > 1) params.set('page', String(filters.page))
  return params
}

/**
 * Number of filters the analyst has set (the dataset and sorting are not counted).
 * @param {QueueFilters} filters
 * @returns {number}
 */
export function activeFilterCount(filters) {
  // The category field and value are one filter, so only the value is counted.
  return ['utc_slot', 'score_bins', 'min_ratio', 'risk_level', 'status', 'flagged', 'source', 'batch_id', 'q', 'from', 'to', 'category_value'].filter((key) => Boolean(filters[key])).length
}

/**
 * The filter part of an API query (shared by the list and the CSV export).
 * @param {QueueFilters} filters
 * @param {string} dataset
 * @returns {object} query parameters; empty values are dropped later by the API module
 */
export function filterQuery(filters, dataset) {
  return {
    dataset,
    score_bins: filters.score_bins,
    min_ratio: filters.min_ratio,
    utc_slot: filters.utc_slot,
    risk_level: filters.risk_level,
    status: filters.status,
    flagged: filters.flagged,
    source: filters.source,
    batch_id: filters.batch_id,
    q: filters.q,
    from: filters.from,
    to: filters.to,
    category_field: filters.category_field,
    category_value: filters.category_value,
  }
}
