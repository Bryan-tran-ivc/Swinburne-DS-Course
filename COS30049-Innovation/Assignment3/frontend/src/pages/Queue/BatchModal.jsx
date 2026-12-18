/**
 * BatchModal.jsx - "Check a CSV file": score many payments at once.
 *
 * The dialog moves through four stages:
 *   form     choose dataset and model, download the template, drop a file; the file is
 *            checked in the browser first (type, size, UTF-8, columns, row count)
 *   working  the file is uploading or the server is scoring it
 *   errors   the server rejected rows: nothing was scored, here is the list
 *   done     the batch was scored and saved: a summary and a link to its queue view
 *
 * The page mounts this component only while it is open, so every opening starts clean.
 *
 * Honesty about time: the server validates every row, then scores them, and a big file
 * takes a while. The dialog says so, shows how long it has been waiting, and lets the
 * analyst stop waiting (the server may still finish; the queue will show it).
 */
import { useEffect, useRef, useState } from 'react'
import { getSchema } from '../../api/datasets.js'
import { uploadBatch } from '../../api/predictions.js'
import Button from '../../components/Button.jsx'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import FileDrop from '../../components/FileDrop.jsx'
import Icon from '../../components/Icon.jsx'
import Modal from '../../components/Modal.jsx'
import ModelPicker from '../../components/ModelPicker.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { MAX_BATCH_BYTES, MAX_BATCH_ROWS, buildTemplate, checkBatchFile, downloadFile } from '../../lib/csv.js'
import BatchErrors from './BatchErrors.jsx'
import BatchSummary from './BatchSummary.jsx'

/**
 * Progress while a file is on its way and while the server works.
 * @param {object} props
 * @param {number|null} props.uploaded - fraction uploaded (0..1), or null when unknown
 * @param {number} props.seconds - seconds waited so far
 * @returns {JSX.Element}
 */
function WorkingView({ uploaded, seconds }) {
  const sending = uploaded !== null && uploaded < 1
  return (
    <div className="stack" role="status" aria-live="polite">
      <p className="batch-working__title">{sending ? 'Sending the file…' : 'The server is checking and scoring your rows…'}</p>
      {/* No value = an indeterminate bar: the server cannot say how far along it is. */}
      <progress className="batch-progress" value={sending ? uploaded : undefined} max={1} aria-label="Batch progress" />
      <p className="muted text-sm">Waited {seconds} s.</p>
      <p className="muted text-sm">
        Large files take a while: every row is checked first, then each one is scored and explained. A file of 2,000 rows can take several
        minutes. Keep this window open.
      </p>
    </div>
  )
}

/**
 * @param {object} props
 * @param {object[]} props.datasets - catalog datasets
 * @param {string} props.initialDataset - dataset key chosen in the queue
 * @param {() => void} props.onClose
 * @param {(result: {batch_id: string, summary: object}, dataset: string) => void} props.onScored - a batch was saved (the queue reloads)
 * @param {(batchId: string, dataset: string) => void} props.onShowBatch - filter the queue to the batch
 * @returns {JSX.Element}
 */
