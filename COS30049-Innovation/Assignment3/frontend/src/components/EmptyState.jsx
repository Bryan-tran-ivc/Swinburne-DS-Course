/**
 * EmptyState.jsx - the "nothing here yet" view of a list, table or page.
 *
 * Every async view needs one so an empty result explains itself
 * and, where possible, offers the next step.
 */
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {string} props.title - short headline, e.g. "No payments scored yet"
 * @param {string} [props.message] - one or two sentences of help
 * @param {import('react').ReactNode} [props.action] - a Button to offer the next step
 * @param {string} [props.icon='inbox'] - Icon name
 * @returns {JSX.Element}
 */
export default function EmptyState({ title, message, action, icon = 'inbox', illustration }) {
  return (
    <div className="state state--empty">
      {illustration || <Icon name={icon} size={32} className="state__icon" />}
      <h3 className="state__title">{title}</h3>
      {message && <p className="state__message">{message}</p>}
      {action && <div className="state__action">{action}</div>}
    </div>
  )
}
