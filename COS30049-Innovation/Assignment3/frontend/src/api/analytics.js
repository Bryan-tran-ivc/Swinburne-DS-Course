/**
 * analytics.js - API module for GET /api/analytics/*.
 */
import { http, cleanParams } from './client.js'

/**
 * KPIs and chart data computed from saved predictions.
 * GET /api/analytics/overview?dataset=
 * @param {{dataset?: string, source?: string, from?: string, to?: string, category_field?: string}} [query]
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{kpis: object, timeseries: object[], by_category: object,
 *                    scatter: Array<{id: number, amount: number, score_ratio: number, risk_level: string,
 *                                    category: string|null}>,
 *                    score_histogram: object, by_risk_level: object}>} each scatter point's `category` is the
 *          value of the `by_category.field` input (null when there is none)
 */
export async function getOverview(query = {}, { signal } = {}) {
  const response = await http.get('/analytics/overview', { params: cleanParams(query), signal })
  return response.data
}

export async function getReviewPatterns(query, { signal } = {}) {
  const { data } = await http.get('/analytics/review-patterns', { params: cleanParams(query), signal })
  return data
}

/**
 * Assignment 2 validation and test metrics of every model.
 * GET /api/analytics/models?dataset=
 * @param {{dataset?: string}} [query]
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{dataset: string, models: object[]}>}
 */
export async function getModelMetrics(query = {}, { signal } = {}) {
  const response = await http.get('/analytics/models', { params: cleanParams(query), signal })
  return response.data
}
