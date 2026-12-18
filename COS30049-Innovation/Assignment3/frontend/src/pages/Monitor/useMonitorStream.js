/**
 * useMonitorStream.js - runs one live-monitor session: opens, pauses, resumes and
 * restarts the Server-Sent Events stream, and turns its events into page state.
 *
 * Rules this hook keeps:
 *  - The stream is closed on pause, on end, on error and when the page goes away. A
 *    forgotten open stream would keep the server scoring payments that nobody sees.
 *  - Pause = close. Resume = open again at the next unseen row (the stream wrapper
 *    remembers it), so no payment is shown twice or skipped.
 *  - Speed cannot change on an open stream, so a change while live reopens it at the next row.
 *
 * Smoothness: at the fastest speed (200 ms) payments arrive five times a second.
 * Re-rendering a 100-row table and two charts for each one is wasteful, so arriving
 * payments are collected in a buffer and handed to React in one batch every 500 ms (the charts redraw even less often, see LiveCharts).
 */
import { useCallback, useEffect, useReducer, useRef } from 'react'
import { createMonitorStream } from '../../api/monitor.js'
import { INITIAL_STATE, monitorReducer } from './monitorState.js'

/** How often buffered payments are moved into React state. */
const FLUSH_MS = 500

/**
 * @param {object} options
 * @param {string} options.dataset - dataset key
 * @param {string} options.model - model key
 * @param {number} options.intervalMs - delay between payments (200-5000)
 * @returns {{state: typeof INITIAL_STATE, start: () => void, pause: () => void, resume: () => void,
 *            restart: () => void, changeSpeed: (ms: number) => void}}
 */
export function useMonitorStream({ dataset, model, intervalMs }) {
  const [state, dispatch] = useReducer(monitorReducer, INITIAL_STATE)
  const streamRef = useRef(null) // the current stream controller
  const bufferRef = useRef([]) // payments received since the last flush
  const intervalRef = useRef(intervalMs) // speed to use when the next stream opens

  /** Move buffered payments into state in one dispatch. */
  const flush = useCallback(() => {
    if (bufferRef.current.length > 0) {
      dispatch({ type: 'predictions', batch: bufferRef.current.splice(0) })
    }
  }, [])

  /**
   * Create a stream controller for the current settings and open it at `row`.
   * @param {number} row
   */
  const open = useCallback(
    (row) => {
      if (streamRef.current) streamRef.current.stop()
      const stream = createMonitorStream({
        dataset,
        model,
        intervalMs: intervalRef.current,
        onOpen: () => dispatch({ type: 'status', status: 'live' }),
        onPrediction: (prediction, meta) => bufferRef.current.push({ prediction, row: meta.row }),
        onEnd: () => {
          flush()
          dispatch({ type: 'status', status: 'finished' })
        },
        onError: (error) => {
          flush()
          dispatch({ type: 'status', status: 'error', error })
        },
      })
      streamRef.current = stream
      dispatch({ type: 'status', status: 'connecting' })
      stream.start(row)
    },
    [dataset, model, flush],
  )

  // While a stream is connecting or live, hand buffered payments to React on a timer.
  const running = state.status === 'connecting' || state.status === 'live'
  useEffect(() => {
    if (!running) return undefined
    const timer = window.setInterval(flush, FLUSH_MS)
    return () => window.clearInterval(timer)
  }, [running, flush])

  // A hidden payment tab keeps its replay position but must stop creating queue entries.
  useEffect(
    () => () => {
      if (streamRef.current?.isRunning()) {
        streamRef.current.stop()
        flush()
        dispatch({ type: 'status', status: 'paused' })
      }
    },
    [flush],
  )

  /** Start a fresh session from the first replay row. */
  const restart = useCallback(() => {
    bufferRef.current = []
    dispatch({ type: 'reset' })
    open(0)
  }, [open])

  /** Close the stream and keep what has been received. */
  const pause = useCallback(() => {
    if (streamRef.current) streamRef.current.stop()
    flush()
    dispatch({ type: 'status', status: 'paused' })
  }, [flush])

  /** Reopen the stream at the next unseen row (also used by "Try again" after an error). */
  const resume = useCallback(() => {
    open(streamRef.current ? streamRef.current.nextRow() : 0)
  }, [open])

  /**
   * Use a new delay between payments. A running stream is reopened so the server picks it up.
   * @param {number} ms
   */
  const changeSpeed = useCallback(
    (ms) => {
      intervalRef.current = ms
      if (streamRef.current && streamRef.current.isRunning()) open(streamRef.current.nextRow())
    },
    [open],
  )

  return { state, start: restart, pause, resume, restart, changeSpeed }
}