export default function BatchModal({ datasets, initialDataset, onClose, onScored, onShowBatch }) {
  const [datasetKey, setDatasetKey] = useState(initialDataset)
  const dataset = datasets.find((d) => d.key === datasetKey) || datasets[0]
  const [modelKey, setModelKey] = useState(dataset.final_model)
  const [file, setFile] = useState(null)
  const [check, setCheck] = useState(null) // {file, dataset, ok, problems, rows}
  const [stage, setStage] = useState('form')
  const [uploaded, setUploaded] = useState(null)
  const [seconds, setSeconds] = useState(0)
  const [failure, setFailure] = useState(null) // {message, rows, fields}
  const [result, setResult] = useState(null)
  const abortRef = useRef(null)

  const schema = useAsync(({ signal }) => getSchema(datasetKey, { signal }), [datasetKey])

  // Check the chosen file as soon as the dataset's columns are known. State is set in the
  // promise callback, never directly in the effect.
  useEffect(() => {
    if (!file || !schema.data) return undefined
    let cancelled = false
    checkBatchFile(file, schema.data).then((outcome) => {
      if (!cancelled) setCheck({ file, dataset: datasetKey, ...outcome })
    })
    return () => {
      cancelled = true
    }
  }, [file, schema.data, datasetKey])

  // Count seconds while the server works.
  useEffect(() => {
    if (stage !== 'working') return undefined
    const started = Date.now()
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [stage])

  // A check belongs to one file and one dataset; anything else is out of date.
  const currentCheck = check && check.file === file && check.dataset === datasetKey ? check : null

  /** Change dataset: the model, file and check no longer apply. */
  function changeDataset(key) {
    setDatasetKey(key)
    setModelKey(datasets.find((d) => d.key === key).final_model)
    setFile(null)
    setCheck(null)
    setFailure(null)
  }

  /** Save the template for the chosen dataset. */
  function downloadTemplate() {
    if (schema.data) downloadFile(buildTemplate(schema.data), `fraudlens-template-${datasetKey}.csv`)
  }

  /** Send the file and handle the three possible outcomes. */
  async function upload() {
    const controller = new AbortController()
    abortRef.current = controller
    setStage('working')
    setUploaded(0)
    setSeconds(0)
    setFailure(null)
    try {
      const response = await uploadBatch(
        { file, dataset: datasetKey, model: modelKey },
        {
          signal: controller.signal,
          onUploadProgress: (event) => setUploaded(event.total ? event.loaded / event.total : null),
        },
      )
      setResult(response)
      setStage('done')
      onScored(response, datasetKey)
    } catch (error) {
      if (error.code === 'cancelled') {
        setStage('form')
        setFailure({ message: 'You stopped waiting. The server may still finish this file; if it does, the batch appears in the queue.', rows: [] })
        return
      }
      if (error.rows && error.rows.length > 0) {
        setFailure({ message: error.message, rows: error.rows })
        setStage('errors')
      } else {
        // Unknown column (fields), file too large, not CSV, or a server problem.
        const detail = error.fields && error.fields.length > 0 ? ` ${error.fields.map((f) => f.message).join(' ')}` : ''
        setFailure({ message: `${error.message}${detail}`, rows: [] })
        setStage('form')
      }
    }
  }

  const footerByStage = {
    form: (
      <>
        <Button variant="ghost" onClick={onClose}>
          Cancel
        </Button>
        <Button variant="primary" icon="upload" disabled={!currentCheck || !currentCheck.ok} onClick={upload}>
          Score the file
        </Button>
      </>
    ),
    working: (
      <Button variant="ghost" onClick={() => abortRef.current && abortRef.current.abort()}>
        Stop waiting
      </Button>
    ),
    errors: (
      <>
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
        <Button
          variant="primary"
          onClick={() => {
            setStage('form')
            setFile(null)
            setCheck(null)
            setFailure(null)
          }}
        >
          Choose another file
        </Button>
      </>
    ),
    done: (
      <>
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
        <Button variant="primary" onClick={() => onShowBatch(result.batch_id, datasetKey)}>
          Show this batch in the queue
        </Button>
      </>
    ),
  }

  return (
    <Modal open onClose={stage === 'working' ? () => {} : onClose} title="Check a CSV file" size="lg" footer={footerByStage[stage]}>
      {stage === 'form' && (
        <div className="stack">
          <div className="layout-2">
            <DatasetSelect datasets={datasets} value={datasetKey} onChange={changeDataset} />
            <ModelPicker dataset={dataset} value={modelKey} onChange={setModelKey} />
          </div>
          <div className="row">
            <Button icon="download" onClick={downloadTemplate} disabled={!schema.data}>
              Download the template
            </Button>
            <span className="muted text-sm">
              {schema.loading ? 'Loading the columns…' : schema.error ? schema.error.message : 'A header and one example row for this portfolio.'}
            </span>
          </div>
          <FileDrop
            label="CSV file of payments"
            file={file}
            onFile={(chosen) => {
              setFile(chosen)
              setCheck(null)
              setFailure(null)
            }}
            accept=".csv"
            maxBytes={MAX_BATCH_BYTES}
            help={`UTF-8 CSV with a header row. At most 2 MB and ${MAX_BATCH_ROWS.toLocaleString('en-AU')} rows. Columns are the portfolio’s input names, plus optional entity_id and base_sample_id; an empty cell means “not sent”.`}
          />
          {file && !currentCheck && <p className="muted text-sm">Checking the file…</p>}
          {currentCheck && currentCheck.ok && (
            <p className="field__message" role="status">
              <Icon name="check" size={16} />
              <span>
                The columns look right: {currentCheck.rows.toLocaleString('en-AU')} row{currentCheck.rows === 1 ? '' : 's'} ready to score.
              </span>
            </p>
          )}
          {currentCheck && !currentCheck.ok && (
            <div className="batch-banner" role="alert">
              <Icon name="error" size={20} />
              <ul className="batch-problems">
                {currentCheck.problems.map((problem) => (
                  <li key={problem}>{problem}</li>
                ))}
              </ul>
            </div>
          )}
          {failure && (
            <p className="field__message field__message--error" role="alert">
              <Icon name="error" size={16} />
              <span>{failure.message}</span>
            </p>
          )}
        </div>
      )}
      {stage === 'working' && <WorkingView uploaded={uploaded} seconds={seconds} />}
      {stage === 'errors' && failure && <BatchErrors rows={failure.rows} message={failure.message} fileName={file ? file.name : 'batch.csv'} />}
      {stage === 'done' && result && <BatchSummary batchId={result.batch_id} summary={result.summary} />}
    </Modal>
  )
}
