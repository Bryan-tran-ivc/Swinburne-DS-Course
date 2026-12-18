/**
 * SessionTally.jsx - running totals of the current monitor session: how many payments were
 * scored and flagged, and how the flags compare with the replay's known outcomes.
 *
 * "Caught", "missed" and "false alerts" need to know which replayed payments were really
 * fraud. That label exists only because the monitor replays labelled held-out data, so the
 * panel states that it is a demonstration. Fraud is also over-represented in the replay, so
 * precision here is higher than it would be on real traffic.
 */
import Notice from '../../components/Notice.jsx'
import Panel from '../../components/Panel.jsx'
import { formatNumber, formatPercent } from '../../lib/format.js'
import { tallyRates } from './monitorState.js'

/**
 * @param {object} props
 * @param {number} props.scored
 * @param {number} props.flagged
 * @param {{caught: number, missed: number, falseAlerts: number, clearedLegit: number}} props.tally
 * @returns {JSX.Element}
 */
export default function SessionTally({ scored, flagged, tally }) {
  const { precision, recall } = tallyRates(tally)
  const rows = [
    ['Payments scored', formatNumber(scored), null],
    ['Flagged for review', formatNumber(flagged), null],
    ['Fraud caught', formatNumber(tally.caught), 'Flagged and known to be fraud'],
    ['Fraud missed', formatNumber(tally.missed), 'Known fraud that was not flagged'],
    ['False alerts', formatNumber(tally.falseAlerts), 'Flagged but known to be legitimate'],
    ['Precision so far', formatPercent(precision), 'Caught ÷ all flagged'],
    ['Recall so far', formatPercent(recall), 'Caught ÷ all known fraud'],
  ]
  return (
    <Panel title="This session so far" subtitle="Counted since you pressed Start.">
      <div className="stack">
        <dl className="tally-list">
          {rows.map(([label, value, hint]) => (
            <div key={label} className="tally-list__row">
              <dt>
                {label}
                {hint && <span className="tally-list__hint">{hint}</span>}
              </dt>
              <dd className="num">{value}</dd>
            </div>
          ))}
        </dl>
        <Notice title="A demonstration on labelled replay data">
          <p>
            Caught, missed and false alerts use the known outcomes of the replayed payments, which a real payment would not have when
            scored. Fraud is over-represented in the replay, so precision here is flattering.
          </p>
        </Notice>
      </div>
    </Panel>
  )
}
