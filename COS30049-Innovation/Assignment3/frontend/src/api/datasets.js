/**
 * datasets.js - API module for the dataset catalog, input schemas and samples
 * (/api/datasets...).
 *
 * Every function takes an optional last argument `{signal}` (an AbortSignal) so
 * callers such as `useAsync` can cancel a request that is no longer needed.
 */
import { portfolioName } from '../lib/datasetInfo.js'
import { http, cleanParams } from './client.js'

/**
 * List all datasets and every model of each, with thresholds and metrics.
 * GET /api/datasets
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} the catalog
 */
export async function listDatasets({ signal } = {}) {
  const response = await http.get('/datasets', { signal })
  const catalog = response.data
  // Show each dataset under its product name (lib/datasetInfo.js PORTFOLIOS).
  return { ...catalog, datasets: catalog.datasets.map((d) => ({ ...d, name: portfolioName(d.key, d.name) })) }
}

/**
 * Get the input fields of one dataset (drives DynamicForm).
 * GET /api/datasets/{dataset}/schema
 * @param {string} dataset - dataset key, e.g. "xente"
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} schema; its field list is what DynamicForm renders
 */
export async function getSchema(dataset, { signal } = {}) {
  const response = await http.get(`/datasets/${encodeURIComponent(dataset)}/schema`, { signal })
  return response.data
}

/**
 * List sample payments of a dataset.
 * GET /api/datasets/{dataset}/samples?label=&limit=
 * @param {string} dataset
 * @param {{label?: 'fraud'|'legit', limit?: number}} [query]
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} sample list
 */
export async function listSamples(dataset, query = {}, { signal } = {}) {
  const response = await http.get(`/datasets/${encodeURIComponent(dataset)}/samples`, {
    params: cleanParams(query),
    signal,
  })
  return response.data
}

/**
 * Get one sample as form inputs.
 * GET /api/datasets/{dataset}/samples/{sample_id}
 * @param {string} dataset
 * @param {number} sampleId - stable id 1-60
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} the sample
 */
export async function getSample(dataset, sampleId, { signal } = {}) {
  const response = await http.get(`/datasets/${encodeURIComponent(dataset)}/samples/${encodeURIComponent(sampleId)}`, { signal })
  return response.data
}
