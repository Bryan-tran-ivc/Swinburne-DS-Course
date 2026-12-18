import { useMemo } from 'react'
import Button from '../../components/Button.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Panel from '../../components/Panel.jsx'
import Select from '../../components/Select.jsx'
import PlotlyChart from '../../components/charts/PlotlyChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { formatNumber, formatPercent } from '../../lib/format.js'
import { EMPTY_FILTERS, paramsFromFilters } from '../Queue/queueQuery.js'
import './category-analysis.css'

const MINIMUMS = [
  { value: '1', label: 'Any volume' },
  ...[10, 50, 100].map(n => ({ value: String(n), label: `${n} or more` })),
]

function CategoryMap({ items, fieldLabel, field, baseline, selected, onSelect, revision }) {
  const colors = useChartColors()
  const trace = useMemo(() => {
    const rates = items.map(row => row.flagged / row.scored)
    return [{
      type: 'scatter', mode: 'markers', cliponaxis: false,
      x: items.map(row => row.scored), y: rates,
      customdata: items.map(row => [row.value, row.flagged]),
      marker: {
        size: items.map(row => row.value === selected ? 18 : 12),
        color: rates.map(rate => rate > baseline ? colors.series[3] : colors.series[1]),
        symbol: rates.map(rate => rate > baseline ? 'triangle-up' : 'circle'),
        line: { color: colors.ink, width: items.map(row => row.value === selected ? 3 : 0) },
      },
      hovertemplate: '<b>%{customdata[0]}</b><br>%{customdata[1]:,d} flags / %{x:,d} payments<br>Flag rate %{y:.2%}<extra></extra>',
    }]
  }, [items, baseline, selected, colors])

  const layout = useMemo(() => ({
    xaxis: { title: { text: 'Payments scored' }, rangemode: 'tozero', tickformat: ',~g', nticks: 6 },
    yaxis: { title: { text: 'Flag rate' }, rangemode: 'tozero', tickformat: '.1~%' },
    margin: { l: 52, r: 18, b: 47, t: 24 }, showlegend: false,
    uirevision: revision,
  }), [revision])
  const reference = useMemo(() => [{ value: baseline, color: colors.ink, dash: 'dot' }], [baseline, colors.ink])
  return (
    <div className="category-map">
      <p className="category-map__legend"><span aria-hidden="true">▲</span> Above portfolio flag rate
        <span className="category-map__reference" aria-hidden="true" /> Portfolio {formatPercent(baseline, 2)}</p>
      <PlotlyChart data={trace} layout={layout} height={340} horizontalLines={reference}
        ariaLabel={`Payment volume and flag rate by ${fieldLabel}. Select a point or use Inspect category for its counts.`}
        fileName={`fraudlens-${field}-flag-rates`} onPointClick={point => onSelect(point.customdata[0])} />
    </div>
  )
}

function CategoryDetail({ selected, items, onSelect, data }) {
  const { kpis, by_category: group, scope } = data
  const { value, scored, flagged } = selected
  const rate = flagged / scored
  const diff = (rate - kpis.flag_rate) * 100
  const filters = { ...EMPTY_FILTERS, ...scope, category_field: group.field, category_value: value, flagged: 'true' }
  const queue = paramsFromFilters(filters, data.dataset)
  return (
    <section className="category-inspector" aria-label="Category details">
      <Select label="Inspect category" value={value} onChange={onSelect}
        options={items.map(row => ({ value: row.value, label: row.value || '(blank)' }))} />
      <div className="category-inspector__readout" key={value} aria-live="polite">
        <h3>{formatPercent(rate, 2)} <span>flag rate</span></h3>
        <p>{formatNumber(flagged)} flagged out of {formatNumber(scored)} scored.</p>
        <p>{diff === 0 ? 'Matches the portfolio rate.' : `${formatNumber(Math.abs(diff), 2)} percentage points ${diff > 0 ? 'above' : 'below'} the portfolio rate.`}</p>
        <dl>
          <div><dt>Share of portfolio payments</dt><dd>{formatPercent(scored / kpis.scored, 2)}</dd></div>
          <div><dt>Share of portfolio flags</dt><dd>{kpis.flagged ? formatPercent(flagged / kpis.flagged, 2) : 'No flags'}</dd></div>
        </dl>
      </div>
      {flagged > 0 && value.length > 0 && value.length <= 200 && (
        <Button icon="queue" to={`/queue?${queue}`}>Review flagged payments</Button>
      )}
    </section>
  )
}

export default function CategoryAnalysis({ data, chosenField, onFieldChange, investigation, updateInvestigation }) {
  const { minimum = '1', selection = null } = investigation
  const group = data.by_category
  const items = useMemo(() => (group?.items || []).filter(row => row.scored >= Number(minimum)), [group, minimum])
  const selected = items.find(row => group.field === selection?.field && row.value === selection.value)
    || items.reduce((mostFlags, row) => !mostFlags || row.flagged > mostFlags.flagged ? row : mostFlags, null)

  function select(value) {
    updateInvestigation({ selection: { field: group.field, value } })
  }
  return (
    <Panel title="Category analysis" subtitle="Compare how often a category raises flags with how many payments it contributes.">
      {data.category_fields.length === 0 ? (
        <EmptyState title="This portfolio has no category fields" message="Open Payment charts to explore activity over time and the distribution of risk scores." />
      ) : (
        <div className="stack">
          <div className="category-analysis__controls">
            <Select label="Compare categories by" value={chosenField || group?.field || ''} onChange={onFieldChange}
              options={data.category_fields.map(f => ({ value: f.name, label: f.label }))} />
            <Select label="Minimum payments per category" value={minimum} options={MINIMUMS}
              onChange={value => updateInvestigation({ minimum: value })} />
          </div>
          {selected ? (
            <div className="category-analysis__workspace">
              <CategoryMap items={items} fieldLabel={group.label} field={group.field} baseline={data.kpis.flag_rate}
                selected={selected.value} onSelect={select} revision={JSON.stringify([group.field, minimum, data.scope])} />
              <CategoryDetail selected={selected} items={items} onSelect={select} data={data} />
            </div>
          ) : (
            <EmptyState title="No matching categories" message="Try a different group, a lower minimum or a broader payment filter." />
          )}
          <p className="muted text-sm">Groups include up to the 25 most frequent recorded values. The portfolio rate uses all payments in the selected source and time range.</p>
        </div>
      )}
    </Panel>
  )
}
