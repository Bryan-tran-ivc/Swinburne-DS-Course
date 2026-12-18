/**
 * Select.jsx - a labelled drop-down (native <select>).
 *
 * The native element is used on purpose: it is fully keyboard and screen-reader
 * accessible and gives phones their own picker.
 */
import { useId } from 'react'
import Field, { describedBy } from './Field.jsx'

/**
 * @param {object} props
 * @param {string} props.label
 * @param {string} props.value - selected option value ('' for none)
 * @param {(value: string) => void} props.onChange - called with the new value
 * @param {Array<string|number|{value: string|number, label: string}>} props.options - plain values or {value,label}
 * @param {string} [props.id]
 * @param {string} [props.placeholder] - when set, an empty first option with this text is shown
 * @param {string} [props.help]
 * @param {string|null} [props.error]
 * @param {string|null} [props.warning]
 * @param {boolean} [props.required]
 * @param {boolean} [props.disabled]
 * @param {boolean} [props.hideLabel]
 * @returns {JSX.Element}
 */
export default function Select({
  label,
  value,
  onChange,
  options,
  id,
  placeholder,
  help,
  error,
  warning,
  required,
  disabled,
  hideLabel,
}) {
  const generated = useId()
  const controlId = id || generated
  return (
    <Field id={controlId} label={label} required={required} help={help} error={error} warning={warning} hideLabel={hideLabel}>
      <select
        id={controlId}
        className="control control--select"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
        required={required}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy(controlId, { help, error, warning })}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((option) => {
          const optionValue = typeof option === 'object' ? option.value : option
          const optionLabel = typeof option === 'object' ? option.label : String(option)
          return (
            <option key={String(optionValue)} value={optionValue}>
              {optionLabel}
            </option>
          )
        })}
      </select>
    </Field>
  )
}
