/**
 * QueueDrawer.jsx - the detail view of one queue row, shown beside the list so the analyst
 * can review a result without leaving the queue.
 *
 * It shows what the result page's top half shows (risk, score against threshold, the
 * explanation and the factors) and reuses the same ReviewPanel and DeleteDialog, so a
 * decision is made and confirmed exactly as it is on the full page. A link opens the full
 * result for the charts and the "compare all models" view.
 *
 * Presentation only: saving and deleting are done by the queue page, which owns the data.
 */
import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { openResult } from '../../lib/resultNavigation.js'
import Button from '../../components/Button.jsx'
import DeleteDialog from '../../components/DeleteDialog.jsx'
import Drawer from '../../components/Drawer.jsx'
import ReviewPanel from '../../components/ReviewPanel.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import ScoreGauge from '../../components/ScoreGauge.jsx'
import { SOURCE_LABELS } from '../../lib/describe.js'
import { formatDateTime } from '../../lib/format.js'

/** Words for the known outcome of a demonstration payment. */
const OUTCOME_WORDS = { fraud: 'Fraud', legit: 'Legitimate' }

/**
 * @param {object} props
 * @param {object|null} props.prediction - the Prediction to show, or null when the drawer is closed
 * @param {() => void} props.onClose
 * @param {(draft: {status: string, note: string}) => Promise<string|null>} props.onSave - resolves to an error message or null
 * @param {() => Promise<string|null>} props.onDelete - resolves to an error message or null
 * @returns {JSX.Element}
 */
export default function QueueDrawer({ prediction, onClose, onSave, onDelete, initialStatus }) {
  const [deleteOpen, setDeleteOpen] = useState(false)
  const p = prediction
  const navigate = useNavigate()
  const {search} = useLocation()

  /** Delete, and close the confirmation only when it worked. */
  async function handleDelete() {
    const message = await onDelete()
    if (!message) setDeleteOpen(false)
    return message
  }

  return (
    <>
      <Drawer
        open={p !== null}
        onClose={onClose}
        title={p ? `Result ${p.id}` : 'Result'}
        footer={
          p && (
            <Button to={`/predictions/${p.id}`} icon="check_payment" onClick={e => {
              if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return
              e.preventDefault(); openResult(navigate, p.id, {state:{queueSearch:search}})
            }}>
              Open the full result
            </Button>
          )
        }
      >
        {p && (
          <div className="stack">
            <div className="row">
              <RiskBadge level={p.risk_level} size="lg" />
              <strong>{p.flagged ? 'Flagged: review this payment.' : 'Not flagged.'}</strong>
            </div>
            <ScoreGauge score={p.score} threshold={p.threshold} highThreshold={p.high_threshold} scoreRatio={p.score_ratio} scoreKind={p.score_kind} />

            <blockquote className="drawer-explanation">
              <p>{p.explanation ? p.explanation.text : 'No explanation was recorded.'}</p>
            </blockquote>

            {p.factors && p.factors.length > 0 && (
              <div>
                <h3 className="drawer-heading">What moved the score</h3>
                <ul className="drawer-list">
                  {p.factors.map((factor) => (
                    <li key={factor.field}>
                      <strong>{factor.label}</strong> {factor.direction} the score.
                    </li>
                  ))}
                </ul>
                <p className="muted text-sm">Factors describe the model’s score, not anyone’s intent.</p>
              </div>
            )}

            <ReviewPanel key={p.id} review={p.review} initialStatus={initialStatus} onSave={onSave} onDelete={() => setDeleteOpen(true)} />
            <details className="queue-record-details">
              <summary>Check details</summary>
              <dl className="kv">
                <div>
                  <dt>Portfolio</dt>
                  <dd>{p.dataset_name}</dd>
                </div>
                <div>
                  <dt>Model</dt>
                  <dd>{p.model.name}</dd>
                </div>
                <div>
                  <dt>Checked</dt>
                  <dd>{formatDateTime(p.created_at)}</dd>
                </div>
                <div>
                  <dt>Source</dt>
                  <dd>{SOURCE_LABELS[p.source] || p.source}</dd>
                </div>
                {p.entity_id && (
                  <div>
                    <dt>Entity ID</dt>
                    <dd>{p.entity_id}</dd>
                  </div>
                )}
                {p.batch_id && (
                  <div>
                    <dt>Batch</dt>
                    <dd>{p.batch_id}</dd>
                  </div>
                )}
                {p.actual_label && (
                  <div>
                    <dt>Known outcome (demonstration data)</dt>
                    <dd>{OUTCOME_WORDS[p.actual_label] || p.actual_label}</dd>
                  </div>
                )}
              </dl>
            </details>
          </div>
        )}
      </Drawer>
      {p && <DeleteDialog open={deleteOpen} id={p.id} onCancel={() => setDeleteOpen(false)} onConfirm={handleDelete} />}
    </>
  )
}
