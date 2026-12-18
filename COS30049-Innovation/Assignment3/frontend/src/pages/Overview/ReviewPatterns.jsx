import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { getReviewPatterns } from '../../api/analytics.js'
import { useAsync } from '../../hooks/useAsync.js'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import { REVIEW_STATUS_LABELS } from '../../lib/describe.js'
import { paramsFromFilters } from '../Queue/queueQuery.js'

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const levels = ['low', 'medium', 'high']
const hours = Array.from({ length: 24 }, (_, i) => i)

export default function ReviewPatterns({ dataset, source, from, to, revision }) {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const c = useChartColors()
  const scope = { dataset: dataset.key, source, from, to }
  const request = useAsync(({ signal }) => getReviewPatterns(scope, { signal }), [scope, revision], { enabled: open })
  const items = request.data?.flows || []
  const slots = request.data?.cells || []
  const counts = new Map(slots.map(cell => [cell.slot, cell.count]))
  const statuses = Object.keys(REVIEW_STATUS_LABELS)
  const riskTotals = levels.map(r => items.filter(i => i.risk_level === r).reduce((n, i) => n + i.count, 0))
  const queue = slot => '/queue?' + paramsFromFilters({ ...scope, flagged: 'true', utc_slot: String(slot) }, dataset.key)
  return <Panel title="Review patterns" subtitle={dataset.name}>
    <details onToggle={e => setOpen(e.currentTarget.open)}><summary>Explore outcomes and flagged check times</summary>
      {open && request.loading && <Skeleton height="15rem" />}
      {open && request.error && <ErrorState error={request.error} onRetry={request.reload} />}
      {open && request.data && <div className="stack">
        <h3>Where reviews stand</h3>
        <PlotlyChart height={355} isEmpty={!items.length} ariaLabel="Flow from this dataset through risk band to current analyst decision, measured in payments."
          fileName={dataset.key + '-review-flow'} layout={{ margin: { l: 5, r: 5 }, font: { size: 12 } }}
          data={[{ type: 'sankey', node: { label: [dataset.name, ...levels, ...Object.values(REVIEW_STATUS_LABELS)],
            pad: 14, thickness: 14, color: [c.series[0], ...levels.map(r => c.risk[r]), ...statuses.map(() => c.series[3])] },
            link: { source: [0, 0, 0, ...items.map(i => 1 + levels.indexOf(i.risk_level))],
              target: [1, 2, 3, ...items.map(i => 4 + statuses.indexOf(i.status))], value: [...riskTotals, ...items.map(i => i.count)],
              color: c.grid } }]} />
        <details><summary>Read outcome counts</summary><ul>{items.map(i => <li key={i.risk_level + i.status}>{i.risk_level} · {REVIEW_STATUS_LABELS[i.status]} · {i.count}</li>)}</ul></details>
        <h3>When checks raised flags</h3>
        <PlotlyChart height={295} fileName={dataset.key + '-flag-hours'} ariaLabel="Flag counts by UTC weekday and check hour. Choose a cell or a time link below to open matching results."
          layout={{ xaxis: { title: { text: 'Hour of check (UTC)' }, dtick: 3 }, yaxis: { autorange: 'reversed' } }}
          data={[{ type: 'heatmap', x: hours, y: DAYS, z: DAYS.map((_, i) => hours.map(h => counts.get(i * 24 + h) || 0)),
            colorscale: [[0,c.panel],[1,c.series[0]]], zmin: 0, zmax: Math.max(1,...counts.values()),
            showscale: false, hovertemplate: '%{y} %{x}:00 UTC · %{z} flagged<extra></extra>' }]}
          onPointClick={p => navigate(queue(DAYS.indexOf(p.y) * 24 + Number(p.x)))} />
        <details><summary>Open flagged hours in the queue</summary>{slots.some(s => s.count) ? <ul>{slots.filter(s => s.count).map(s =>
          <li key={s.slot}><Link to={queue(s.slot)}>{DAYS[Math.floor(s.slot / 24)]} {s.slot % 24}:00 UTC · {s.count} flagged</Link></li>)}</ul> : <p>No flags in this view.</p>}</details>
      </div>}
    </details>
  </Panel>
}
