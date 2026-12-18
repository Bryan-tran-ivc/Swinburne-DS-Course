/**
 * QueueFilters.jsx - the filter bar of the review queue.
 *
 * Every control is controlled by the filters held in the URL (see queueQuery.js). The two
 * text boxes keep their own draft while typing and apply it after a short pause, so each
 * keystroke does not become a request or a history entry.
 *
 * Two filters have no control because they arrive in the link from the Overview: the time
 * range and the chosen category. Each is shown as a removable chip, so the analyst can see
 * why the table is shorter than expected and take the filter off.
 */
import { useEffect, useState } from 'react'
import Button from '../../components/Button.jsx'
import Checkbox from '../../components/Checkbox.jsx'
import Icon from '../../components/Icon.jsx'
import Chip from '../../components/Chip.jsx'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import Panel from '../../components/Panel.jsx'
import Select from '../../components/Select.jsx'
import TextField from '../../components/TextField.jsx'
import { useNarrowScreen } from '../../hooks/useNarrowScreen.js'
import { formatDateTime, formatScore } from '../../lib/format.js'
import { REVIEW_STATUS_LABELS, SOURCE_LABELS } from '../../lib/describe.js'
import { RISK_META, RISK_LEVELS } from '../../lib/risk.js'
import { activeFilterCount } from './queueQuery.js'

/** Wait this long after the last keystroke before searching. */
const SEARCH_DELAY_MS = 400

const RISK_OPTIONS = [{ value: '', label: 'Any risk level' }, ...RISK_LEVELS.map((level) => ({ value: level, label: RISK_META[level].label }))]
const STATUS_OPTIONS = [{ value: '', label: 'Any status' }, ...Object.entries(REVIEW_STATUS_LABELS).map(([value, label]) => ({ value, label }))]
const FLAG_OPTIONS = [
  { value: '', label: 'Flagged or not' },
  { value: 'true', label: 'Flagged only' },
  { value: 'false', label: 'Not flagged only' },
]
const SOURCE_OPTIONS = [{ value: '', label: 'Any source' }, ...Object.entries(SOURCE_LABELS).map(([value, label]) => ({ value, label }))]

/**
 * A text box that applies its value to the URL only after the user pauses typing.
 * @param {object} props
 * @param {string} props.value - the applied value (from the URL)
 * @param {(value: string) => void} props.onCommit - called with the typed text after the pause
 * @param {string} props.label
 * @param {string} [props.type]
 * @param {string} [props.placeholder]
 * @returns {JSX.Element}
 */
function PausedTextField({ value, onCommit, label, type, placeholder }) {
  const [draft, setDraft] = useState(value)
  const [seen, setSeen] = useState(value)
  // When the URL's value changes from outside (back button, "clear filters"), follow it.
  if (value !== seen) {
    setSeen(value)
    setDraft(value)
  }
  useEffect(() => {
    if (draft === value) return undefined
    const timer = window.setTimeout(() => onCommit(draft), SEARCH_DELAY_MS)
    return () => window.clearTimeout(timer)
  }, [draft, value, onCommit])
  return <TextField label={label} type={type} value={draft} onChange={setDraft} placeholder={placeholder} maxLength={100} />
}

/**
 * A draggable minimum score, starting at the final model's recommended cutoff. The bar works in multiples of
 * the cutoff (score ratio), so results from other models are cut at the same share of their own cutoff.
 * The bar is always shown so analysts can find it. Dragging it (or ticking the box) applies it; the queue follows
 * after a short pause, so dragging does not send a request per step.
 * @param {object} props
 * @param {{name: string, threshold: number, score_kind: string}} props.model - the dataset's final model
 * @param {string} props.value - the applied ratio ('' = off)
 * @param {(value: string) => void} props.onCommit
 * @returns {JSX.Element}
 */
function ScoreThreshold({ model, value, onCommit }) {
  const [draft, setDraft] = useState(value || '1')
  const [moved, setMoved] = useState(false)
  const [seen, setSeen] = useState(value)
  if (value !== seen) {
    setSeen(value)
    setMoved(false)
    if (value) setDraft(value)
  }
  const on = value !== ''
  useEffect(() => {
    if (!moved || draft === value) return undefined
    const timer = window.setTimeout(() => onCommit(draft), SEARCH_DELAY_MS)
    return () => window.clearTimeout(timer)
  }, [draft, value, moved, onCommit])
  const choose = (next) => {
    setDraft(next)
    setMoved(true)
  }
  const ratio = Number(draft)
  const recommended = Math.abs(ratio - 1) < 0.005
  // A probability cannot pass 100%, so the bar stops there; other score kinds go up to 3x the cutoff.
  const max = model.score_kind === 'probability' ? 1 / model.threshold : 3
  return (
    <div className={`queue-threshold${on ? '' : ' queue-threshold--off'}`}>
      <Checkbox label="Hide scores below the minimum score" checked={on || moved} onChange={(checked) => {
        setMoved(false) // unticking mid-drag must not re-apply the pending value
        onCommit(checked ? draft : '')
      }} />
      <label className="queue-threshold__bar">
        <span>Minimum score <strong>{formatScore(ratio * model.threshold, model.score_kind)}</strong>
          {recommended && ' (recommended)'}{!on && !moved && ' · drag or tick the box to apply'}</span>
        <input type="range" min="0" max={max} step="0.01" value={ratio} onChange={(event) => choose(event.target.value)} />
      </label>
      <p className="muted">
        Recommended cutoff for {model.name}: {formatScore(model.threshold, model.score_kind)}. Results from other
        models are cut at the same share of their own cutoff.
        {!recommended && <> <Button size="sm" variant="ghost" onClick={() => choose('1')}>Use recommended</Button></>}
      </p>
    </div>
  )
}

