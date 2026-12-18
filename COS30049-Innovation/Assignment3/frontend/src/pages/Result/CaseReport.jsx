import { useState } from 'react'
import { exportPredictionsFile } from '../../api/predictions.js'
import Button from '../../components/Button.jsx'
import { useToast } from '../../components/Toast.jsx'
import { downloadFile } from '../../lib/csv.js'
import { REVIEW_STATUS_LABELS } from '../../lib/describe.js'
import { formatDateTime, formatScore, formatScoreChange } from '../../lib/format.js'
import ReceiptEngraving from './ReceiptEngraving.jsx'

export default function CaseReport({ prediction: p }) {
  const [busy, setBusy] = useState(false)
  const toast = useToast()
  async function download() {
    setBusy(true)
    try {
      const { blob } = await exportPredictionsFile({ dataset: p.dataset, prediction_id: p.id })
      downloadFile(blob, `fraudlens-${p.dataset}-case-${p.id}.csv`)
    } catch (e) { toast.error(e.message) } finally { setBusy(false) }
  }
  return <>
    <div className="row"><Button loading={busy} onClick={download}>Export result CSV</Button><Button onClick={() => window.print()}>Print case report</Button></div>
    <article className="case-report">
      <ReceiptEngraving riskLevel={p.risk_level} /><p>FraudLens · {p.dataset_name}</p><h1>Case report #{p.id}</h1>
      <p>{p.model.name} · {formatDateTime(p.created_at)}</p>
      <h2>Saved assessment</h2><p><strong>{formatScore(p.score, p.score_kind)}</strong> · {p.risk_level} risk · review cutoff {formatScore(p.threshold, p.score_kind)}</p>
      <p>{p.flagged ? 'The score met the review cutoff.' : 'The score was below the review cutoff.'} A flag requests analyst review.</p>
      <h2>Recorded factors</h2>{p.factors.length ? <ul>{p.factors.map(f => <li key={f.field}>{f.label} · {f.direction} the score by {formatScoreChange(Math.abs(f.delta), p.score_kind)}</li>)}</ul> : <p>No material individual factor recorded.</p>}
      <h2>Review</h2><p>{REVIEW_STATUS_LABELS[p.review.status]} {p.review.reviewed_by && `· ${p.review.reviewed_by}`}</p><p>{p.review.note || 'No review note recorded.'}</p>
    </article>
  </>
}
