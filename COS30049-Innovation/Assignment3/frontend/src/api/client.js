/**
 * client.js - the one Axios instance used by every API module, and the error
 * normaliser.
 *
 * Why one instance: base URL, timeout and error handling are set in one place, so a
 * page never needs to know where the server lives or what a failed request looks like.
 *
 * Every failed request rejects with the SAME plain object (an "ApiError"):
 *
 *   { status, code, message, fields, rows }
 *
 *   status  HTTP status, or 0 when no response arrived (server down, timeout, cancelled)
 *   code    machine-readable error code (e.g. "validation_error"), or one of
 *           "network_error", "timeout", "cancelled", "unknown_error" for client-side cases
 *   message sentence that is safe to show to the analyst
 *   fields  [{field, message}] for 422 on a single payment (empty array otherwise)
 *   rows    [{row, field, message}] for 422 on a CSV upload (empty array otherwise)
 */
import axios from 'axios'

/**
 * Base URL of the back end, without trailing slash. Set VITE_API_URL to change it.
 * The default uses the page's own host name (localhost or 127.0.0.1) on port 8000: the
 * sign-in cookie is SameSite=Lax, so the browser only sends it when page and API share a host.
 */
export const API_BASE_URL = (
  import.meta.env.VITE_API_URL || `${window.location.protocol}//${window.location.hostname}:8000`
).replace(/\/+$/, '')

/** Event fired on `window` when the server says the session has ended (AuthContext listens). */
export const SIGNED_OUT_EVENT = 'fraudlens:signed-out'

/** The shared Axios instance. All paths in the api/ modules are relative to `/api`. */
export const http = axios.create({
  baseURL: `${API_BASE_URL}/api`,
  timeout: 30000,
  headers: { Accept: 'application/json' },
  // Send the HttpOnly session cookie to the API, which runs on another port.
  withCredentials: true,
})

/** Fallback messages when the server did not send its own. */
const STATUS_MESSAGES = {
  400: 'The request was not understood. Check the data and try again.',
  404: 'We could not find what you asked for.',
  413: 'The file is too large.',
  422: 'Some values need attention.',
  500: 'Something went wrong on the server. Please try again.',
  503: 'A model is not available right now. Please try again later.',
}

/**
 * Convert anything Axios throws into the standard ApiError object.
 * Exported so non-Axios code (for example the SSE wrapper) can build the same shape.
 * @param {unknown} error - the value caught from Axios
 * @param {object} [parsedBody] - already-parsed JSON body, used when the response was a Blob
 * @returns {{status:number, code:string, message:string, fields:object[], rows:object[]}}
 */
export function normaliseError(error, parsedBody) {
  // Already normalised (for example rethrown by a caller).
  if (error && typeof error === 'object' && 'code' in error && 'status' in error && 'fields' in error) {
    return error
  }

  // The caller aborted the request (component unmounted, new search typed, and so on).
  if (axios.isCancel(error)) {
    return { status: 0, code: 'cancelled', message: 'The request was cancelled.', fields: [], rows: [] }
  }

  if (axios.isAxiosError(error)) {
    if (error.response) {
      const { status } = error.response
      const body = parsedBody || error.response.data
      const apiError = body && typeof body === 'object' ? body.error : null
      return {
        status,
        code: (apiError && apiError.code) || 'http_error',
        message: (apiError && apiError.message) || STATUS_MESSAGES[status] || `The server answered with status ${status}.`,
        fields: Array.isArray(apiError && apiError.fields) ? apiError.fields : [],
        rows: Array.isArray(apiError && apiError.rows) ? apiError.rows : [],
      }
    }
    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      return { status: 0, code: 'timeout', message: 'The server took too long to answer. Please try again.', fields: [], rows: [] }
    }
    // No response at all: the server is not running, the network is down or CORS blocked it.
    return {
      status: 0,
      code: 'network_error',
      message: `Cannot reach the FraudLens server at ${API_BASE_URL}. Check that the back end is running and try again.`,
      fields: [],
      rows: [],
    }
  }

  return { status: 0, code: 'unknown_error', message: 'An unexpected error occurred.', fields: [], rows: [] }
}

http.interceptors.response.use(
  (response) => response,
  async (error) => {
    // Downloads use responseType "blob", so an error body arrives as a Blob. Read it as
    // JSON first so the server's message is not lost.
    let parsedBody
    const data = error && error.response && error.response.data
    if (typeof Blob !== 'undefined' && data instanceof Blob) {
      try {
        parsedBody = JSON.parse(await data.text())
      } catch {
        parsedBody = undefined
      }
    }
    const normalised = normaliseError(error, parsedBody)
    // The session ended (expired, signed out elsewhere, account deactivated): tell the app,
    // which shows the sign-in page. A failed sign-in uses another code, so it does not count.
    if (normalised.status === 401 && normalised.code === 'not_authenticated') {
      window.dispatchEvent(new Event(SIGNED_OUT_EVENT))
    }
    return Promise.reject(normalised)
  },
)

/**
 * Remove empty values from a query-string object so the URL stays clean
 * (`?dataset=&page=` would otherwise be sent as empty filters).
 * @param {Record<string, unknown>} [params]
 * @returns {Record<string, unknown>}
 */
export function cleanParams(params = {}) {
  const out = {}
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') out[key] = value
  }
  return out
}

/**
 * Build a full URL for the back end, with a cleaned query string.
 * Used for things the browser fetches itself: the SSE stream and the CSV download link.
 * @param {string} path - path under /api, starting with "/"
 * @param {Record<string, unknown>} [params]
 * @returns {string}
 */
export function apiUrl(path, params) {
  const query = new URLSearchParams(cleanParams(params)).toString()
  return `${API_BASE_URL}/api${path}${query ? `?${query}` : ''}`
}
