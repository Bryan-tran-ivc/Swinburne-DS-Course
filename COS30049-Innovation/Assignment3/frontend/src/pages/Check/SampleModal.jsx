/**
 * SampleModal.jsx - dialog that lists a dataset's stored sample payments so the analyst
 * can load one into the form.
 *
 * Samples are real rows from the dataset's validation data with a KNOWN outcome. They
 * exist for demonstration (so a first-time user has something to try), so the dialog
 * says so clearly and labels the outcome as "known outcome", never as a model verdict.
 * The list is fetched only while the dialog is open.
 */
import { useState } from 'react'
import { listSamples } from '../../api/datasets.js'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Modal from '../../components/Modal.jsx'
import Select from '../../components/Select.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { formatMoney } from '../../lib/format.js'

/** Filter choices; `value` is the `label` query parameter of the samples endpoint. */
const FILTERS = [
  { value: '', label: 'All samples' },
  { value: 'fraud', label: 'Known outcome: fraud' },
  { value: 'legit', label: 'Known outcome: legitimate' },
]

/** Words for the known outcome of a sample. */
const OUTCOME_WORDS = { fraud: 'Known outcome: fraud', legit: 'Known outcome: legitimate' }

function sampleSummary(summary) {
  if (!summary) return 'No summary'
  // The samples endpoint sends the amount and category together as display text.
  return summary.replace(/^(-?\d[\d,]*(?:\.\d+)?) UGX(?=, |$)/, (_, amount) =>
    formatMoney(Number(amount.replaceAll(',', '')), 'UGX'))
}

/**
 * @param {object} props
 * @param {boolean} props.open - whether the dialog is showing
 * @param {() => void} props.onClose
 * @param {string} props.datasetKey - dataset whose samples are listed
 * @param {string} props.datasetName - shown in the intro text
 * @param {number|null} props.currentId - id of the sample already loaded (marked in the list)
 * @param {(sampleId: number) => void} props.onPick - called with the chosen sample id
 * @returns {JSX.Element}
 */
export default function SampleModal({ open, onClose, datasetKey, datasetName, currentId, onPick }) {
  const [label, setLabel] = useState('')
  const { data, error, loading, reload } = useAsync(
    ({ signal }) => listSamples(datasetKey, { label, limit: 60 }, { signal }),
    [datasetKey, label],
    { enabled: open },
  )
  const items = data ? data.items : []

  return (
    <Modal open={open} onClose={onClose} title="Choose a sample payment" size="lg">
      <p>
        Choose a stored payment from <strong>{datasetName}</strong>. Each sample includes its recorded outcome so you can compare it with the model’s assessment.
      </p>
      <div className="sample-filter">
        <Select label="Filter by recorded outcome" value={label} onChange={setLabel} options={FILTERS} />
      </div>

      {loading && (
        <div className="stack" aria-busy="true" aria-label="Loading samples">
          {[0, 1, 2, 3, 4].map((n) => (
            <Skeleton key={n} height="2.75rem" />
          ))}
        </div>
      )}
      {error && <ErrorState error={error} onRetry={reload} title="The samples could not be loaded" />}
      {!loading && !error && items.length === 0 && (
        <EmptyState title="No samples match" message="Try another filter." />
      )}
      {!loading && !error && items.length > 0 && (
        <ul className="sample-list">
          {items.map((item) => (
            <li key={item.sample_id}>
              <button type="button" className="sample-item" onClick={() => onPick(item.sample_id)} aria-current={item.sample_id === currentId || undefined}>
                <span className="sample-item__id">Sample {item.sample_id}</span>
                <span className="sample-item__summary">{sampleSummary(item.summary)}</span>
                <span className="sample-item__outcome">{OUTCOME_WORDS[item.actual_label] || 'Outcome unknown'}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  )
}
