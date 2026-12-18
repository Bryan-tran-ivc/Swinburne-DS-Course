/**
 * ScatterPanel.jsx - payment amount against score ratio, one dot per saved result.
 *
 * Reading it: a dot above the dashed line at 1.0 scored at or above its model's alert
 * threshold. Risk level is shown by colour AND marker shape (circle, diamond, triangle).
 * Clicking a dot opens that result.
 *
 * Details that need a reason:
 *  - The amount axis is logarithmic because payments range over several orders of
 *    magnitude. A log axis cannot show zero or negative values, so the absolute amount is
 *    drawn (Xente amounts are negative for money paid in) and the hover text keeps the sign.
 *  - Score ratios below 0.000001 are drawn at that level, because a log axis cannot show 0.
 *  - The Bank Account Fraud dataset has applications, not payments, so it has no amount.
 */
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Checkbox from '../../components/Checkbox.jsx'
import Chip from '../../components/Chip.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Panel from '../../components/Panel.jsx'
import ScatterChart from '../../components/charts/ScatterChart.jsx'
import { formatMoney, formatRatio, ugxToUsd } from '../../lib/format.js'
import { RISK_LEVELS, RISK_META } from '../../lib/risk.js'

/** Lowest ratio drawn on the logarithmic ratio axis. */
const RATIO_FLOOR = 1e-6
/** The alert threshold in score-ratio units. Constant, so Plotly does not redraw for it. */
const THRESHOLD_LINE = [{ value: 1, label: 'Alert threshold (1.0)' }]

/**
 * @param {object} props
 * @param {object} props.dataset - catalog entry (name, key, currency)
 * @param {Array<{id: number, amount: number|null, score_ratio: number, risk_level: string, category: string|null}>} props.points
 *        - `category` is the value of the category field the overview was asked to group by
 * @param {{field: string, value: string}|null} props.category - the selected category; the points are filtered to it here
 * @param {() => void} props.onClearCategory
 * @returns {JSX.Element}
 */
export default function ScatterPanel({ dataset, points, category, onClearCategory }) {
  const navigate = useNavigate()
  const [logRatio, setLogRatio] = useState(true)

  const series = useMemo(() => {
    // Each point already knows its category, so choosing a bar needs no further request.
    const kept = category ? points.filter((p) => p.category === category.value) : points
    return RISK_LEVELS.map((level) => {
      const group = kept.filter((p) => p.risk_level === level && p.amount !== null && p.amount !== 0)
      return {
        name: RISK_META[level].label,
        riskLevel: level,
        x: group.map((p) => Math.abs(dataset.currency === 'UGX' ? ugxToUsd(p.amount) : p.amount)),
        y: group.map((p) => Math.max(p.score_ratio, RATIO_FLOOR)),
        customdata: group.map((p) => p.id),
        text: group.map((p) => `Result ${p.id}: amount ${formatMoney(p.amount, dataset.currency)}, ${formatRatio(p.score_ratio)} the threshold`),
      }
    })
  }, [points, category, dataset.currency])

  const shown = series.reduce((sum, s) => sum + s.x.length, 0)
  const actions = <Checkbox label="Log scale for score ratio" checked={logRatio} onChange={setLogRatio} />

  let body
  if (dataset.key === 'baf') {
    body = (
      <EmptyState
        icon="models"
        title="This portfolio has no payment amount"
        message="Bank Account Fraud records are account applications, not payments, so there is no amount to draw. The score charts above still describe them."
      />
    )
  } else if (shown === 0) {
    body = (
      <EmptyState
        icon="search"
        title={category ? 'No results with an amount in this category' : 'No results with an amount yet'}
        message={category ? 'Try another bar, or remove the category filter.' : 'Score a payment with an amount and it appears here.'}
        action={category && <Chip onRemove={onClearCategory} removeLabel="Remove category filter">{category.value}</Chip>}
      />
    )
  } else {
    body = (
      <ScatterChart
        series={series}
        xTitle="Amount (log scale)"
        xUnit={dataset.currency === 'UGX' ? 'estimated USD' : dataset.currency || undefined}
        yTitle="Score ratio (score ÷ threshold)"
        xLog
        yLog={logRatio}
        height={380}
        ariaLabel={`Scatter chart of ${shown} saved results: amount against score ratio. Points above 1.0 were flagged. Click a point to open the result.`}
        fileName="fraudlens-overview-scatter"
        horizontalLines={THRESHOLD_LINE}
        onPointClick={(point) => {
          if (point.customdata != null) navigate(`/predictions/${point.customdata}`)
        }}
      />
    )
  }

  return (
    <Panel
      title="Are the big payments the risky ones?"
      subtitle="Each mark is one payment: its amount against how far its score sits from the threshold. Marks above the dashed line were flagged. Click one to open it."
      actions={dataset.key === 'baf' ? undefined : actions}
    >
      <div className="stack">
        {category && (
          <div className="row">
            <Chip onRemove={onClearCategory} removeLabel={`Remove category filter: ${category.value}`}>
              Category: {category.value}
            </Chip>
            <span className="muted text-sm">Showing this category among the latest 2,000 saved results.</span>
          </div>
        )}
        {body}
        {dataset.key !== 'baf' && (
          <p className="muted text-sm">
            Amounts are drawn as absolute values on a log scale (a payment into an account has a negative amount; hover text keeps
            the sign). Ratios below 0.000001 are drawn at that level.
          </p>
        )}
      </div>
    </Panel>
  )
}
