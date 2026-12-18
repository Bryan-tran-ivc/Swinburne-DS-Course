/**
 * monitorState.js - the state of one live-monitor session and the pure reducer that
 * updates it.
 *
 * Why a reducer: payments arrive in bursts (several per flush), and each one changes the
 * table, the chart points, the running counts and the tally together. Doing that in one
 * pure function keeps those numbers consistent with each other and easy to test by hand.
 *
 * The tally is computed against the replay's known outcomes (`actual_label`). Those labels
 * exist only because the monitor replays held-out data; a real payment has no label when it
 * is scored. The page says so wherever the tally is shown.
 */

/** Rows kept in the streaming table (newest first). */
export const MAX_ROWS = 100
/** Points kept in the live charts. */
export const MAX_POINTS = 300

/** Where a session starts. */
export const INITIAL_STATE = {
  status: 'idle', // idle | connecting | live | paused | finished | error
  rows: [], // latest predictions, newest first
  points: [], // chart points, oldest first
  latestAlert: null, // the most recent flagged prediction
  scored: 0,
  flagged: 0,
  tally: { caught: 0, missed: 0, falseAlerts: 0, clearedLegit: 0 },
  position: -1, // replay position of the newest payment received
  error: null,
}

/**
 * Add one payment to the running tally when its known outcome is available.
 * @param {typeof INITIAL_STATE.tally} tally
 * @param {{flagged: boolean, actual_label: string|null}} prediction
 * @returns {typeof INITIAL_STATE.tally} a new tally object
 */
function addToTally(tally, prediction) {
  const next = { ...tally }
  if (prediction.actual_label === 'fraud') {
    if (prediction.flagged) next.caught += 1
    else next.missed += 1
  } else if (prediction.actual_label === 'legit') {
    if (prediction.flagged) next.falseAlerts += 1
    else next.clearedLegit += 1
  }
  return next
}

/**
 * Precision and recall so far, or null while there is nothing to divide by.
 * @param {typeof INITIAL_STATE.tally} tally
 * @returns {{precision: number|null, recall: number|null}}
 */
export function tallyRates(tally) {
  const alerts = tally.caught + tally.falseAlerts
  const frauds = tally.caught + tally.missed
  return {
    precision: alerts > 0 ? tally.caught / alerts : null,
    recall: frauds > 0 ? tally.caught / frauds : null,
  }
}

/**
 * @param {typeof INITIAL_STATE} state
 * @param {{type: 'reset'}|{type: 'status', status: string, error?: object|null}|
 *         {type: 'predictions', batch: Array<{prediction: object, row: number}>}} action
 * @returns {typeof INITIAL_STATE}
 */
export function monitorReducer(state, action) {
  switch (action.type) {
    case 'reset':
      return { ...INITIAL_STATE, status: 'connecting' }
    case 'status':
      return { ...state, status: action.status, error: action.error || null }
    case 'predictions': {
      let { scored, flagged, tally, latestAlert, position } = state
      const newPoints = []
      for (const { prediction, row } of action.batch) {
        scored += 1
        if (prediction.flagged) {
          flagged += 1
          latestAlert = prediction
        }
        tally = addToTally(tally, prediction)
        position = row
        newPoints.push({
          n: scored,
          id: prediction.id,
          ratio: prediction.score_ratio,
          level: prediction.risk_level,
          flagged: prediction.flagged,
          scored,
          flaggedTotal: flagged,
        })
      }
      // Newest first in the table, so reverse the batch before putting it in front.
      const newest = action.batch.map((item) => item.prediction).reverse()
      return {
        ...state,
        scored,
        flagged,
        tally,
        latestAlert,
        position,
        rows: [...newest, ...state.rows].slice(0, MAX_ROWS),
        points: [...state.points, ...newPoints].slice(-MAX_POINTS),
      }
    }
    default:
      return state
  }
}
