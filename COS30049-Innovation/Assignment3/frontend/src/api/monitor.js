/**
 * monitor.js - Server-Sent Events wrapper for GET /api/monitor/stream, plus the replay
 * facts from GET /api/monitor/status.
 *
 * The server replays held-out payments, scoring each one live, and sends named events:
 *   event "prediction"  data = a Prediction (source "monitor", already saved); the SSE
 *                       `id:` is the payment's position in the replay
 *   event "end"         data = {rows_sent, total_rows}; the replay finished
 *   event "error"       data = {code, message}; the server stopped the stream
 *   comment lines every 15 s as a heartbeat (the browser ignores these)
 *
 * There is no pause command on the server. Pause = close the stream; resume = open a
 * new one with `start_row` set to the last id + 1. `createMonitorStream` hides that so a
 * page only calls start(), stop() and resume().
 *
 * Why close on end, error and pause: a raw EventSource reconnects by itself when the
 * connection ends, and it would reconnect to the same URL and replay from the start.
 * Every exit path therefore calls close() first. A parameter error (unknown model, bad
 * interval) is an ordinary HTTP error, and EventSource gives no body for those, so the
 * page cannot show the server's message; the generic text below is used instead.
 */
import { apiUrl, http, API_BASE_URL } from './client.js'

/**
 * Replay facts for the monitor note: row counts, fraud rates and the server's wording.
 * GET /api/monitor/status?dataset=
 * @param {string} dataset
 * @param {{signal?: AbortSignal}} [options]
 * @returns {Promise<{dataset: string, rows: number, frauds: number, replay_fraud_rate: number,
 *                    true_test_fraud_rate: number, note: string}>}
 */
export async function getMonitorStatus(dataset, { signal } = {}) {
  const response = await http.get('/monitor/status', { params: { dataset }, signal })
  return response.data
}

/**
 * Build the stream URL.
 * @param {{dataset: string, model?: string|null, intervalMs?: number, startRow?: number}} options
 * @returns {string}
 */
export function monitorStreamUrl({ dataset, model, intervalMs, startRow }) {
  return apiUrl('/monitor/stream', {
    dataset,
    model,
    interval_ms: intervalMs,
    start_row: startRow,
  })
}

/**
 * Turn an EventSource "error" event into the app's standard error object. A named
 * `error` event sent by the server carries JSON in `event.data`; a connection failure is
 * a plain Event without data.
 * @param {Event} event
 * @returns {{status:number, code:string, message:string, fields:object[], rows:object[]}}
 */
function streamError(event) {
  if (typeof event.data === 'string' && event.data) {
    try {
      const body = JSON.parse(event.data)
      return { status: 0, code: body.code || 'stream_error', message: body.message || 'The live stream stopped.', fields: [], rows: [] }
    } catch {
      // Fall through to the generic message.
    }
  }
  return {
    status: 0,
    code: 'stream_error',
    message: `The live stream from ${API_BASE_URL} was interrupted. You can resume where it stopped.`,
    fields: [],
    rows: [],
  }
}

/**
 * Create a controller for the live stream. Nothing connects until start() is called.
 *
 * @param {object} options
 * @param {string} options.dataset - dataset key
 * @param {string|null} [options.model] - model key, null for the dataset's final model
 * @param {number} [options.intervalMs=1000] - delay between payments, 200-5000
 * @param {(prediction: object, meta: {row: number}) => void} options.onPrediction - called for every scored
 *        payment; `meta.row` is its position in the replay (the SSE id)
 * @param {(summary: {rows_sent?: number, total_rows?: number}) => void} [options.onEnd] - the replay finished
 * @param {(error: {status:number, code:string, message:string, fields:object[], rows:object[]}) => void} [options.onError]
 *        - the connection failed or the server reported an error; the stream is closed and can be resumed
 * @param {() => void} [options.onOpen] - called when the connection is established
 * @returns {{start: (startRow?: number) => void, stop: () => void, resume: () => void,
 *            isRunning: () => boolean, nextRow: () => number}}
 */
export function createMonitorStream({ dataset, model, intervalMs = 1000, onPrediction, onEnd, onError, onOpen }) {
  let source = null // the current EventSource, or null when stopped
  let next = 0 // the replay row to ask for when resuming (last received id + 1)
  let finished = false // true after the "end" event, so resume() does nothing

  /** Close the connection without touching the position. */
  function close() {
    if (source) {
      source.close()
      source = null
    }
  }

  /**
   * Open a stream beginning at `row`.
   * @param {number} row
   */
  function open(row) {
    close()
    next = row
    finished = false
    // withCredentials: send the session cookie, because the API is on another port.
    const stream = new EventSource(monitorStreamUrl({ dataset, model, intervalMs, startRow: row }), { withCredentials: true })
    source = stream

    // Every handler first checks `source === stream`, so a late event from a stream that
    // was already replaced or closed can never reach the page.
    stream.onopen = () => {
      if (source === stream && onOpen) onOpen()
    }

    stream.addEventListener('prediction', (event) => {
      if (source !== stream) return
      const id = Number(event.lastEventId)
      const row = event.lastEventId !== '' && Number.isFinite(id) ? id : next
      next = row + 1
      try {
        onPrediction(JSON.parse(event.data), { row })
      } catch {
        // A malformed event should not kill the stream; skip it.
      }
    })

    stream.addEventListener('end', (event) => {
      if (source !== stream) return
      finished = true
      close()
      if (onEnd) {
        let summary = {}
        try {
          summary = JSON.parse(event.data)
        } catch {
          // The summary is optional.
        }
        onEnd(summary)
      }
    })

    // One listener serves both the server's named `error` event and connection failures.
    stream.addEventListener('error', (event) => {
      if (source !== stream) return
      close()
      if (onError) onError(streamError(event))
    })
  }

  return {
    /**
     * Start (or restart) streaming.
     * @param {number} [row=0] - replay row to begin at
     */
    start(row = 0) {
      open(row)
    },
    /** Stop streaming (pause). The position is remembered for resume(). */
    stop() {
      close()
    },
    /** Reopen the stream at the first payment not yet received. No-op after "end". */
    resume() {
      if (finished) return
      open(next)
    },
    /** @returns {boolean} true while a connection is open or connecting */
    isRunning() {
      return source !== null
    },
    /** @returns {number} the replay row that resume() would start at */
    nextRow() {
      return next
    },
  }
}
