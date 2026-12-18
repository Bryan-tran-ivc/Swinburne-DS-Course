/**
 * ExtrasPanel.jsx - supporting facts beside the score: the expected amount against the
 * actual amount, the KMeans behaviour group, and where the history values came from.
 *
 * Wording is deliberately neutral: an amount far above the expected
 * one is a fact about the amount, and a behaviour group describes a pattern, it is not a
 * verdict. The panel renders only the parts that exist for this dataset.
 */
import Panel from '../../components/Panel.jsx'
import { amountGapInWords, clusterInWords, historySourceInWords } from '../../lib/describe.js'
import { formatMoney, formatScore } from '../../lib/format.js'

/**
 * A thin bar showing `value` against `limit`; the limit is drawn at 50% of the track so
 * going over it is visible. The numbers are printed beside it, so the bar is decoration.
 * @param {object} props
 * @param {number} props.value
 * @param {number} props.limit
 * @returns {JSX.Element}
 */
function LimitBar({ value, limit }) {
  const share = limit > 0 ? Math.min(100, (value / limit) * 50) : 0
  return (
    <div className="limit-bar" aria-hidden="true">
      <div className="limit-bar__fill" style={{ width: `${share}%` }} />
      <div className="limit-bar__limit" />
    </div>
  )
}

/**
 * @param {object} props
 * @param {object} props.prediction - the Prediction object
 * @param {string|null} [props.entityLabel] - schema `entity_label`
 * @returns {JSX.Element}
 */
export default function ExtrasPanel({ prediction, entityLabel }) {
  const { extras = {} } = prediction
  const amount = extras.expected_amount
  const cluster = extras.cluster

  return (
    <Panel title="For comparison">
      <div className="extras">
        {amount && (
          <section className="extras__block" aria-labelledby="extras-amount">
            <h3 id="extras-amount" className="extras__title">
              Expected amount
            </h3>
            <dl className="extras__facts">
              <div>
                <dt>Actual</dt>
                <dd className="num">{formatMoney(amount.actual, amount.currency)}</dd>
              </div>
              <div>
                <dt>Expected for this history</dt>
                <dd className="num">{formatMoney(amount.expected, amount.currency)}</dd>
              </div>
            </dl>
            <p>{amountGapInWords(amount)}</p>
          </section>
        )}

        {cluster && (
          <section className="extras__block" aria-labelledby="extras-cluster">
            <h3 id="extras-cluster" className="extras__title">
              Behaviour group
            </h3>
            <dl className="extras__facts">
              <div>
                <dt>Group</dt>
                <dd>{cluster.group}</dd>
              </div>
              <div>
                <dt>Distance</dt>
                <dd className="num">{formatScore(cluster.distance)}</dd>
              </div>
              <div>
                <dt>Group limit</dt>
                <dd className="num">{formatScore(cluster.threshold)}</dd>
              </div>
            </dl>
            <LimitBar value={cluster.distance} limit={cluster.threshold} />
            <p>{clusterInWords(cluster)}</p>
          </section>
        )}

        <section className="extras__block" aria-labelledby="extras-history">
          <h3 id="extras-history" className="extras__title">
            History
          </h3>
          <p>
            {historySourceInWords(prediction.history_source, {
              entityLabel,
              entityId: prediction.entity_id,
            })}
          </p>
        </section>
      </div>
    </Panel>
  )
}
