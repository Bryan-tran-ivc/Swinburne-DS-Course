import { useState } from 'react'
import { http } from '../../api/client.js'
import { useAsync } from '../../hooks/useAsync.js'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import ErrorState from '../../components/ErrorState.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import Button from '../../components/Button.jsx'

function ProfilePlot({ data, caseId }) {
  const colors = useChartColors()
  const [ranges, setRanges] = useState({})
  const rows = [...data.peers.map(p => ({ label: 'Sample ' + p.sample_id, values: p.values })),
    { label: 'This case', values: data.case }]
  const axes = data.fields.map((field, index) => {
    const label = field.unit ? field.label + ' (' + field.unit + ')' : field.label
    const values = rows.map(row => row.values[index])
    return { label, values, range: [Math.min(...values), Math.max(...values)], constraintrange: ranges[label] }
  })
  function intervals(label) {
    const value = ranges[label]
    if (!value?.length) return []
    return Array.isArray(value[0]) ? value : [value]
  }
  const visible = rows.filter(row => axes.every((axis, i) => {
    const bands = intervals(axis.label)
    return !bands.length || bands.some(([low, high]) => low <= row.values[i] && row.values[i] <= high)
  }))
  function readBrush(update, graph) {
    if (!graph || !Object.keys(update?.[0] || {}).some(key => key.startsWith('dimensions'))) return
    const next = {}
    for (const dimension of graph.data[0].dimensions) {
      if (dimension.constraintrange?.length) next[dimension.label] = dimension.constraintrange
    }
    setRanges(previous => JSON.stringify(previous) === JSON.stringify(next) ? previous : next)
  }
  function change(label, interval) {
    setRanges(previous => ({ ...previous, [label]: interval }))
  }
  return <>
    <p>Drag along an axis to filter profiles. The accent line is this case. The grey lines are stored samples closest to typical training values on these inputs.</p>
    <PlotlyChart height={290} fileName={'case-' + caseId + '-profiles'}
      ariaLabel="Parallel coordinates of the case and up to six reference samples. Filter ranges and values are available below."
      layout={{ margin: { t: 52, b: 42, l: 44, r: 44 } }} onRestyle={readBrush}
      data={[{ type: 'parcoords', labelangle: -18, dimensions: axes,
        line: { color: rows.map((_, i) => Number(i === rows.length - 1)), colorscale: [[0,colors.soft],[1,colors.series[0]]], cmin: 0, cmax: 1 },
        labelfont: { color: colors.ink }, tickfont: { color: colors.soft } }]} />
    <details><summary>Filter axis ranges</summary>
      {axes.filter(axis => axis.range[0] < axis.range[1]).map(({ label, range }) => {
        const selected = intervals(label).flat()
        const low = selected.length ? Math.min(...selected) : range[0]
        const high = selected.length ? Math.max(...selected) : range[1]
        return <fieldset className="score-brush" key={label}><legend>{label}</legend>
          <label>Minimum · {low}<input aria-label={label + ' minimum'} type="range" min={range[0]} max={range[1]} step="any" value={low}
            onChange={e => change(label, [e.target.valueAsNumber, Math.max(high, e.target.valueAsNumber)])} /></label>
          <label>Maximum · {high}<input aria-label={label + ' maximum'} type="range" min={range[0]} max={range[1]} step="any" value={high}
            onChange={e => change(label, [Math.min(low, e.target.valueAsNumber), e.target.valueAsNumber])} /></label>
        </fieldset>
      })}
      <Button size="sm" disabled={!Object.keys(ranges).length} onClick={() => setRanges({})}>Clear profile filters</Button>
    </details>
    <details><summary>Read profiles with units</summary>
      <p role="status">{visible.length} of {rows.length} profiles in range</p>
      {visible.map(row => <p key={row.label}><strong>{row.label}</strong> · {axes.map((a,i) => a.label + ' ' + row.values[i]).join(' · ')}</p>)}
    </details>
  </>
}

export default function ProfileChart({ prediction }) {
  const [open, setOpen] = useState(false)
  const request = useAsync(async ({ signal }) => (await http.get(`/predictions/${prediction.id}/profiles`, { signal })).data,
    [prediction.id], { enabled: open })
  return <Panel title="Compare input profiles" subtitle={prediction.dataset_name}>
    <details onToggle={e => setOpen(e.currentTarget.open)}><summary>Compare with typical samples</summary>
      {open && request.loading && <Skeleton height="12rem" />}
      {open && request.error && <ErrorState error={request.error} onRetry={request.reload} />}
      {open && request.data && (request.data.peers.length
        ? <ProfilePlot data={request.data} caseId={prediction.id} />
        : <p>This case has too few comparable numeric inputs for a profile chart.</p>)}
    </details>
  </Panel>
}
