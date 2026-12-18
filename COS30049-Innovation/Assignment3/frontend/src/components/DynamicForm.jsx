/**
 * DynamicForm.jsx - renders a payment form from the field list returned by
 * GET /api/datasets/{dataset}/schema.
 *
 * What it does:
 *  - Groups fields into "main" (always open), "history" and "advanced" (collapsed
 *    by default, opened automatically if one of their fields has an error).
 *  - Picks the control from `field.type`: number/integer -> NumberField,
 *    category -> Select, boolean -> Checkbox; weekday (0-6) -> Select of day names.
 *  - Validates on the client with lib/validation.js (errors block submit, range
 *    problems are warnings) and shows messages inline plus an ErrorSummary.
 *  - Merges server-side errors: pass the `fields` list of a 422 response as
 *    `serverErrors` and the messages appear on the same inline slots and in the same
 *    summary. A server message disappears as soon as the user edits that field.
 *  - Tracks DIRTY fields (changed from their initial value). When a request starts
 *    from a sample (`sendOnlyChanged`), only dirty fields are sent, because the server
 *    fills the rest from the stored sample.
 *
 * To load a different sample or dataset, give the component a new `key`; it then
 * starts again from the new `initialValues`.
 */
import { useState } from 'react'
import Button from './Button.jsx'
import Checkbox from './Checkbox.jsx'
import ErrorSummary from './ErrorSummary.jsx'
import Icon from './Icon.jsx'
import NumberField from './NumberField.jsx'
import Select from './Select.jsx'
import { formatUgxAsUsd, UGX_USD_REFERENCE } from '../lib/format.js'
import { buildFieldsPayload, errorsFromServer, initialValues as makeInitialValues, parseNumber, validateForm } from '../lib/validation.js'

/** Stable default for `serverErrors`: a fresh [] on every render would look like "new errors" each time. */
const NO_ERRORS = []

/** Weekday values follow the datasets: 0 = Monday ... 6 = Sunday. */
const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

/** Display order and titles of the field groups. */
const GROUPS = [
  { id: 'main', title: 'Payment details', collapsible: false },
  { id: 'history', title: 'Account history (optional)', collapsible: true },
  { id: 'advanced', title: 'Advanced model inputs (optional)', collapsible: true },
]

/**
 * Help text for a field: the schema help plus the typical (training) range.
 * @param {object} field
 * @param {unknown} raw - the current value when valid
 * @returns {string|undefined}
 */
function helpFor(field, raw) {
  const parts = []
  if (field.unit === 'UGX' && (field.type === 'number' || field.type === 'integer')) {
    const amount = parseNumber(raw)
    parts.push('Enter Ugandan shillings (UGX).')
    if (Number.isFinite(amount)) parts.push(`${formatUgxAsUsd(amount)} at the ${UGX_USD_REFERENCE.period} rate.`)
  }
  if (field.help) parts.push(field.help)
  if ((field.type === 'number' || field.type === 'integer') && typeof field.min === 'number' && typeof field.max === 'number') {
    parts.push(`Typical range: ${field.min} to ${field.max}.`)
  }
  return parts.length ? parts.join(' ') : undefined
}

/**
 * @param {object} props
 * @param {object[]} props.fields - field definitions from the schema endpoint
 * @param {Record<string, unknown>} [props.initialValues] - starting values by field name (e.g. a loaded sample); schema defaults fill the rest
 * @param {(result: {fields: object, values: object, changed: string[], warnings: object}) => void} props.onSubmit
 *        called with valid data: `fields` is the request's `fields` object, `changed` the dirty field names
 * @param {boolean} [props.sendOnlyChanged=false] - send only dirty fields (use when `base_sample_id` is set)
 * @param {Array<{field?: string, message: string}>} [props.serverErrors] - `fields` array of a 422 error
 * @param {boolean} [props.submitting=false] - disables the submit button and shows a spinner
 * @param {string} [props.submitLabel='Check payment']
 * @param {string} [props.idPrefix='field'] - prefix for DOM ids (needed if two forms share a page)
 * @param {import('react').ReactNode} [props.children] - extra content shown above the buttons (e.g. an entity id box)
 * @param {import('react').ReactNode} [props.extraActions] - extra buttons shown next to the submit button (e.g. "Compare all models")
 * @returns {JSX.Element}
 */
