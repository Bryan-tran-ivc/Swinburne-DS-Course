/**
 * RecentChecks.jsx - side panel on the Check page: the latest saved results of the
 * chosen dataset, as a small chart and a short list.
 *
 * The chart draws up to 20 recent results in the order they were checked, each at its
 * score ratio (score divided by the model's alert threshold), so results from different
 * models of the dataset sit on one scale and the dashed line at 1 is "flagged". A click
 * on a mark opens that result. The list under it names the newest five.
 *
 * It gives a first-time user somewhere to land after a check and lets a returning user
 * jump back to recent work. Loading, empty and error states are all handled.
 */
import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { listPredictions } from '../../api/predictions.js'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import Panel from '../../components/Panel.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import ScatterChart from '../../components/charts/ScatterChart.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { formatDateTime, formatRatio, formatScore } from '../../lib/format.js'
import { RISK_LEVELS, RISK_META } from '../../lib/risk.js'

/** How many recent results the chart draws, and how many the list names. */
const CHART_COUNT = 20
const LIST_COUNT = 5
/** A log axis cannot draw zero, so ratios below this are drawn at this level. */
const RATIO_FLOOR = 0.001
/** The line is named in the panel text; a label inside this small chart would sit on the legend. */
const LINE_AT_ONE = [{ value: 1 }]

/**
 * @param {object} props
 * @param {{key: string, name: string}} props.dataset - the chosen dataset; only its results are shown
 * @returns {JSX.Element}
 */
export default function RecentChecks({ dataset }) {
  const navigate = useNavigate()
  const [showChart, setShowChart] = useState(false)
  const { data, error, loading, reload } = useAsync(
    ({ signal }) => listPredictions({ dataset: dataset.key, page_size: CHART_COUNT, sort: 'created_at', order: 'desc' }, { signal }),
    [dataset.key],
  )
  const items = useMemo(() => (data ? data.items : []), [data])

  // Oldest on the left, newest on the right; one series per risk level so each gets its colour AND shape.
  const series = useMemo(() => {
    const ordered = [...items].reverse()
    return RISK_LEVELS.map((level) => {
      const group = ordered.map((item, index) => ({ item, position: index + 1 })).filter(({ item }) => item.risk_level === level)
      return {
        name: RISK_META[level].label,
        riskLevel: level,
        x: group.map(({ position }) => position),
        y: group.map(({ item }) => Math.max(item.score_ratio, RATIO_FLOOR)),
        customdata: group.map(({ item }) => item.id),
        text: group.map(
          ({ item }) =>
            `Result ${item.id}: score ${formatScore(item.score, item.score_kind)}, ${formatRatio(item.score_ratio)} the threshold (${item.model.name})`,
        ),
      }
    })
  }, [items])

  return (
    <Panel title="Recently checked" subtitle={dataset.name}>
      {loading && !data && (
        <div className="stack" aria-busy="true" aria-label="Loading recent checks">
          <Skeleton height="12rem" />
          <Skeleton height="3rem" />
        </div>
      )}
      {error && <ErrorState error={error} onRetry={reload} title="Recent checks could not be loaded" />}
      {data && items.length === 0 && (
        <EmptyState
          title="Your first check will appear here"
          message="Check a payment to save its score to this portfolio."
        />
      )}
      {data && items.length > 0 && (
        <>
          <ul className="recent-list">
            {items.slice(0, LIST_COUNT).map((item) => (
              <li key={item.id} className="recent-item">
                <div className="recent-item__top">
                  <Link to={`/predictions/${item.id}`} className="recent-item__link">
                    Result {item.id}
                  </Link>
                  <RiskBadge level={item.risk_level} />
                </div>
                <p className="recent-item__meta">
                  {item.model.name} · {formatScore(item.score, item.score_kind)} · {formatDateTime(item.created_at)}
                </p>
              </li>
            ))}
          </ul>
          <button type="button" className="check-insights__toggle recent-chart-toggle"
            aria-expanded={showChart} aria-controls="recent-check-chart" onClick={() => setShowChart(!showChart)}>
            Score history <Icon name="chevronDown" size={16} />
          </button>
          <div id="recent-check-chart" hidden={!showChart}>
            {showChart && <ScatterChart
              series={series}
              xTitle="Order checked (newest on the right)"
              yTitle="Score ÷ threshold (log scale)"
              yLog
              legendAbove
              height={280}
              horizontalLines={LINE_AT_ONE}
              ariaLabel={`Chart of the latest ${items.length} results for ${dataset.name}, in the order they were checked, by score ratio. Marks above 1 were flagged. Click a mark to open the result.`}
              fileName="fraudlens-recent-checks"
              onPointClick={(point) => {
                if (point.customdata != null) navigate(`/predictions/${point.customdata}`)
              }}
            />}
            <p className="text-sm muted recent-note">Marks on or above the dashed line were flagged. Click a mark to open it.</p>
          </div>
        </>
      )}
    </Panel>
  )
}
