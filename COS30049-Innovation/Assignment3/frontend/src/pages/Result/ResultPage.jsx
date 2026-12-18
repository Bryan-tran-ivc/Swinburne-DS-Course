/**
 * ResultPage.jsx - "Risk result" (route /predictions/:id).
 *
 * This page owns the data: it loads the saved Prediction and the dataset's input schema,
 * and it performs the two changes a person can make (save a review, delete the result).
 * Every panel below is a small presentation component that receives plain props.
 *
 * Saving a review is OPTIMISTIC: the new decision is shown at once and rolled back with an
 * error message if the server refuses, so the interface feels immediate but never lies.
 */
import { useReportPortfolio } from '../../layout/PortfolioScope.jsx'
import { useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { getSchema } from '../../api/datasets.js'
import { deletePrediction, getPrediction, saveReview } from '../../api/predictions.js'
import Button from '../../components/Button.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useToast } from '../../components/Toast.jsx'
import { refreshContestedReview, useReviewUndo } from '../../hooks/useReviewUndo.js'
import { useAsync } from '../../hooks/useAsync.js'
import Icon from '../../components/Icon.jsx'
import PaymentScore from './PaymentScore.jsx'
import ComparePanel from './ComparePanel.jsx'
import ScenarioPanel from './ScenarioPanel.jsx'
import CaseReport from './CaseReport.jsx'
import ProfileChart from './ProfileChart.jsx'
import DeleteDialog from '../../components/DeleteDialog.jsx'
import ExplanationBox from './ExplanationBox.jsx'
import ExtrasPanel from './ExtrasPanel.jsx'
import InputsPanel from './InputsPanel.jsx'
import ResultHeader from './ResultHeader.jsx'
import ReviewPanel from '../../components/ReviewPanel.jsx'
import './result.css'

/**
 * Link to the Check page prefilled to score this result again with another model.
 * Only the dataset, model and sample can travel in a link.
 * @param {object} prediction
 * @returns {string}
 */
function rescoreLink(prediction) {
  const params = new URLSearchParams({ dataset: prediction.dataset, model: prediction.model.key })
  if (prediction.base_sample_id != null) params.set('sample', String(prediction.base_sample_id))
  return `/check?${params.toString()}`
}

/** Loading placeholder with the same rough shape as the loaded page. */
function ResultSkeleton() {
  return (
    <div className="stack" aria-busy="true" aria-label="Loading the result">
      <Skeleton height="11rem" />
      <Skeleton height="6rem" />
      <Skeleton height="12rem" />
    </div>
  )
}

/**
 * @returns {JSX.Element}
 */
export default function ResultPage() {
  const { id } = useParams()
  const { state } = useLocation()
  const navigate = useNavigate()
  const toast = useToast()
  const notifyReview = useReviewUndo()
  const [reviewVersion, setReviewVersion] = useState(0)
  const numericId = /^\d+$/.test(id) ? Number(id) : null // anything else cannot exist, so do not ask the server

  const result = useAsync(({ signal }) => getPrediction(numericId, { signal }), [numericId], { enabled: numericId !== null })
  useReportPortfolio(result.data?.dataset_name, result.data?.dataset)
  const datasetKey = result.data ? result.data.dataset : null
  const schema = useAsync(({ signal }) => getSchema(datasetKey, { signal }), [datasetKey], { enabled: datasetKey !== null })

  // The review the analyst just saved (or is saving). It wins over the loaded one for the same id.
  const [reviewOverride, setReviewOverride] = useState(null)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [analysisId, setAnalysisId] = useState(null)
  const interpretation = useRef(null)

  const loaded = result.data
  const prediction =
    loaded && reviewOverride && reviewOverride.id === loaded.id ? { ...loaded, review: reviewOverride.review } : loaded

  /**
   * Save the review with an optimistic update.
   * @param {{status: string, note: string}} draft
   * @returns {Promise<string|null>} an error message, or null when saved
   */
  async function handleSave(draft) {
    const previous = prediction.review
    setReviewOverride({ id: prediction.id, review: { ...previous, ...draft } }) // show it now
    try {
      const updated = await saveReview(prediction.id, { ...draft, expected: previous })
      setReviewOverride({ id: prediction.id, review: updated.review })
      notifyReview(prediction.id, previous, updated.review, review => {
        setReviewOverride({id: prediction.id, review}); setReviewVersion(v => v + 1)
      })
      return null
    } catch (error) {
      setReviewOverride({ id: prediction.id, review: previous }) // roll back
      if (error.status === 409) return refreshContestedReview(prediction.id, review => setReviewOverride({ id: prediction.id, review }))
      toast.error('The review was not saved.')
      return `${error.message} Your changes are still in the form; try again.`
    }
  }

  /**
   * Delete the result, then go back to the Check page.
   * @returns {Promise<string|null>} an error message, or null when deleted
   */
  async function handleDelete() {
    try {
      await deletePrediction(prediction.id)
      toast.success(`Result ${prediction.id} deleted.`)
      navigate('/check')
      return null
    } catch (error) {
      return error.message
    }
  }

  // ---- states other than "loaded" ----
  if (numericId === null || (result.error && result.error.status === 404)) {
    return (
      <div className="page result-missing">
        <PageHeader title="Result not found" />
        <EmptyState
          title="We could not find that result"
          message={`No saved result has the id “${id}”. It may have been deleted, or the link may be wrong.`}
          action={
            <Button variant="primary" to="/check">
              Check a payment
            </Button>
          }
        />
      </div>
    )
  }
  if (result.error) {
    return (
      <div className="page">
        <PageHeader title="Risk result" />
        <ErrorState error={result.error} onRetry={result.reload} title="The result could not be loaded" />
      </div>
    )
  }
  if (!prediction) {
    return (
      <div className="page">
        <PageHeader title="Risk result" description="Loading the saved result…" />
        <ResultSkeleton />
      </div>
    )
  }

  const fields = schema.data ? schema.data.fields : null
  const entityLabel = schema.data ? schema.data.entity_label : null
  const subject = prediction.dataset === 'baf' ? 'application' : 'payment'
  const nextStep = prediction.review.status !== 'new' ? 'Review recorded'
    : { high: `Review this ${subject} first`, medium: `Review this ${subject}`, low: 'Below the review cutoff' }[prediction.risk_level]

  return (
    <div className="page result-page">
      <div className="result-return">
        <Button variant="ghost" icon="chevronLeft" to={'/queue' + (state?.queueSearch || '?dataset=' + encodeURIComponent(prediction.dataset))}>CSV upload &amp; queue</Button>
        <span>Result #{prediction.id}</span>
      </div>
      <section className="result-hero fraudlens-hero" aria-label="Assessment">
        <div className="result-hero__copy">
          <p className="result-hero__portfolio">{prediction.dataset_name}</p>
          <PageHeader
            embedded
            title={nextStep || 'Saved assessment'}
            documentTitle={`Result ${prediction.id}`}
            description={`Scored with ${prediction.model.name}${prediction.model.is_final ? ' (final model)' : ''}.`}
          />
        </div>
        <PaymentScore prediction={prediction} />
        <div className="result-hero__actions">
          <a className="btn btn--primary btn--md" href="#review-decision">Go to decision <Icon name="chevronDown" size={15} /></a>
          <Button icon="chat" aria-controls="payment-analysis" onClick={() => {
            setAnalysisId(prediction.id)
            interpretation.current?.focus({ preventScroll: true })
            interpretation.current?.scrollIntoView({ block: 'start' })
          }}>Analyse with AI</Button>
          <Button to={`/check?dataset=${encodeURIComponent(prediction.dataset)}`}>Check another payment</Button>
        </div>
      </section>

      <div className="stack">
        <ResultHeader key={prediction.id} prediction={prediction} entityLabel={entityLabel} fields={fields} />

        <div className="layout-main-side result-layout">
          <section className="result-interpretation" id="payment-analysis" tabIndex={-1} ref={interpretation} aria-label="Payment explanation">
            <ExplanationBox
              key={prediction.id}
              predictionId={prediction.id}
              requested={analysisId === prediction.id}
              explanation={prediction.explanation}
            />
          </section>
          <section className="result-decision" id="review-decision" tabIndex={-1} aria-label="Review decision">
            <ReviewPanel
              key={prediction.id + '-' + reviewVersion}
              review={prediction.review}
              onSave={handleSave}
              onDelete={() => setDeleteOpen(true)}
            />
          </section>
          <div className="stack result-evidence">
            <ExtrasPanel prediction={prediction} entityLabel={entityLabel} />
          </div>
        </div>

        <ScenarioPanel prediction={prediction} schema={schema} key={'scenario-' + prediction.id} />
        <InputsPanel prediction={prediction} fields={fields} fieldsLoading={schema.loading} />
        <ProfileChart prediction={prediction} key={'profile-' + prediction.id} />
        <ComparePanel key={'compare-' + prediction.id} prediction={prediction} setupLink={rescoreLink(prediction)} />
        <CaseReport prediction={prediction} />
      </div>

      <DeleteDialog open={deleteOpen} id={prediction.id} onCancel={() => setDeleteOpen(false)} onConfirm={handleDelete} />
    </div>
  )
}
