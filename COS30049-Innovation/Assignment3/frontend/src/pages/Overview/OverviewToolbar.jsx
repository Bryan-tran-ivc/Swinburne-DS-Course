/**
 * OverviewToolbar.jsx - the one row of controls under the Overview headline: which
 * dataset, which source, the zoomed time range (if any) and the refresh controls.
 *
 * It is a plain row, not a panel: these controls decide what the whole page shows, so
 * they sit with the headline instead of looking like one more box of content.
 */
import Button from '../../components/Button.jsx'
import Checkbox from '../../components/Checkbox.jsx'
import Chip from '../../components/Chip.jsx'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import Select from '../../components/Select.jsx'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'
import { SOURCE_LABELS } from '../../lib/describe.js'
import { formatClock } from '../../lib/time.js'

const SOURCE_OPTIONS = [
  { value: '', label: 'All sources' },
  ...Object.entries(SOURCE_LABELS).map(([value, label]) => ({ value, label })),
]

/**
 * A short local date and time for one end of the zoomed range.
 * @param {string} iso
 * @returns {string}
 */
function rangeText(iso) {
  return new Date(iso).toLocaleString('en-AU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

/**
 * @param {object} props
 * @param {Array<object>} props.datasets - every dataset of the catalog
 * @param {string} props.datasetKey - the chosen dataset
 * @param {(key: string) => void} props.onDatasetChange
 * @param {string} props.source - '' = every source
 * @param {(value: string) => void} props.onSourceChange
 * @param {{from: string, to: string}|null} props.range - the zoomed time range, or null for all time
 * @param {() => void} props.onResetZoom
 * @param {boolean} props.auto - automatic refresh on or off
 * @param {(value: boolean) => void} props.onAutoChange
 * @param {() => void} props.onRefresh
 * @param {boolean} props.refreshing
 * @param {Date|null} props.updatedAt - when Refresh last ran, or null
 * @param {number} props.refreshSeconds
 * @returns {JSX.Element}
 */
export default function OverviewToolbar({
  datasets,
  datasetKey,
  onDatasetChange,
  source,
  onSourceChange,
  range,
  onResetZoom,
  auto,
  onAutoChange,
  onRefresh,
  refreshing,
  updatedAt,
  refreshSeconds,
}) {
  const narrow = useNarrowScreen(640)
  const updatedNote = updatedAt && <p className="overview-bar__note">Last updated at {formatClock(updatedAt.toISOString())}</p>
  const secondaryControls = (
    <>
      <div className="overview-bar__select">
        <Select label="Payment source" value={source} onChange={onSourceChange} options={SOURCE_OPTIONS} />
      </div>
      <div className="toolbar__push overview-refresh">
        <Checkbox label={`Auto-refresh (${refreshSeconds}s)`} checked={auto} onChange={onAutoChange} />
        <Button icon="refresh" onClick={onRefresh} loading={refreshing}>
          Refresh
        </Button>
      </div>
    </>
  )

  return (
    <section className="overview-bar" aria-label="What this page shows">
      <div className="toolbar">
        <div className="overview-bar__select">
          <DatasetSelect datasets={datasets} value={datasetKey} onChange={onDatasetChange} showHelp={false} />
        </div>
        {narrow ? (
          <details className="overview-controls">
            <summary>{source ? `Source: ${SOURCE_LABELS[source]}` : 'Filters and refresh'}</summary>
            <div className="overview-controls__body">{secondaryControls}{updatedNote}</div>
          </details>
        ) : secondaryControls}
      </div>
      {range && (
        <div className="row overview-bar__range" role="group" aria-label="Time range">
          <span className="text-sm">Showing only</span>
          <Chip onRemove={onResetZoom} removeLabel="Show all time again">
            {rangeText(range.from)} to {rangeText(range.to)}
          </Chip>
        </div>
      )}
      {!narrow && updatedNote}
    </section>
  )
}
