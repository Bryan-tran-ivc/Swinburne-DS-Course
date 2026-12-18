/**
 * assistant.js - API module for the optional chatbot:
 * Chat and availability of the local language model.
 */
import { http } from './client.js'

export async function getAssistantStatus({ signal } = {}) {
  const response = await http.get('/assistant/status', { signal })
  return response.data
}

/**
 * Ask the assistant a question, optionally about a saved result.
 * POST /api/assistant/chat
 * The assistant can also return a cited library note. When unavailable (off, loading, busy, too
 * slow) the request fails with 503 `assistant_unavailable`. A general question (no prediction_id)
 * may come back with `sources`: the library documents the answer cites as [n].
 * @param {{prediction_id: number|null, message: string}} body - message is 1-500 characters
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{answer: string, source: 'assistant'|'library', warnings: string[],
 *   sources: {n: number, title: string, publisher: string, year: number|null, url: string, section: string|null}[]}>}
 */
export async function sendChatMessage(body, { signal } = {}) {
  // The server waits up to 15 s for its turn and gives the model 60 s, so allow a little more than that.
  const response = await http.post('/assistant/chat', body, { signal, timeout: 90000 })
  return response.data
}
