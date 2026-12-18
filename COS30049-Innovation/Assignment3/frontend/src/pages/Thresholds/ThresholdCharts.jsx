/**
 * ThresholdCharts.jsx - the four charts of the Threshold explorer, all drawn from the
 * validation curve the server sends once per model:
 *
 *   RatesPanel     precision and recall against threshold
 *   AlertsPanel    number of alerts against threshold
 *   SplitPanel     score histogram split into fraud and legitimate (log counts)
 *   PrCurvePanel   precision against recall (the precision-recall curve)
 *
 * Two thresholds are always marked: the one the analyst has chosen (solid) and the model's
 * own (dashed). They are drawn as extra chart lines with legend names, so they can be
 * told apart by line style and name as well as by colour.
 *
 * Every `data` and `layout` object is memoised: Plotly redraws whenever a new object is
 * passed, and a slider drag would otherwise redraw all four charts on every render.
 */
import { useMemo, useState } from 'react'
import Checkbox from '../../components/Checkbox.jsx'
import Panel from '../../components/Panel.jsx'
import Histogram from '../../components/charts/Histogram.jsx'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { formatScore } from '../../lib/format.js'

/** Dash style of the two marked thresholds. */
const CHOSEN_DASH = 'solid'
const DEFAULT_DASH = 'dash'

/**
 * The first line of a hover label on a threshold axis: a percentage for a probability score.
 * @param {string} [kind] - the model's score_kind
 * @returns {string} a Plotly hover template fragment
 */
function thresholdHover(kind) {
  return kind === 'probability' ? 'Threshold %{x:.2%}' : 'Threshold %{x:.4g}'
}

/**
 * A vertical line as a chart trace (so it gets a legend entry and a hover label).
 * @param {number} x - threshold value
 * @param {number} y0 - bottom of the line
 * @param {number} y1 - top of the line
 * @param {string} name - legend name
 * @param {string} color
 * @param {string} dash
 * @param {string} [kind] - the model's score_kind, for the hover text
 * @returns {object} Plotly trace
 */
function verticalTrace(x, y0, y1, name, color, dash, kind) {
  return {
    type: 'scatter',
    mode: 'lines',
    name,
    x: [x, x],
    y: [y0, y1],
    line: { color, width: 2, dash },
    hovertemplate: `${name}: ${formatScore(x, kind)}<extra></extra>`,
  }
}

/**
 * A single point marker at a threshold.
 * @param {number} x
 * @param {number} y
 * @param {string} name - legend name
 * @param {string} color
 * @param {'diamond'|'circle-open'} symbol
 * @param {string} hover - hover text
 * @returns {object} Plotly trace
 */
function pointTrace(x, y, name, color, symbol, hover) {
  return {
    type: 'scatter',
    mode: 'markers',
    name,
    x: [x],
    y: [y],
    marker: { color, symbol, size: 11, line: { color, width: 2 } },
    hovertemplate: `${hover}<extra></extra>`,
    showlegend: false,
  }
}

/**
 * Plain line trace for a curve.
 * @param {string} name
 * @param {number[]} x
 * @param {number[]} y
 * @param {string} color
 * @param {string} hover - hover template for the y value
 * @returns {object} Plotly trace
 */
function curveTrace(name, x, y, color, hover) {
  return { type: 'scatter', mode: 'lines', name, x, y, line: { color, width: 2 }, hovertemplate: hover }
}

/**
 * Precision and recall against threshold.
 * @param {object} props
 * @param {{thresholds: number[], precision: number[], recall: number[]}} props.curve
 * @param {number} props.threshold - chosen threshold
 * @param {number} props.defaultThreshold
 * @param {{threshold: number, metrics: object}|null} props.at - numbers at the chosen threshold
 * @param {object} props.atDefault - metrics at the model's threshold
 * @returns {JSX.Element}
 */
