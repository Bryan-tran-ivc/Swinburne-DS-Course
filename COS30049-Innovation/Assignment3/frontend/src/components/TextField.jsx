/**
 * TextField.jsx - a labelled single-line text input, or a textarea when `multiline`.
 *
 * Convention for all form controls in this app: `onChange` receives the NEW VALUE
 * (a string), not the DOM event, so callers write `onChange={setName}`.
 */
import { useId } from 'react'
import Field, { describedBy } from './Field.jsx'

/**
 * @param {object} props
 * @param {string} props.label - visible label
 * @param {string} props.value - current text (controlled)
 * @param {(value: string) => void} props.onChange - called with the new text
 * @param {string} [props.id] - control id (generated if omitted)
 * @param {boolean} [props.multiline=false] - render a textarea
 * @param {number} [props.rows=3] - textarea rows
 * @param {number} [props.maxLength] - maximum characters; a counter is shown for textareas
 * @param {string} [props.help]
 * @param {string|null} [props.error]
 * @param {string|null} [props.warning]
 * @param {boolean} [props.required]
 * @param {boolean} [props.hideLabel]
 * @param {string} [props.type='text'] - input type (text, search, email...)
 * @param {string} [props.placeholder]
 * @param {boolean} [props.disabled]
 * @param {() => void} [props.onBlur]
 * @param {string} [props.autoComplete] - browser autofill hint, e.g. "username" or "current-password"
 * @returns {JSX.Element}
 */
export default function TextField({
  label,
  value,
  onChange,
  id,
  multiline = false,
  rows = 3,
  maxLength,
  help,
  error,
  warning,
  required,
  hideLabel,
  type = 'text',
  placeholder,
  disabled,
  onBlur,
  autoComplete,
}) {
  const generated = useId()
  const controlId = id || generated
  const common = {
    id: controlId,
    value,
    onChange: (event) => onChange(event.target.value),
    onBlur,
    autoComplete,
    disabled,
    placeholder,
    maxLength,
    required,
    className: 'control',
    'aria-invalid': error ? 'true' : undefined,
    'aria-describedby': describedBy(controlId, { help, error, warning }),
  }
  return (
    <Field id={controlId} label={label} required={required} help={help} error={error} warning={warning} hideLabel={hideLabel}>
      {multiline ? <textarea rows={rows} {...common} /> : <input type={type} {...common} />}
      {multiline && maxLength && (
        <p className="field__counter" aria-hidden="true">
          {value.length} / {maxLength}
        </p>
      )}
    </Field>
  )
}
