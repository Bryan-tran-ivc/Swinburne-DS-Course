/**
 * NumberField.jsx - a labelled numeric input with an optional unit.
 *
 * Why a text input and not type="number": the native number input hides invalid
 * text (the value becomes an empty string), swallows "1e5" and "12." while typing,
 * uses the browser's locale and shows spinner arrows that are easy to hit by accident.
 * Here the user's raw text is kept and checked by lib/validation.js, so the error
 * message can say exactly what is wrong. `inputMode="decimal"` still gives phones a
 * numeric keypad.
 *
 * Like every control, onChange receives the new raw string.
 */
import { useId } from 'react'
import Field, { describedBy } from './Field.jsx'

/**
 * @param {object} props
 * @param {string} props.label
 * @param {string} props.value - raw text typed by the user (controlled)
 * @param {(value: string) => void} props.onChange
 * @param {string} [props.id]
 * @param {string} [props.unit] - shown after the input, e.g. "UGX" or "km"
 * @param {boolean} [props.integer=false] - use the whole-number keypad
 * @param {string} [props.help]
 * @param {string|null} [props.error]
 * @param {string|null} [props.warning]
 * @param {boolean} [props.required]
 * @param {boolean} [props.disabled]
 * @param {boolean} [props.hideLabel]
 * @param {() => void} [props.onBlur]
 * @returns {JSX.Element}
 */
export default function NumberField({
  label,
  value,
  onChange,
  id,
  unit,
  integer = false,
  help,
  error,
  warning,
  required,
  disabled,
  hideLabel,
  onBlur,
}) {
  const generated = useId()
  const controlId = id || generated
  return (
    <Field id={controlId} label={label} required={required} help={help} error={error} warning={warning} hideLabel={hideLabel}>
      <div className="control-with-unit">
        <input
          id={controlId}
          className="control num"
          type="text"
          inputMode={integer ? 'numeric' : 'decimal'}
          autoComplete="off"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onBlur={onBlur}
          disabled={disabled}
          required={required}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy(controlId, { help, error, warning })}
        />
        {unit && <span className="control-with-unit__unit">{unit}</span>}
      </div>
    </Field>
  )
}