export function RatesPanel({ curve, threshold, defaultThreshold, at, atDefault, scoreKind }) {
  const colors = useChartColors()
  const data = useMemo(() => {
    const traces = [
      curveTrace('Precision', curve.thresholds, curve.precision, colors.series[0], thresholdHover(scoreKind) + '<br>Precision: %{y:.1%}<extra></extra>'),
      curveTrace('Recall', curve.thresholds, curve.recall, colors.series[2], thresholdHover(scoreKind) + '<br>Recall: %{y:.1%}<extra></extra>'),
      verticalTrace(threshold, 0, 1, 'Chosen threshold', colors.ink, CHOSEN_DASH, scoreKind),
      verticalTrace(defaultThreshold, 0, 1, 'Recommended cutoff', colors.series[3], DEFAULT_DASH, scoreKind),
    ]
    if (at) {
      traces.push(pointTrace(at.threshold, at.metrics.precision, 'Precision at chosen', colors.series[0], 'diamond', `Chosen: precision ${(at.metrics.precision * 100).toFixed(1)}%`))
      traces.push(pointTrace(at.threshold, at.metrics.recall, 'Recall at chosen', colors.series[2], 'diamond', `Chosen: recall ${(at.metrics.recall * 100).toFixed(1)}%`))
    }
    traces.push(pointTrace(defaultThreshold, atDefault.precision, 'Precision at recommendation', colors.series[0], 'circle-open', `Recommended: precision ${(atDefault.precision * 100).toFixed(1)}%`))
    traces.push(pointTrace(defaultThreshold, atDefault.recall, 'Recall at recommendation', colors.series[2], 'circle-open', `Recommended: recall ${(atDefault.recall * 100).toFixed(1)}%`))
    return traces
  }, [colors, curve, threshold, defaultThreshold, at, atDefault, scoreKind])
  const layout = useMemo(
    () => ({
      xaxis: { title: { text: 'Alert threshold (score)', standoff: 10 }, tickformat: scoreKind === 'probability' ? '.0%' : undefined },
      yaxis: { title: { text: 'Share of alerts / of frauds (%)', standoff: 10 }, range: [0, 1.05], tickformat: '.0%' },
      showlegend: true,
    }),
    [scoreKind],
  )
  return (
    <Panel title="Precision and recall against threshold" subtitle="Raising the threshold usually lifts precision and lowers recall. Diamonds mark your threshold, open circles the recommended cutoff.">
      <PlotlyChart
        data={data}
        layout={layout}
        height={340}
        ariaLabel="Line chart of precision and recall against the alert threshold on validation data, with the preview and recommended cutoffs marked."
        fileName="fraudlens-precision-recall-threshold"
      />
    </Panel>
  )
}

/**
 * Number of alerts against threshold.
 * @param {object} props
 * @param {{thresholds: number[], alerts: number[]}} props.curve
 * @param {number} props.threshold
 * @param {number} props.defaultThreshold
 * @param {{threshold: number, metrics: object}|null} props.at - numbers at the chosen threshold
 * @param {object} props.atDefault
 * @returns {JSX.Element}
 */
export function AlertsPanel({ curve, threshold, defaultThreshold, at, atDefault, scoreKind }) {
  // Alerts fall from thousands to a handful over a short threshold range, so a log scale
  // (the default) keeps the interesting end readable. A log axis cannot show 0, so the
  // vertical marker lines start at 1 alert.
  const [logY, setLogY] = useState(true)
  const top = useMemo(() => Math.max(1, ...curve.alerts), [curve])
  const bottom = logY ? 1 : 0
  const colors = useChartColors()
  const data = useMemo(() => {
    const traces = [
      curveTrace('Alerts', curve.thresholds, curve.alerts, colors.series[1], thresholdHover(scoreKind) + '<br>Alerts: %{y:,}<extra></extra>'),
      verticalTrace(threshold, bottom, top, 'Chosen threshold', colors.ink, CHOSEN_DASH, scoreKind),
      verticalTrace(defaultThreshold, bottom, top, 'Recommended cutoff', colors.series[3], DEFAULT_DASH, scoreKind),
    ]
    if (at && at.metrics.alerts > 0) {
      traces.push(pointTrace(at.threshold, at.metrics.alerts, 'Alerts at chosen', colors.ink, 'diamond', `Chosen: ${at.metrics.alerts.toLocaleString('en-AU')} alerts`))
    }
    if (atDefault.alerts > 0) {
      traces.push(pointTrace(defaultThreshold, atDefault.alerts, 'Alerts at recommendation', colors.series[3], 'circle-open', `Recommended: ${atDefault.alerts.toLocaleString('en-AU')} alerts`))
    }
    return traces
  }, [colors, curve, threshold, defaultThreshold, at, atDefault, top, bottom, scoreKind])
  const layout = useMemo(
    () => ({
      xaxis: { title: { text: 'Alert threshold (score)', standoff: 10 }, tickformat: scoreKind === 'probability' ? '.0%' : undefined },
      yaxis: { title: { text: logY ? 'Alerts (count, log scale)' : 'Alerts (count)', standoff: 10 }, type: logY ? 'log' : 'linear', rangemode: 'tozero' },
      showlegend: true,
    }),
    [logY, scoreKind],
  )
  return (
    <Panel
      title="Alerts against threshold"
      subtitle="How much review work each threshold would create on the validation payments."
      actions={<Checkbox label="Log scale" checked={logY} onChange={setLogY} />}
    >
      <PlotlyChart
        data={data}
        layout={layout}
        height={340}
        ariaLabel="Line chart of the number of alerts against the alert threshold on validation data, with the preview and recommended cutoffs marked."
        fileName="fraudlens-alerts-threshold"
      />
    </Panel>
  )
}