/**
 * @param {object} props
 * @param {object[]} props.datasets - catalog datasets
 * @param {string} props.datasetKey - the chosen dataset
 * @param {import('./queueQuery.js').QueueFilters} props.filters
 * @param {(key: string) => void} props.onDatasetChange
 * @param {(patch: object, options?: {replace?: boolean}) => void} props.onChange - apply a change to the filters
 * @param {() => void} props.onClear - remove every filter
 * @returns {JSX.Element}
 */
export default function QueueFilters({ datasets, datasetKey, filters, onDatasetChange, onChange, onClear }) {
  const narrow = useNarrowScreen(560)
  const count = activeFilterCount(filters)
  const advancedCount = [filters.risk_level, filters.status, filters.flagged, filters.source, filters.batch_id].filter(Boolean).length
  const newFlags = filters.status === 'new' && filters.flagged === 'true'
  const dataset = datasets.find((d) => d.key === datasetKey)
  const finalModel = dataset?.models.find((m) => m.key === dataset.final_model)
  const reset = count > 0 && <Button size="sm" onClick={onClear}>Clear all filters</Button>
  const controls = (
    <>
      <div className="queue-search">
        <DatasetSelect datasets={datasets} value={datasetKey} onChange={onDatasetChange} showHelp={false} />
        <PausedTextField label="Search by entity ID or note" type="search" value={filters.q}
          onCommit={(value) => onChange({ q: value }, { replace: true })} placeholder="Entity ID or words in a note" />
      </div>
      <div className="queue-views" role="group" aria-label="Quick filters">
        <button type="button" aria-pressed={count === 0} onClick={onClear}>All results</button>
        <button type="button" aria-pressed={newFlags} onClick={() => onChange({ status: newFlags ? '' : 'new', flagged: newFlags ? '' : 'true' })}>New flags</button>
        <button type="button" aria-pressed={filters.status === 'escalated'}
          onClick={() => onChange({ status: filters.status === 'escalated' ? '' : 'escalated', flagged: '' })}>Escalated</button>
      </div>
      {finalModel && <ScoreThreshold key={datasetKey} model={finalModel} value={filters.min_ratio}
        onCommit={(value) => onChange({ min_ratio: value }, { replace: true })} />}
      <details className="queue-more">
        <summary><Icon name="thresholds" size={17} />More filters{advancedCount > 0 && <span>({advancedCount} active)</span>}<Icon name="chevronDown" size={16} /></summary>
        <div className="queue-filters">
          <Select label="Risk level" value={filters.risk_level} onChange={(value) => onChange({ risk_level: value })} options={RISK_OPTIONS} />
          <Select label="Review status" value={filters.status} onChange={(value) => onChange({ status: value })} options={STATUS_OPTIONS} />
          <Select label="Flag" value={filters.flagged} onChange={(value) => onChange({ flagged: value })} options={FLAG_OPTIONS} />
          <Select label="Source" value={filters.source} onChange={(value) => onChange({ source: value })} options={SOURCE_OPTIONS} />
          <PausedTextField label="Batch" value={filters.batch_id} onCommit={(value) => onChange({ batch_id: value.trim() }, { replace: true })} placeholder="Any batch" />
        </div>
      </details>
      {(filters.utc_slot || filters.score_bins || filters.category_value || filters.from || filters.to) && (
        <div className="row queue-chips">
          {filters.utc_slot && <Chip removeLabel="Clear check hour" onRemove={() => onChange({ utc_slot: '' })}>{['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][Math.floor(Number(filters.utc_slot) / 24)]} {Number(filters.utc_slot) % 24}:00 UTC</Chip>}
          {filters.score_bins && <Chip onRemove={() => onChange({ score_bins: '' })} removeLabel="Clear score selection">Overview score selection</Chip>}
          {filters.category_value && (
            <Chip
              onRemove={() => onChange({ category_field: '', category_value: '' })}
              removeLabel={`Remove category filter: ${filters.category_value}`}
            >
              Category: {filters.category_value}
            </Chip>
          )}
          {(filters.from || filters.to) && (
            <Chip onRemove={() => onChange({ from: '', to: '' })} removeLabel="Remove time range filter">
              Saved {filters.from ? `from ${formatDateTime(filters.from)}` : ''} {filters.to ? `to ${formatDateTime(filters.to)}` : ''}
            </Chip>
          )}
        </div>
      )}
    </>
  )
  if (narrow) {
    return (
      <details className="queue-filter-drawer">
        <summary>
          <Icon name="thresholds" size={18} />
          <strong>Search and filter</strong>
          {count > 0 && <span>{count} active</span>}
          <Icon name="chevronDown" size={16} />
        </summary>
        <div className="stack">{controls}{reset}</div>
      </details>
    )
  }
  return <Panel className="queue-scope" title="Queue filters" actions={reset}>{controls}</Panel>
}
