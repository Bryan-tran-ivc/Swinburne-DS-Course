/**
 * PaymentForm.jsx - everything on the Check page that depends on ONE dataset: the
 * schema-driven form, the sample dialog and banner, the entity ID box, submitting, and
 * the in-place "compare all models" result.
 *
 * CheckPage gives this component a `key` equal to the dataset, so switching dataset
 * throws all of its state away (typed values, entity ID, errors, comparison). That is
 * deliberate: datasets are never mixed.
 *
 * Data fetching and submitting live here; presentation is in the child components.
 */
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { openResult } from '../../lib/resultNavigation.js'
import { getSample, getSchema } from '../../api/datasets.js'
import { comparePrediction, createPrediction } from '../../api/predictions.js'
import Button from '../../components/Button.jsx'
import DynamicForm from '../../components/DynamicForm.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import ModelComparison from '../../components/ModelComparison.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import TextField from '../../components/TextField.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { useDelayedFlag } from '../../hooks/useDelayedFlag.js'
import { entityIdLabel } from '../../lib/datasetInfo.js'
import { formatMoney } from '../../lib/format.js'
import SampleBanner from './SampleBanner.jsx'
import SampleModal from './SampleModal.jsx'
import SampleOnlyForm from './SampleOnlyForm.jsx'

/** Stable empty list so DynamicForm does not see "new" server errors on every render. */
const NO_ERRORS = []

/**
 * @param {object} props
 * @param {object} props.dataset - catalog entry of the chosen dataset
 * @param {string} props.modelKey - chosen model (the dataset's final model by default)
 * @param {number|null} props.sampleId - sample the form starts from, if any (kept in the URL by CheckPage)
 * @param {(id: number|null) => void} props.onSampleChange - ask CheckPage to load or clear a sample
 * @returns {JSX.Element}
 */