/**
 * Histogram of validation scores, split by known outcome, with log counts.
 * @param {object} props
 * @param {{bin_edges: number[], legit: number[], fraud: number[]}} props.histogram
 * @param {number} props.threshold
 * @param {number} props.defaultThreshold
 * @returns {JSX.Element}
 */
export function SplitPanel({ histogram, threshold, defaultThreshold, scoreKind }) {
  const colors = useChartColors()
  const series = useMemo(
    () => [
      { name: 'Legitimate payments', counts: histogram.legit, color: colors.series[1] },
      { name: 'Known frauds', counts: histogram.fraud, color: colors.series[0] },
    ],
    [histogram, colors],
  )
  const lines = useMemo(
    () => [
      { value: threshold, label: 'Chosen', color: colors.ink, dash: CHOSEN_DASH },
      { value: defaultThreshold, label: 'Recommended', color: colors.series[3], dash: DEFAULT_DASH },
    ],
    [threshold, defaultThreshold, colors],
  )
  return (
    <Panel title="Scores of fraud and legitimate payments" subtitle="Validation payments by model score. The count axis is logarithmic because legitimate payments far outnumber fraud. The last bar includes every higher score.">
      <Histogram
        binEdges={histogram.bin_edges}
        series={series}
        xTitle="Model score"
        xTickFormat={scoreKind === 'probability' ? '.0%' : undefined}
        yTitle="Payments (log scale)"
        yLog
        height={340}
        verticalLines={lines}
        ariaLabel="Histogram of validation scores for legitimate payments and known frauds, with the preview and recommended cutoffs marked."
        fileName="fraudlens-score-split"
      />
    </Panel>
  )
}

/**
 * Precision against recall.
 * @param {object} props
 * @param {{precision: number[], recall: number[], thresholds: number[]}} props.curve
 * @param {{threshold: number, metrics: object}|null} props.at - numbers at the chosen threshold
 * @param {object} props.atDefault
 * @returns {JSX.Element}
 */
export function PrCurvePanel({ curve, at, atDefault, scoreKind }) {
  const colors = useChartColors()
  const data = useMemo(() => {
    const line = {
      type: 'scatter',
      mode: 'lines',
      name: 'Precision-recall curve',
      x: curve.recall,
      y: curve.precision,
      line: { color: colors.series[4], width: 2 },
      text: curve.thresholds.map((t) => `Threshold ${formatScore(t, scoreKind)}`),
      hovertemplate: 'Recall %{x:.1%}<br>Precision %{y:.1%}<br>%{text}<extra></extra>',
    }
    const traces = [line]
    if (at) traces.push({ ...pointTrace(at.metrics.recall, at.metrics.precision, 'Chosen threshold', colors.ink, 'diamond', 'Chosen threshold'), showlegend: true })
    traces.push({ ...pointTrace(atDefault.recall, atDefault.precision, 'Recommended cutoff', colors.series[3], 'circle-open', 'Recommended cutoff'), showlegend: true })
    return traces
  }, [colors, curve, at, atDefault, scoreKind])
  const layout = useMemo(
    () => ({
      xaxis: { title: { text: 'Recall: share of frauds caught (%)', standoff: 10 }, range: [0, 1.02], tickformat: '.0%' },
      yaxis: { title: { text: 'Precision: share of alerts that were fraud (%)', standoff: 10 }, range: [0, 1.05], tickformat: '.0%' },
      showlegend: true,
    }),
    [],
  )
  return (
    <Panel title="Precision against recall" subtitle="Each point on the line is one threshold. Further up and to the right is better.">
      <PlotlyChart
        data={data}
        layout={layout}
        height={340}
        ariaLabel="Precision-recall curve on validation data with the preview and recommended cutoffs marked."
        fileName="fraudlens-precision-recall-curve"
      />
    </Panel>
  )
}
