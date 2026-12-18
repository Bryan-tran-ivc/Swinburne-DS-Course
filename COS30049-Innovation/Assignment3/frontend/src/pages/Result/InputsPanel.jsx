/**
 * InputsPanel.jsx - the values that were scored, as tables, plus any warnings.
 *
 * The schema (labels, units and groups) decides the layout: main fields are always
 * visible, history and advanced fields are folded into <details> so a long ULB payment
 * (28 anonymous components) does not bury the page. Without a schema (still loading or
 * failed) the raw field names are listed instead, so the inputs are never hidden.
 */
import DataTable from '../../components/DataTable.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Icon from '../../components/Icon.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { formatMoney, formatNumber, UGX_USD_REFERENCE } from '../../lib/format.js'

/** Titles of the folded groups. */
const GROUP_TITLES = { history: 'History fields', advanced: 'Advanced model inputs' }

/**
 * One input value as text, with its unit.
 * @param {object|undefined} field - schema field (undefined in the fallback list)
 * @param {unknown} value
 * @returns {string}
 */
export function formatInput(field, value) {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'number' && field?.unit === 'UGX') return formatMoney(value, field.unit)
  if (typeof value === 'number') return `${formatNumber(value, 4)}${field && field.unit ? ` ${field.unit}` : ''}`
  return String(value)
}

const COLUMNS = [
  { key: 'label', header: 'Field' },
  { key: 'text', header: 'Value', align: 'right' },
]

/**
 * @param {object} props
 * @param {string} props.caption - screen-reader caption of the table
 * @param {Array<{name: string, label: string, text: string}>} props.rows
 * @returns {JSX.Element}
 */
function InputTable({ caption, rows }) {
  return <DataTable caption={caption} columns={COLUMNS} rows={rows} rowKey="name" />
}

/**
 * @param {object} props
 * @param {object} props.prediction - the Prediction object
 * @param {object[]|null} props.fields - schema fields, or null while unavailable
 * @param {boolean} props.fieldsLoading - schema request still running
 * @returns {JSX.Element}
 */
export default function InputsPanel({ prediction, fields, fieldsLoading }) {
  const inputs = prediction.inputs || {}
  const names = Object.keys(inputs)
  const hasShillings = fields?.some(field => field.unit === 'UGX' && Number.isFinite(inputs[field.name]))

  let body
  if (names.length === 0) {
    body = (
      <EmptyState
        title="No typed inputs"
        message="This payment was scored from a stored sample, so there are no input fields to show."
      />
    )
  } else if (fieldsLoading) {
    body = <Skeleton height="8rem" />
  } else if (!fields) {
    body = <InputTable caption="Inputs" rows={names.map((name) => ({ name, label: name, text: formatInput(undefined, inputs[name]) }))} />
  } else {
    const rowsFor = (group) =>
      fields
        .filter((f) => (f.group || 'main') === group && f.name in inputs)
        .map((f) => ({ name: f.name, label: f.label || f.name, text: formatInput(f, inputs[f.name]) }))
    const main = rowsFor('main')
    body = (
      <div className="stack">
        {main.length > 0 && <InputTable caption="Main inputs" rows={main} />}
        {['history', 'advanced'].map((group) => {
          const rows = rowsFor(group)
          if (rows.length === 0) return null
          return (
            <details key={group} className="fold">
              <summary>
                {GROUP_TITLES[group]} ({rows.length})
              </summary>
              <InputTable caption={GROUP_TITLES[group]} rows={rows} />
            </details>
          )
        })}
      </div>
    )
  }

  const warnings = prediction.warnings || []
  return (
    <Panel title="What was scored">
      {warnings.length > 0 && (
        <div className="warning-box" role="note">
          <h3 className="warning-box__title">
            <Icon name="warning" size={18} />
            <span>Warnings</span>
          </h3>
          <ul>
            {warnings.map((w, index) => (
              <li key={`${w.field}-${index}`}>{w.field ? `${w.field}: ${w.message}` : w.message}</li>
            ))}
          </ul>
        </div>
      )}
      {body}
      {hasShillings && (
        <p className="muted text-sm">
          UGX means Ugandan shillings. Dollar estimates use the {UGX_USD_REFERENCE.period} average of {formatNumber(UGX_USD_REFERENCE.shillingsPerDollar, 2)} UGX per US$1.{' '}
          <a href={UGX_USD_REFERENCE.source} target="_blank" rel="noreferrer">Uganda Ministry of Finance, Table 36</a>
        </p>
      )}
    </Panel>
  )
}
