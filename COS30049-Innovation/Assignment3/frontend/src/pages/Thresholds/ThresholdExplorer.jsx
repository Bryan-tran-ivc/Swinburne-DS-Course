/**
 * ThresholdExplorer.jsx - the working part of the Threshold page for ONE dataset and
 * model. The page gives it `key={dataset/model}`, so a new model starts from a clean state
 * (back at the model's own threshold) and the curve is requested once per model.
 *
 * Requests:
 *   1. the base request (no threshold) returns the curve, the histogram, the model's own
 *      threshold and the numbers at that threshold. It does not repeat while the slider moves.
 *   2. a second request with `threshold=` returns the numbers at the chosen threshold. It
 *      is debounced, so dragging the slider sends one request when the thumb rests.
 *
 * Everything here comes from VALIDATION scores. Nothing on this page reads test data or
 * changes a saved prediction or the model's stored threshold.
 */
import { useMemo, useState } from 'react'
import { getThresholds } from '../../api/thresholds.js'
import Button from '../../components/Button.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { useDebouncedValue } from '../../hooks/useDebouncedValue.js'
import { useDelayedFlag } from '../../hooks/useDelayedFlag.js'
import { useKeepPrevious } from '../../hooks/useKeepPrevious.js'
import { formatNumber, formatScore } from '../../lib/format.js'
import ComparisonCards from './ComparisonCards.jsx'
import ThresholdControl from './ThresholdControl.jsx'
import ReviewCapacity from './ReviewCapacity.jsx'
import { AlertsPanel, PrCurvePanel, RatesPanel, SplitPanel } from './ThresholdCharts.jsx'
import { SCORE_KIND_HELP, summarySentence } from './thresholdMath.js'

/**
 * @param {object} props
 * @param {string} props.datasetKey
 * @param {string} props.modelKey
 * @returns {JSX.Element}
 */
export default function ThresholdExplorer({ datasetKey, modelKey, showCapacity }) {
  const [threshold, setThreshold] = useState(null) // null = the model's own threshold
  const [controlVersion, setControlVersion] = useState(0)
  const [showCharts, setShowCharts] = useState(false)
  const debounced = useDebouncedValue(threshold, 250)

  const base = useAsync(({ signal }) => getThresholds(datasetKey, { model: modelKey }, { signal }), [datasetKey, modelKey])
  const chosen = useAsync(
    ({ signal }) => getThresholds(datasetKey, { model: modelKey, threshold: debounced }, { signal }),
    [datasetKey, modelKey, debounced],
    { enabled: debounced !== null },
  )
  const chosenData = useKeepPrevious(chosen.data)
  const slow = useDelayedFlag(base.loading, 1000)

  // The numbers at the chosen threshold. Until the answer for the newest threshold has
  // arrived, show the last answer (and say so), not a blank card.
  const at = useMemo(() => {
    if (!base.data) return null
    if (threshold !== null && debounced !== null && chosenData) return { threshold: chosenData.threshold, metrics: chosenData.at_threshold }
    return { threshold: base.data.default_threshold, metrics: base.data.at_default }
  }, [base.data, threshold, debounced, chosenData])

  if (base.error) {
    return <ErrorState error={base.error} onRetry={base.reload} title="The threshold curve could not be loaded" />
  }
  if (!base.data) {
    return (
      <div className="stack" aria-busy="true" aria-label="Loading the threshold curve">
        <Skeleton height="8rem" />
        <Skeleton height="14rem" />
        {slow && <p className="muted">Loading the model for the first time. This can take a few seconds.</p>}
      </div>
    )
  }

  const data = base.data
  const current = threshold === null ? data.default_threshold : threshold
  const isDefault = current === data.default_threshold
  const updating = !isDefault && (debounced !== threshold || chosen.loading)
  const frauds = data.validation_frauds
  const marker = at.threshold === current ? at : null

  return (
    <div className="threshold-workbench">
      <Panel className="threshold-workbench__input" title="Adjust the alert cutoff">
        <div className="stack">
          <div className="threshold-recommendation">
            <div>
              <strong>Recommended cutoff</strong>
              <span className="threshold-recommendation__value">{formatScore(data.default_threshold, data.score_kind)}</span>
            </div>
            <p>
              {data.model_name} achieved its highest F1 on the validation payments at this cutoff.
              F1 balances how many flags were correct with how much fraud the model caught.
            </p>
          </div>
          <p className="threshold-rule">{SCORE_KIND_HELP[data.score_kind]}</p>
          <ThresholdControl
            key={controlVersion}
            points={data.curve.thresholds}
            scoreRange={data.score_range}
            value={current}
            defaultThreshold={data.default_threshold}
            isDefault={isDefault}
            onChange={(next) => setThreshold(next === data.default_threshold ? null : next)}
            scoreKind={data.score_kind}
          />
          <p className="threshold-summary" aria-live="polite">
            {updating && 'Updating the preview… '}
            {summarySentence({
              threshold: at.threshold,
              defaultThreshold: data.default_threshold,
              at: at.metrics,
              atDefault: data.at_default,
              frauds,
              scoreKind: data.score_kind,
            })}
          </p>
          <p className="muted text-sm">
            Based on {formatNumber(data.validation_rows)} validation payments, {formatNumber(frauds)} of them known frauds.
            {frauds < 100 && ' With a small sample, even one more case can shift the percentages.'}
          </p>
          <ReviewCapacity data={data} current={current} requested={showCapacity}
            onPreview={cutoff => {
              setThreshold(cutoff === data.default_threshold ? null : cutoff)
              setControlVersion(version => version + 1)
            }} />
        </div>
      </Panel>

      {!isDefault && chosen.error && <ErrorState error={chosen.error} onRetry={chosen.reload} title="The numbers for this threshold could not be loaded" />}
      <ComparisonCards
        threshold={at.threshold}
        defaultThreshold={data.default_threshold}
        at={at.metrics}
        atDefault={data.at_default}
        updating={updating}
        scoreKind={data.score_kind}
      />

      <div className="threshold-workbench__charts-action">
        <Button aria-expanded={showCharts} aria-controls="threshold-charts" onClick={() => setShowCharts(!showCharts)}>
          {showCharts ? 'Hide validation charts' : 'Show validation charts'}
        </Button>
      </div>
      <div id="threshold-charts" hidden={!showCharts}>
        {showCharts && (
          <div className="layout-2 threshold-charts">
            <RatesPanel curve={data.curve} threshold={current} defaultThreshold={data.default_threshold} at={marker} atDefault={data.at_default} scoreKind={data.score_kind} />
            <AlertsPanel curve={data.curve} threshold={current} defaultThreshold={data.default_threshold} at={marker} atDefault={data.at_default} scoreKind={data.score_kind} />
            <SplitPanel histogram={data.histogram} threshold={current} defaultThreshold={data.default_threshold} scoreKind={data.score_kind} />
            <PrCurvePanel curve={data.curve} at={marker} atDefault={data.at_default} scoreKind={data.score_kind} />
          </div>
        )}
      </div>
    </div>
  )
}
