/**
 * MonitorSession.jsx - one live-monitor run for ONE dataset and model.
 *
 * The page gives this component `key={dataset/model}`. When either changes, React removes
 * the old session, which closes its stream (see useMonitorStream), and creates a fresh
 * one with empty tables and a zeroed tally. That is the simplest way to be sure counts
 * from one dataset are never added to another's.
 *
 * Results appear when the replay receives payments. Charts are available on demand.
 */
import { useState } from 'react'
import Icon from '../../components/Icon.jsx'
import { useDelayedFlag } from '../../hooks/useDelayedFlag.js'
import LatestAlert from './LatestAlert.jsx'
import LiveCharts from './LiveCharts.jsx'
import LiveTable from './LiveTable.jsx'
import MonitorControls from './MonitorControls.jsx'
import SessionTally from './SessionTally.jsx'
import { useMonitorStream } from './useMonitorStream.js'

/** Delay between payments when a session starts. */
const DEFAULT_INTERVAL_MS = 1000

/**
 * @param {object} props
 * @param {object} props.dataset - catalog entry (key, currency)
 * @param {string} props.modelKey
 * @param {number|null} props.totalRows - rows in the replay (from the status request)
 * @returns {JSX.Element}
 */
export default function MonitorSession({ dataset, modelKey, totalRows }) {
  // The speed in use. The hook is told about changes through changeSpeed; this copy is
  // what the slider compares against.
  const [intervalMs, setIntervalMs] = useState(DEFAULT_INTERVAL_MS)
  const [chartsOpen, setChartsOpen] = useState(false)
  const stream = useMonitorStream({ dataset: dataset.key, model: modelKey, intervalMs: DEFAULT_INTERVAL_MS })
  const { state } = stream
  const slow = useDelayedFlag(state.status === 'connecting', 1500)

  const actions = {
    start: stream.start,
    pause: stream.pause,
    resume: stream.resume,
    restart: stream.restart,
    changeSpeed: (ms) => {
      setIntervalMs(ms)
      stream.changeSpeed(ms)
    },
  }

  return (
    <div className="stack">
      <MonitorControls
        status={state.status}
        error={state.error}
        position={state.position}
        totalRows={totalRows}
        intervalMs={intervalMs}
        slow={slow}
        actions={actions}
      />
      {state.scored > 0 && (
        <>
          <div className="layout-main-side monitor-layout">
            <LiveTable rows={state.rows} currency={dataset.currency} status={state.status} />
            <aside className="stack" aria-label="Session results">
              <LatestAlert alert={state.latestAlert} />
              <SessionTally scored={state.scored} flagged={state.flagged} tally={state.tally} />
            </aside>
          </div>
          <div className="check-insights">
            <button
              type="button" className="check-insights__toggle" aria-expanded={chartsOpen}
              aria-controls="monitor-charts" onClick={() => setChartsOpen(!chartsOpen)}
            >
              Session charts <Icon name="chevronDown" size={16} />
            </button>
            <div id="monitor-charts" hidden={!chartsOpen}>
              {chartsOpen && <LiveCharts points={state.points} />}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