export default function DynamicForm({
  fields,
  initialValues,
  onSubmit,
  sendOnlyChanged = false,
  serverErrors = NO_ERRORS,
  submitting = false,
  submitLabel = 'Check payment',
  idPrefix = 'field',
  children,
  extraActions,
}) {
  // The values the form started with; used to decide whether a field is "dirty".
  const [startValues] = useState(() => makeInitialValues(fields, initialValues))
  const [values, setValues] = useState(startValues)
  const [dirty, setDirty] = useState([]) // names of fields the user changed
  const [touched, setTouched] = useState({}) // names of fields the user has left (blur)
  const [submitCount, setSubmitCount] = useState(0)
  const [openGroups, setOpenGroups] = useState({ main: true, history: false, advanced: false })

  // Server errors, kept in state so an edit can remove one. We rebuild it whenever the
  // parent passes a new array (compared during render, the pattern React recommends
  // for "reset state when a prop changes").
  const [server, setServer] = useState({ source: serverErrors, map: errorsFromServer(serverErrors) })
  if (serverErrors !== server.source) {
    const map = errorsFromServer(serverErrors)
    setServer({ source: serverErrors, map })
    // Open any collapsed group that contains a field the server complained about.
    setOpenGroups((current) => openGroupsWithErrors(current, fields, map))
    setSubmitCount((count) => count + 1)
  }

  const { errors: clientErrors, warnings } = validateForm(fields, values)
  const showAll = submitCount > 0

  /** Final message for a field: server message wins, then client error if it should be visible. */
  function errorFor(name) {
    if (server.map[name]) return server.map[name]
    if ((showAll || touched[name]) && clientErrors[name]) return clientErrors[name]
    return null
  }

  /** Warning is shown once the field was touched (or on submit) and has no error. */
  function warningFor(name) {
    if (errorFor(name)) return null
    return showAll || touched[name] ? warnings[name] || null : null
  }

  /** Update one value, track dirtiness, and clear any server message for that field. */
  function setValue(name, value) {
    setValues((current) => ({ ...current, [name]: value }))
    setDirty((current) => {
      const changed = value !== startValues[name]
      const without = current.filter((n) => n !== name)
      return changed ? [...without, name] : without
    })
    if (server.map[name]) {
      setServer((current) => {
        const map = { ...current.map }
        delete map[name]
        return { ...current, map }
      })
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    setSubmitCount((count) => count + 1)
    if (Object.keys(clientErrors).length > 0) {
      setOpenGroups((current) => openGroupsWithErrors(current, fields, clientErrors))
      return
    }
    onSubmit({
      fields: buildFieldsPayload(fields, values, { onlyNames: sendOnlyChanged ? dirty : null }),
      values,
      changed: dirty,
      warnings,
    })
  }

  // Everything that should appear in the summary, in form order. Server errors for
  // names that are not on the form (for example "entity_id") become general messages.
  const summary = []
  if (showAll) {
    for (const field of fields) {
      const message = server.map[field.name] || clientErrors[field.name]
      if (message) summary.push({ field: field.name, id: `${idPrefix}-${field.name}`, message })
    }
    const known = new Set(fields.map((f) => f.name))
    for (const [name, message] of Object.entries(server.map)) {
      if (!known.has(name)) summary.push({ field: name, message: name ? `${name}: ${message}` : message })
    }
  }

  /** Render the right control for one field. */
  function renderField(field) {
    const id = `${idPrefix}-${field.name}`
    const common = { id, label: field.label || field.name, help: helpFor(field, clientErrors[field.name] ? undefined : values[field.name]), error: errorFor(field.name) }
    const onBlur = () => setTouched((current) => (current[field.name] ? current : { ...current, [field.name]: true }))

    if (field.type === 'boolean') {
      return <Checkbox {...common} checked={Boolean(values[field.name])} onChange={(v) => setValue(field.name, v)} />
    }
    if (field.name === 'weekday') {
      // Same 0-6 integer the model expects, picked by day name instead of typed.
      return (
        <Select
          {...common}
          help={undefined}
          required={field.required}
          warning={warningFor(field.name)}
          value={String(values[field.name] ?? '')}
          onChange={(v) => {
            setValue(field.name, v)
            onBlur()
          }}
          options={WEEKDAYS.map((label, value) => ({ value: String(value), label }))}
          placeholder={field.required ? 'Choose…' : '(not set)'}
        />
      )
    }
    if (field.type === 'category') {
      return (
        <Select
          {...common}
          required={field.required}
          warning={warningFor(field.name)}
          value={String(values[field.name] ?? '')}
          onChange={(v) => {
            setValue(field.name, v)
            onBlur()
          }}
          options={field.options || []}
          placeholder={field.required ? 'Choose…' : '(not set)'}
        />
      )
    }
    return (
      <NumberField
        {...common}
        required={field.required}
        warning={warningFor(field.name)}
        unit={field.unit || undefined}
        integer={field.type === 'integer'}
        value={String(values[field.name] ?? '')}
        onChange={(v) => setValue(field.name, v)}
        onBlur={onBlur}
      />
    )
  }

  return (
    <form className="dynamic-form" onSubmit={handleSubmit} noValidate>
      <ErrorSummary errors={summary} focusToken={submitCount} />

      {GROUPS.map((group) => {
        const groupFields = fields.filter((f) => (f.group || 'main') === group.id)
        if (groupFields.length === 0) return null
        const open = !group.collapsible || openGroups[group.id]
        const bodyId = `${idPrefix}-group-${group.id}`
        const changedHere = groupFields.filter((f) => dirty.includes(f.name)).length
        return (
          <fieldset key={group.id} className="form-group">
            {group.collapsible ? (
              <legend className="form-group__legend">
                <button
                  type="button"
                  className="form-group__toggle"
                  aria-expanded={open}
                  aria-controls={bodyId}
                  onClick={() => setOpenGroups((current) => ({ ...current, [group.id]: !current[group.id] }))}
                >
                  <Icon name={open ? 'chevronUp' : 'chevronDown'} size={16} />
                  <span>{group.title}</span>
                  <span className="form-group__count">
                    {groupFields.length} fields{changedHere ? `, ${changedHere} changed` : ''}
                  </span>
                </button>
              </legend>
            ) : (
              <legend className="form-group__legend form-group__legend--static">{group.title}</legend>
            )}
            {open && (
              <div id={bodyId} className="form-grid">
                {groupFields.map((field) => (
                  <div key={field.name} className="form-grid__item">
                    {renderField(field)}
                  </div>
                ))}
              </div>
            )}
          </fieldset>
        )
      })}

      {children}

      <div className="form-actions">
        <Button type="submit" variant="primary" loading={submitting}>
          {submitLabel}
        </Button>
        {extraActions}
        {sendOnlyChanged && (
          <p className="form-actions__note text-sm muted">
            Starting from a sample: only the {dirty.length} field{dirty.length === 1 ? '' : 's'} you change will be sent.
          </p>
        )}
      </div>
    </form>
  )
}

/**
 * Return a copy of `open` where every collapsible group that contains a field with an
 * error is open. Pure helper kept outside the component so it is easy to read.
 * @param {Record<string, boolean>} open - current open/closed state per group
 * @param {object[]} fields - schema fields
 * @param {Record<string, string>} errors - error messages by field name
 * @returns {Record<string, boolean>}
 */
function openGroupsWithErrors(open, fields, errors) {
  const next = { ...open }
  for (const field of fields) {
    if (errors[field.name]) next[field.group || 'main'] = true
  }
  return next
}
