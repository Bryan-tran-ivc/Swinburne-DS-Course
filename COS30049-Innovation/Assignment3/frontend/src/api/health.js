/**
 * health.js - API module for GET /api/health.
 */
import { http } from './client.js'

/**
 * Ask the server whether it is up. Uses a short timeout because the header indicator
 * should say "offline" quickly rather than hang.
 * GET /api/health
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<object>} status, version, loaded models, assistant state
 */
export async function getHealth({ signal } = {}) {
  const response = await http.get('/health', { signal, timeout: 4000 })
  return response.data
}
