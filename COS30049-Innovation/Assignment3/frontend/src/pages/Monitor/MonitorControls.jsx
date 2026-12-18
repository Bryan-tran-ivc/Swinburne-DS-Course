/**
 * MonitorControls.jsx - the buttons, the speed slider and the connection status of the
 * live monitor.
 *
 * Status is written in words (connecting, live, paused, finished, error), in a polite live
 * region, so a screen-reader user hears state changes but not every payment. Progress is a
 * native <progress> element with a text label.
 *
 * Speed: the slider shows the delay between payments in milliseconds. It is applied when
 * the user lets go (pointer up, key up or leaving the control), because changing the speed
 * of a running stream reopens it, and doing that for every pixel of a drag would hammer
 * the server.
 */
import { useId, useState } from 'react'
import Button from '../../components/Button.jsx'
import Icon from '../../components/Icon.jsx'
import Panel from '../../components/Panel.jsx'
import { formatNumber } from '../../lib/format.js'

/** Shortest and longest delay the server accepts. */
const MIN_MS = 200
const MAX_MS = 5000

/**
 * The sentence for each status.
 * @param {string} status
 * @param {{message?: string}|null} error
 * @returns {string}
 */
function statusSentence(status, error) {
  switch (status) {
    case 'connecting':
      return 'Connecting to the replay…'
    case 'live':
      return 'Replay running.'
    case 'paused':
      return 'Replay paused.'
    case 'finished':
      return 'Replay complete. All payments have been scored.'
    case 'error':
      return `Connection problem: ${error && error.message ? error.message : 'the stream stopped.'}`
    default:
      return 'Ready to replay.'
  }
}

/**
 * @param {object} props
 * @param {string} props.status - idle | connecting | live | paused | finished | error
 * @param {object|null} props.error - ApiError-like object when status is "error"
 * @param {number} props.position - replay position of the newest payment (-1 before the first)
 * @param {number|null} props.totalRows - rows in the replay, when known
 * @param {number} props.intervalMs - the speed in use
 * @param {boolean} props.slow - connecting is taking longer than usual
 * @param {{start: () => void, pause: () => void, resume: () => void, restart: () => void, changeSpeed: (ms: number) => void}} props.actions
 * @returns {JSX.Element}
 */
export default function MonitorControls({ status, error, position, totalRows, intervalMs, slow, actions }) {
  const sliderId = useId()
  const [draft, setDraft] = useState(intervalMs)
  const busy = status === 'connecting' || status === 'live'
  const done = position + 1

  /** Apply the slider's value if it differs from the speed in use. */
  function commitSpeed() {
    if (draft !== intervalMs) actions.changeSpeed(draft)
  }

  return (
    <Panel title="Live replay" subtitle="Score recorded payments into the queue. This research sample includes extra known fraud cases.">
      <div className="stack">
        <div className="row">
          {status === 'idle' && (
            <Button variant="primary" icon="monitor" onClick={actions.start}>
              Start replay
            </Button>
          )}
          {busy && <Button onClick={actions.pause}>Pause replay</Button>}
          {status === 'paused' && (
            <Button variant="primary" onClick={actions.resume}>
              Resume replay
            </Button>
          )}
          {status === 'error' && (
            <Button variant="primary" icon="refresh" onClick={actions.resume}>
              Try again from payment {done + 1}
            </Button>
          )}
          {status !== 'idle' && (
            <Button icon="refresh" onClick={actions.restart}>
              Restart replay
            </Button>
          )}
        </div>

        <div className="field">
          <label htmlFor={sliderId} className="field__label">
            Time between payments <span className="monitor-speed">{formatNumber(draft / 1000, 1)} s</span>
          </label>
          <input
            id={sliderId}
            className="range-input"
            type="range"
            min={MIN_MS}
            max={MAX_MS}
            step={100}
            value={draft}
            aria-valuetext={`${draft / 1000} seconds between payments`}
            aria-describedby={`${sliderId}-help`}
            onChange={(event) => setDraft(Number(event.target.value))}
            onPointerUp={commitSpeed}
            onKeyUp={commitSpeed}
            onBlur={commitSpeed}
          />
          <div id={`${sliderId}-help`} className="monitor-scale"><span>Faster · 0.2 s</span><span>Slower · 5 s</span></div>
        </div>

        <div className="monitor-status">
          <p className={`monitor-status__text monitor-status__text--${status}`} role="status" aria-live="polite">
            {status === 'error' ? <Icon name="error" size={18} /> : status === 'connecting' ? <span className="spinner spinner--inline" aria-hidden="true" /> : null}
            <span>{statusSentence(status, error)}</span>
          </p>
          {slow && status === 'connecting' && (
            <p className="muted text-sm">The model loads the first time a portfolio is used. This can take a few seconds.</p>
          )}
          {status !== 'idle' && (
            <div className="monitor-progress">
              <progress
                value={Math.max(done, 0)}
                max={totalRows || 1}
                aria-label="Replay progress"
              />
              <span className="num text-sm">
                Payment {formatNumber(Math.max(done, 0))} of {totalRows ? formatNumber(totalRows) : '…'}
              </span>
            </div>
          )}
        </div>
      </div>
    </Panel>
  )
}
