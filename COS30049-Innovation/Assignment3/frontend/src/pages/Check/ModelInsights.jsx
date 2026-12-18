/**
 * ModelInsights.jsx - two small charts beside the form on the Check page that say what
 * to expect from the chosen model BEFORE a payment is scored:
 *
 *   1. how it did on test payments (precision, recall and F1 as bars), and
 *   2. the scores it gave to known frauds and to legitimate payments in validation,
 *      with its alert threshold marked.
 *
 * A score means little on its own. These charts give the analyst something to hold it
 * against: "this model is right about 6 alerts in 10" and "almost every legitimate
 * payment scores far to the left of the line". Both redraw when the dataset or the model
 * changes. The bars come from the catalog (no request); the histogram is one request to
 * GET /api/thresholds/{dataset}, the same data the Threshold explorer uses.
 */
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { getThresholds } from '../../api/thresholds.js'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import BarChart from '../../components/charts/BarChart.jsx'
import Histogram from '../../components/charts/Histogram.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { useAsync } from '../../hooks/useAsync.js'
import { formatNumber, formatScore } from '../../lib/format.js'

/** The three bars, top to bottom, with the plain-English meaning used in the hover text. */
const METRICS = [
  { key: 'precision', label: 'Precision', meaning: 'of its alerts were real fraud' },
  { key: 'recall', label: 'Recall', meaning: 'of the frauds were caught' },
  { key: 'f1', label: 'F1', meaning: 'balance of the two' },
]

/**
 * Bars of the chosen model's test results, with one sentence that reads them out.
 * @param {object} props
 * @param {object} props.model - catalog model entry (name, metrics.test)
 * @returns {JSX.Element}
 */
function TestResults({ model }) {
  const test = model.metrics ? model.metrics.test : null
  const colors = useChartColors()
  const series = useMemo(() => {
    if (!test) return []
    // Horizontal bars list the first category at the bottom, so the arrays are reversed to read top to bottom.
    const shown = METRICS.filter((m) => typeof test[m.key] === 'number').reverse()
    return [
      {
        name: 'Test result',
        x: shown.map((m) => Math.round(test[m.key] * 1000) / 10),
        y: shown.map((m) => m.label),
        colors: shown.map((m) => (m.key === 'f1' ? colors.series[0] : colors.series[1])),
        customdata: shown.map((m) => m.meaning),
      },
    ]
  }, [colors, test])

  return (
    <Panel title="How this model did in testing" subtitle={model.name}>
      {test ? (
        <>
          <BarChart
            series={series}
            orientation="h"
            xTitle="Test result"
            xUnit="%"
            yTitle=""
            showValues
            height={210}
            ariaLabel={`Bar chart of ${model.name} on test payments: precision ${formatScore(test.precision, 'probability')}, recall ${formatScore(test.recall, 'probability')}, F1 ${formatScore(test.f1, 'probability')}.`}
            fileName="fraudlens-model-test-results"
          />
          {typeof test.alerts === 'number' && typeof test.tp === 'number' && typeof test.fn === 'number' && (
            <p className="text-sm insight-note">
              On the test payments it raised {formatNumber(test.alerts)} alerts. {formatNumber(test.tp)} of them were real fraud, and
              it missed {formatNumber(test.fn)} of the {formatNumber(test.tp + test.fn)} frauds.
            </p>
          )}
        </>
      ) : (
        <p className="muted">No test results were recorded for this model.</p>
      )}
    </Panel>
  )
}

/**
 * Histogram of the model's validation scores for legitimate payments and known frauds.
 * @param {object} props
 * @param {string} props.datasetKey
 * @param {object} props.model - catalog model entry (key, name, threshold, score_kind)
 * @returns {JSX.Element}
 */
export function ScoreSpread({ datasetKey, model }) {
  const { data, error, loading, reload } = useAsync(
    ({ signal }) => getThresholds(datasetKey, { model: model.key }, { signal }),
    [datasetKey, model.key],
  )
  const colors = useChartColors()
  const series = useMemo(
    () =>
      data
        ? [
            { name: 'Legitimate payments', counts: data.histogram.legit, color: colors.series[1] },
            { name: 'Known frauds', counts: data.histogram.fraud, color: colors.series[0] },
          ]
        : [],
    [data, colors],
  )
  const lines = useMemo(() => (data ? [{ value: data.default_threshold, label: 'Alert threshold', color: colors.ink }] : []), [data, colors])

  return (
    <Panel
      title="Validation score distribution"
      subtitle={`${model.name} · Scores at or above the alert threshold are flagged.`}
    >
      {error && <ErrorState error={error} onRetry={reload} title="The score chart could not be loaded" />}
      {loading && !data && <Skeleton height="16rem" />}
      {data && (
        <>
          <Histogram
            binEdges={data.histogram.bin_edges}
            series={series}
            xTitle="Model score"
            xTickFormat={data.score_kind === 'probability' ? '.0%' : undefined}
            yTitle="Payments (log scale)"
            yLog
            height={300}
            verticalLines={lines}
            ariaLabel={`Histogram of ${model.name} validation scores for legitimate payments and known frauds. The alert threshold is ${formatScore(data.default_threshold, data.score_kind)}.`}
            fileName="fraudlens-model-score-spread"
          />
          <p className="text-sm insight-note">
            The alert threshold is {formatScore(data.default_threshold, data.score_kind)}. {formatNumber(data.at_default.fp)} of{' '}
            {formatNumber(data.validation_rows - data.validation_frauds)} legitimate payments scored above it, and{' '}
            {formatNumber(data.at_default.fn)} of {formatNumber(data.validation_frauds)} frauds scored below it.
          </p>
          <Link className="link-arrow text-sm" to={`/thresholds?dataset=${encodeURIComponent(datasetKey)}&model=${encodeURIComponent(model.key)}`}>
            Try other thresholds
            <Icon name="chevronRight" size={16} />
          </Link>
        </>
      )}
    </Panel>
  )
}

/**
 * @param {object} props
 * @param {object} props.dataset - catalog entry of the chosen dataset
 * @param {string} props.modelKey - key of the chosen model
 * @returns {JSX.Element|null}
 */
export default function ModelInsights({ dataset, modelKey }) {
  const model = dataset.models.find((m) => m.key === modelKey)
  if (!model) return null
  return (
    <>
      <TestResults model={model} />
      {/* key: a new model starts with a skeleton instead of showing the previous model's bars under a new title */}
      <ScoreSpread key={`${dataset.key}/${model.key}`} datasetKey={dataset.key} model={model} />
    </>
  )
}
