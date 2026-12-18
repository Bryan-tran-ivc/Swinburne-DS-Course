/**
 * CategoryPanel.jsx - bar chart of payments scored and flagged for each value of one
 * category input (for example product category), with a picker for which input to use.
 *
 * Clicking a bar selects that category; the page then filters the scatter and the
 * high-risk table to it, and a chip here removes the filter. When the dataset has no
 * category input (`by_category` is null: ULB and IEEE-CIS) the chart is replaced by an
 * explanation instead of an empty box.
 *
 * On a phone the bars lie down (categories on the vertical axis) because up to 25 category names do not fit
 * under vertical bars at 390 px.
 */
import { useMemo } from 'react'
import EmptyState from '../../components/EmptyState.jsx'
import Panel from '../../components/Panel.jsx'
import Select from '../../components/Select.jsx'
import BarChart from '../../components/charts/BarChart.jsx'
import { useChartColors } from '../../components/charts/chartTheme.js'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'

/**
 * @param {object} props
 * @param {{field: string, label: string, items: Array<{value: string, scored: number, flagged: number}>}|null} props.byCategory
 * @param {Array<{name: string, label: string}>} props.categoryFields - inputs that can be grouped by
 * @param {string} props.chosenField - the picked input, '' for the server's default
 * @param {(name: string) => void} props.onFieldChange
 * @param {{field: string, value: string}|null} props.category - the selected category
 * @param {(category: {field: string, value: string}|null) => void} props.onCategoryChange
 * @param {string} props.datasetName - for the explanation
 * @returns {JSX.Element}
 */
export default function CategoryPanel({ byCategory, categoryFields, chosenField, onFieldChange, category, onCategoryChange, datasetName }) {
  const narrow = useNarrowScreen()
  const colors = useChartColors()
  const series = useMemo(() => {
    const items = byCategory ? byCategory.items : []
    const names = items.map((i) => i.value)
    const scored = items.map((i) => i.scored)
    const flagged = items.map((i) => i.flagged)
    // Flagged is the dark colour and scored the quiet one, the same as in the histogram beside this chart.
    const scoredColor = colors.series[1]
    const flaggedColor = colors.series[0]
    // Horizontal bars list the first category at the bottom, so reverse to keep the busiest category on top.
    if (narrow) {
      return [
        { name: 'Scored', x: [...scored].reverse(), y: [...names].reverse(), color: scoredColor },
        { name: 'Flagged', x: [...flagged].reverse(), y: [...names].reverse(), color: flaggedColor },
      ]
    }
    return [
      { name: 'Scored', x: names, y: scored, color: scoredColor },
      { name: 'Flagged', x: names, y: flagged, color: flaggedColor },
    ]
  }, [colors, byCategory, narrow])

  if (!byCategory) {
    return (
      <Panel title="Activity by category">
        <EmptyState
          icon="models"
          title="This portfolio has no category to group by"
          message={`${datasetName} has no category inputs (its inputs are numbers or stored samples), so there is nothing to split the results by. The other charts still work.`}
        />
      </Panel>
    )
  }

  const current = chosenField || byCategory.field
  const fieldOptions = categoryFields.map((f) => ({ value: f.name, label: f.label }))
  const categoryValues = byCategory.items.map((item) => item.value)
  if (category && !categoryValues.includes(category.value)) categoryValues.push(category.value)
  return (
    <Panel
      title="Activity by category"
      subtitle="Select a category to filter the payment amount chart."
    >
      <div className="stack">
        <div className="toolbar">
          <div className="toolbar__grow">
            <Select label="Group by" value={current} onChange={onFieldChange} options={fieldOptions} />
          </div>
          <div className="toolbar__grow">
            <Select
              label="Filter results"
              placeholder="All categories"
              value={category?.value ?? ''}
              options={categoryValues}
              onChange={(value) => onCategoryChange(value ? { field: byCategory.field, value } : null)}
            />
          </div>
        </div>
        <BarChart
          series={series}
          orientation={narrow ? 'h' : 'v'}
          xTitle={narrow ? 'Payments' : byCategory.label}
          yTitle={narrow ? byCategory.label : 'Payments'}
          height={narrow ? Math.min(900, 140 + byCategory.items.length * 34) : 320}
          ariaLabel={`Payments scored and flagged for each ${byCategory.label.toLowerCase()}. Select a bar or use the category filter to narrow the amount chart.`}
          fileName="fraudlens-overview-categories"
          onPointClick={(point) => onCategoryChange({ field: byCategory.field, value: String(narrow ? point.y : point.x) })}
        />
        <p className="muted text-sm">A flag asks an analyst to review the payment.</p>
      </div>
    </Panel>
  )
}
