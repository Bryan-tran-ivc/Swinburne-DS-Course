/**
 * Checkbox.jsx - a labelled tick box, used by DynamicForm for `boolean` fields.
 * (Not on the original component list; the form needs it for yes/no fields.)
 */
import { useId } from 'react'
import { describedBy } from './Field.jsx'
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {string} props.label - text next to the box
 * @param {boolean} props.checked
 * @param {(checked: boolean) => void} props.onChange - called with the new checked state
 * @param {string} [props.id]
 * @param {string} [props.help]
 * @param {string|null} [props.error]
 * @param {boolean} [props.disabled]
 * @returns {JSX.Element}
 */
export default function Checkbox({ label, checked, onChange, id, help, error, disabled }) {
  const generated = useId()
  const controlId = id || generated
  return (
    <div className="field field--checkbox">
      <label className="checkbox" htmlFor={controlId}>
        <input
          id={controlId}
          type="checkbox"
          checked={checked}
          disabled={disabled}
          onChange={(event) => onChange(event.target.checked)}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy(controlId, { help, error })}
        />
        <span>{label}</span>
      </label>
      {help && (
        <p id={`${controlId}-help`} className="field__help">
          {help}
        </p>
      )}
      {error && (
        <p id={`${controlId}-error`} className="field__message field__message--error">
          <Icon name="error" size={16} />
          <span>{error}</span>
        </p>
      )}
    </div>
  )
}
