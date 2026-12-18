/**
 * Field.jsx - the label + help + message wrapper shared by every form control
 * (TextField, NumberField, Select, Checkbox).
 *
 * One wrapper means every control gets the same accessible structure:
 *   - a <label> tied to the control by `htmlFor`,
 *   - help, warning and error text tied to the control by `aria-describedby`,
 *   - an icon plus words for errors and warnings (never colour alone).
 */
import Icon from './Icon.jsx'

/**
 * Build the `aria-describedby` value for a control.
 * @param {string} id - the control's id
 * @param {{help?: string, error?: string|null, warning?: string|null}} messages
 * @returns {string|undefined} space-separated ids, or undefined when there is nothing to describe
 */
export function describedBy(id, { help, error, warning }) {
  const ids = []
  if (help) ids.push(`${id}-help`)
  if (warning) ids.push(`${id}-warning`)
  if (error) ids.push(`${id}-error`)
  return ids.length ? ids.join(' ') : undefined
}

/**
 * @param {object} props
 * @param {string} props.id - id of the control inside (must match the control's own id)
 * @param {string} props.label - visible label text
 * @param {boolean} [props.required] - shows "(required)" after the label
 * @param {string} [props.help] - helper text shown under the control
 * @param {string|null} [props.error] - error message, shown in red text with an icon
 * @param {string|null} [props.warning] - warning message, shown in amber text with an icon
 * @param {boolean} [props.hideLabel=false] - visually hide the label but keep it for screen readers
 * @param {string} [props.className]
 * @param {import('react').ReactNode} props.children - the control
 * @returns {JSX.Element}
 */
export default function Field({ id, label, required, help, error, warning, hideLabel = false, className = '', children }) {
  return (
    <div className={`field ${error ? 'field--invalid' : ''} ${className}`.trim()}>
      <label htmlFor={id} className={hideLabel ? 'visually-hidden' : 'field__label'}>
        {label}
        {required && <span className="field__required"> (required)</span>}
      </label>
      {children}
      {help && (
        <p id={`${id}-help`} className="field__help">
          {help}
        </p>
      )}
      {warning && (
        <p id={`${id}-warning`} className="field__message field__message--warning">
          <Icon name="warning" size={16} />
          <span>{warning}</span>
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="field__message field__message--error">
          <Icon name="error" size={16} />
          <span>{error}</span>
        </p>
      )}
    </div>
  )
}