export default function PaymentForm({ dataset, modelKey, sampleId, onSampleChange }) {
  const navigate = useNavigate()
  const schema = useAsync(({ signal }) => getSchema(dataset.key, { signal }), [dataset.key])
  const sample = useAsync(({ signal }) => getSample(dataset.key, sampleId, { signal }), [dataset.key, sampleId], {
    enabled: sampleId != null,
  })

  const [entityId, setEntityId] = useState('')
  const [epoch, setEpoch] = useState(0) // bumped by "Fill example values" to restart the form
  const [pickerOpen, setPickerOpen] = useState(false)
  const [editingSample, setEditingSample] = useState(null)
  const [busy, setBusy] = useState(null) // 'save' | 'compare' | null
  const [serverErrors, setServerErrors] = useState(NO_ERRORS)
  const [submitError, setSubmitError] = useState(null)
  const [comparison, setComparison] = useState(null)
  const slow = useDelayedFlag(busy !== null, 1000)

  const [lastRun, setLastRun] = useState(null) // what "Try again" repeats
  const intent = useRef('save') // which button started the current submit
  const compareRef = useRef(null)
  const sampleHeading = useRef(null)
  const editFields = useRef(null)
  const browseSamples = useRef(null)
  const focusPickedSample = useRef(false)
  const focusBrowse = useRef(false)

  useEffect(() => {
    if (sample.data && focusPickedSample.current && sampleHeading.current) {
      sampleHeading.current.focus()
      focusPickedSample.current = false
    }
  }, [sample.data])

  useEffect(() => {
    if (sampleId == null && focusBrowse.current && browseSamples.current) {
      browseSamples.current.focus()
      focusBrowse.current = false
    }
  }, [sampleId])

  useEffect(() => {
    if (editingSample != null && editingSample === sampleId) {
      editFields.current?.querySelector('input:not([type="hidden"]), select')?.focus()
    }
  }, [editingSample, sampleId])

  // Move focus to the comparison when it arrives so keyboard and screen-reader users land on it.
  useEffect(() => {
    if (comparison && compareRef.current) {
      compareRef.current.focus()
      compareRef.current.scrollIntoView({ block: 'start' })
    }
  }, [comparison])

  const isSampleOnly = dataset.input_mode === 'sample'
  const entityLabel = schema.data ? schema.data.entity_label : null

  /**
   * Send the payment: save it (and open the result) or just compare all models.
   * @param {'save'|'compare'} mode
   * @param {Record<string, unknown>} fields - the `fields` object of the request
   */
  async function execute(mode, fields) {
    if (busy) return
    setLastRun({ mode, fields })
    setBusy(mode)
    setSubmitError(null)
    setServerErrors(NO_ERRORS)
    setComparison(null)
    const body = { dataset: dataset.key, base_sample_id: sampleId, entity_id: entityId.trim() || null, fields }
    try {
      if (mode === 'compare') {
        setComparison(await comparePrediction(body))
      } else {
        const saved = await createPrediction({ ...body, model: modelKey === dataset.final_model ? null : modelKey })
        openResult(navigate, saved.id)
      }
    } catch (error) {
      // A 422 lists the fields at fault: show them on the form itself. Anything else is a message with retry.
      if (error.status === 422 && error.fields?.length > 0 && !isSampleOnly) {
        setServerErrors(error.fields)
        setEditingSample(sampleId)
      } else setSubmitError(withFieldMessages(error))
    } finally {
      setBusy(null)
    }
  }

  /** DynamicForm calls this with valid data; `intent` tells us which button was pressed. */
  function handleFormSubmit(result) {
    execute(intent.current, result.fields)
  }

  /** The secondary button: set the intent, then let the form validate and submit as usual. */
  function handleCompareClick(event) {
    intent.current = 'compare'
    event.currentTarget.form.requestSubmit() // the submit handler runs synchronously
    intent.current = 'save'
  }

  function pickSample(id) {
    setPickerOpen(false)
    setComparison(null)
    setServerErrors(NO_ERRORS)
    setSubmitError(null)
    setLastRun(null)
    setEditingSample(null)
    setEntityId('')
    focusPickedSample.current = id != null
    focusBrowse.current = id == null
    if (id === sampleId && id != null) {
      requestAnimationFrame(() => sampleHeading.current?.focus())
      focusPickedSample.current = false
    }
    onSampleChange(id)
  }

  function fillExample() {
    setComparison(null)
    setServerErrors(NO_ERRORS)
    setSubmitError(null)
    setLastRun(null)
    if (sampleId != null) onSampleChange(null)
    setEpoch((n) => n + 1)
  }

  /** Body of the form panel, depending on what has loaded. */
  function renderBody() {
    if (schema.loading || (sampleId != null && sample.loading)) {
      return (
        <div className="stack" aria-busy="true" aria-label="Loading the form">
          <Skeleton height="2.75rem" />
          <Skeleton height="2.75rem" />
          <Skeleton height="2.75rem" />
        </div>
      )
    }
    if (schema.error) return <ErrorState error={schema.error} onRetry={schema.reload} title="The form could not be loaded" />
    if (sampleId != null && sample.error) {
      return (
        <div className="stack">
          <ErrorState
            error={sample.error}
            title="This sample could not be loaded"
            onRetry={sample.error.status === 404 ? undefined : sample.reload}
          />
          <div className="row">
            <Button onClick={() => setPickerOpen(true)}>Choose another sample</Button>
            {!isSampleOnly && <Button variant="ghost" onClick={() => pickSample(null)}>Enter payment details</Button>}
          </div>
        </div>
      )
    }

    const sampleLoaded = sampleId != null && sample.data
    const quickCheck = sampleLoaded && (isSampleOnly || editingSample !== sampleId)
    const preview = quickCheck ? schema.data.fields.filter((field) =>
      (field.group || 'main') === 'main' && sample.data.inputs[field.name] != null,
    ).slice(0, 3) : []
    return (
      <>
        {sampleLoaded ? (
          <SampleBanner
            sampleId={sampleId}
            actualLabel={sample.data.actual_label}
            headingRef={sampleHeading}
            busy={Boolean(busy)}
            onClear={() => pickSample(null)}
            onChange={() => setPickerOpen(true)}
          />
        ) : (
          <div className="check-sample-start">
            <span className="check-sample-start__icon"><Icon name="check_payment" size={24} /></span>
            <div>
              <h3>{isSampleOnly ? 'Choose a stored payment' : 'Start with a sample'}</h3>
              <p>{isSampleOnly ? 'This portfolio uses stored payments with anonymised inputs.' : 'Use a payment with a known outcome to try this model.'}</p>
            </div>
            <Button ref={browseSamples} disabled={Boolean(busy)} onClick={() => setPickerOpen(true)}>Browse samples</Button>
          </div>
        )}
        {preview.length > 0 && (
          <dl className="check-sample-facts">
            {preview.map((field) => (
              <div key={field.name}>
                <dt>{field.label || field.name}</dt>
                <dd>{field.unit === 'UGX' && typeof sample.data.inputs[field.name] === 'number'
                  ? formatMoney(sample.data.inputs[field.name], field.unit)
                  : String(sample.data.inputs[field.name]) + (field.unit ? ` ${field.unit}` : '')}</dd>
              </div>
            ))}
          </dl>
        )}
        {quickCheck ? (
          <SampleOnlyForm
            busy={busy}
            slow={slow}
            onRun={(mode) => execute(mode, {})}
            onEdit={isSampleOnly ? undefined : () => setEditingSample(sampleId)}
          />
        ) : !isSampleOnly && (
          <fieldset ref={editFields} className="check-form-fields" disabled={Boolean(busy)} aria-label="Payment details">
            <DynamicForm
              key={`${sampleId ?? 'none'}-${epoch}`}
              idPrefix="check"
              fields={schema.data.fields}
              initialValues={sampleLoaded ? sample.data.inputs : undefined}
              sendOnlyChanged={Boolean(sampleLoaded)}
              serverErrors={serverErrors}
              submitting={busy === 'save'}
              onSubmit={handleFormSubmit}
              extraActions={
                <>
                  <Button loading={busy === 'compare'} disabled={busy === 'save'} onClick={handleCompareClick}>
                    Compare all models
                  </Button>
                  {slow && (
                    <p className="form-actions__note text-sm muted" role="status">
                      Loading the portfolio’s models. Your check will continue automatically.
                    </p>
                  )}
                </>
              }
            >
              {entityLabel && (
                <TextField
                  id="check-entity-id"
                  label={`${entityIdLabel(entityLabel)} (optional)`}
                  value={entityId}
                  onChange={setEntityId}
                  maxLength={80}
                  help="Use the same ID as an earlier check to include its payment history."
                />
              )}
            </DynamicForm>
          </fieldset>
        )}
        {submitError && (
          <ErrorState
            error={submitError}
            title="The payment could not be checked"
            onRetry={lastRun ? () => execute(lastRun.mode, lastRun.fields) : undefined}
          />
        )}
      </>
    )
  }

  return (
    <div className="stack">
      <Panel
        title={sampleId != null ? 'Stored payment' : 'Payment entry'}
        className="check-entry"
        actions={!isSampleOnly && sampleId == null && (
          <Button size="sm" variant="ghost" disabled={Boolean(busy)} onClick={fillExample}>
            Restore example values
          </Button>
        )}
      >
        {renderBody()}
      </Panel>

      {comparison && (
        <div ref={compareRef} tabIndex={-1} className="focus-region" aria-label="Comparison of all models">
          <Panel title="Model comparison" subtitle="Use Check payment to save a result to the review queue.">
            <ModelComparison results={comparison.results} />
          </Panel>
        </div>
      )}

      <SampleModal
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        datasetKey={dataset.key}
        datasetName={dataset.name}
        currentId={sampleId}
        onPick={pickSample}
      />
    </div>
  )
}

/**
 * For errors shown as one message (not on the form), append the field messages so the
 * analyst still sees which values were refused.
 * @param {{message: string, fields?: Array<{field?: string, message: string}>}} error - ApiError
 * @returns {object} the same error with a fuller message
 */
function withFieldMessages(error) {
  if (!error.fields || error.fields.length === 0) return error
  const details = error.fields.map((f) => (f.field ? `${f.field}: ${f.message}` : f.message)).join(' ')
  return { ...error, message: `${error.message} ${details}` }
}
