/**
 * thresholds.js - API module for GET /api/thresholds/{dataset}.
 */
import { http, cleanParams } from './client.js'

/**
 * Precision, recall and alert counts at a chosen threshold, computed from the
 * validation scores only. It never changes stored predictions.
 * GET /api/thresholds/{dataset}?model=&threshold=
 * @param {string} dataset
 * @param {{model?: string, threshold?: number}} [query] - omit threshold to use the model's default
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} default_threshold, at_threshold, at_default, curve, histogram, validation_rows, validation_frauds
 */
export async function getThresholds(dataset, query = {}, { signal } = {}) {
  const response = await http.get(`/thresholds/${encodeURIComponent(dataset)}`, { params: cleanParams(query), signal })
  return response.data
}
