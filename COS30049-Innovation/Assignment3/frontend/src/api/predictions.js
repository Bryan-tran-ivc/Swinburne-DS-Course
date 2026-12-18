/**
 * predictions.js - API module for scoring a payment and managing saved results
 * (/api/predictions...).
 *
 * Request bodies and query names are exactly those of the design document. Every
 * function takes an optional last argument `{signal}` so callers can cancel.
 */
import { portfolioName } from '../lib/datasetInfo.js'
import { http, cleanParams } from './client.js'

/**
 * A saved result with its dataset shown under the product name (lib/datasetInfo.js PORTFOLIOS).
 * @param {object} prediction
 * @returns {object}
 */
function named(prediction) {
  return { ...prediction, dataset_name: portfolioName(prediction.dataset, prediction.dataset_name) }
}

/**
 * Score one payment and save it.
 * POST /api/predictions  -> 201 with a Prediction
 * @param {{dataset: string, model?: string|null, base_sample_id?: number|null,
 *          entity_id?: string|null, fields: Record<string, unknown>}} body
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} the saved Prediction
 */
export async function createPrediction(body, { signal } = {}) {
  const response = await http.post('/predictions', body, { signal })
  return named(response.data)
}

/**
 * Score one payment with every model of its dataset. Nothing is saved.
 * POST /api/predictions/compare  (same body as createPrediction, without `model`)
 * @param {{dataset: string, base_sample_id?: number|null, entity_id?: string|null,
 *          fields: Record<string, unknown>}} body
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{dataset: string, results: object[], extras: object, warnings: object[], latency_ms: number}>}
 */
export async function comparePrediction(body, { signal } = {}) {
  const response = await http.post('/predictions/compare', body, { signal })
  return response.data
}

/**
 * List saved predictions (the review queue) with filters, sorting and paging.
 * GET /api/predictions
 * @param {{dataset?: string, risk_level?: string, status?: string, flagged?: boolean,
 *          source?: string, batch_id?: string, q?: string, from?: string, to?: string,
 *          category_field?: string, category_value?: string,
 *          sort?: 'created_at'|'score'|'score_ratio', order?: 'asc'|'desc',
 *          page?: number, page_size?: number}} [query] - names exactly as the API uses them
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{items: object[], total: number, page: number, page_size: number}>}
 */
export async function listPredictions(query = {}, { signal } = {}) {
  const response = await http.get('/predictions', { params: cleanParams(query), signal })
  return { ...response.data, items: response.data.items.map(named) }
}

/**
 * Get one saved prediction.
 * GET /api/predictions/{id}
 * @param {number} id
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} Prediction
 */
export async function getPrediction(id, { signal } = {}) {
  const response = await http.get(`/predictions/${encodeURIComponent(id)}`, { signal })
  return named(response.data)
}

export async function previewScenario(id, fields, { signal } = {}) {
  const { data } = await http.post(`/predictions/${id}/scenario`, { fields }, { signal })
  return data
}

/**
 * Save the analyst's decision and note.
 * PUT /api/predictions/{id}/review
 * @param {number} id
 * @param {{status: 'new'|'confirmed_fraud'|'cleared'|'escalated', note: string}} body - note at most 500 characters
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} the updated Prediction
 */
export async function saveReview(id, body, { signal } = {}) {
  const response = await http.put(`/predictions/${encodeURIComponent(id)}/review`, body, { signal })
  return named(response.data)
}

/**
 * Delete a saved prediction.
 * DELETE /api/predictions/{id}  -> 204 (no body)
 * @param {number} id
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<void>}
 */
export async function deletePrediction(id, { signal } = {}) {
  await http.delete(`/predictions/${encodeURIComponent(id)}`, { signal })
}

/**
 * Upload a CSV and score every row. All rows are validated first; if any is invalid
 * nothing is scored and the promise rejects with an ApiError whose `rows` lists them.
 * POST /api/predictions/batch  (multipart/form-data) -> 201
 * @param {{file: File, dataset: string, model?: string|null}} args - CSV at most 2 MB and 2,000 rows
 * @param {{signal?: AbortSignal, onUploadProgress?: (event: object) => void}} [options]
 * @returns {Promise<{batch_id: string, summary: object, items: object[]}>}
 */
export async function uploadBatch({ file, dataset, model }, { signal, onUploadProgress } = {}) {
  const form = new FormData()
  form.append('file', file)
  form.append('dataset', dataset)
  if (model) form.append('model', model)
  // Scoring up to 2,000 rows can take longer than the default timeout.
  const response = await http.post('/predictions/batch', form, { signal, onUploadProgress, timeout: 120000 })
  return response.data
}

/**
 * Read the file name out of a Content-Disposition header value.
 * @param {string|undefined} header - e.g. `attachment; filename="fraudlens-predictions-xente-20261112-081530.csv"`
 * @returns {string|null} the name, or null when the header is absent or has no usable name
 */
function filenameFromHeader(header) {
  const match = header ? /filename="?([^";]+)"?/i.exec(header) : null
  // Keep only the last path segment: the name is used for a download, never as a path.
  const name = match ? match[1].trim().split(/[\\/]/).pop() : ''
  return name || null
}

/**
 * Download the filtered results as a CSV file and report the file name.
 * GET /api/predictions/export. The name comes from the Content-Disposition header: the
 * server lists that header in its CORS "expose" list, so a cross-origin page can read it.
 * If the header is missing or unreadable (a proxy removed it, an older server), the name
 * is built here in the same style as the server's, so a download always has a sensible name.
 * @param {object} [query] - filters only (dataset, risk_level, status, flagged, source, batch_id, q,
 *                           from, to, category_field, category_value)
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{blob: Blob, filename: string}>}
 */
export async function exportPredictionsFile(query = {}, { signal } = {}) {
  const response = await http.get('/predictions/export', { params: cleanParams(query), responseType: 'blob', signal })
  const stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 15)
  const fallback = `fraudlens-predictions-${query.dataset || 'all'}-${stamp}.csv`
  const header = response.headers && response.headers['content-disposition']
  return { blob: response.data, filename: filenameFromHeader(header) || fallback }
}
