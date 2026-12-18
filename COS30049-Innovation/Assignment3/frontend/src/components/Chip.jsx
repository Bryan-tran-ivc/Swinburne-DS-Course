/**
 * Chip.jsx - a small pill that names an active filter and removes it when pressed.
 *
 * The whole pill is one button with a visible "x" icon and an accessible name that says
 * what pressing it does ("Remove filter: Category ProductId_3").
 */
import Icon from './Icon.jsx'
import './extras.css'

/**
 * @param {object} props
 * @param {import('react').ReactNode} props.children - the filter text, e.g. "Category: airtime"
 * @param {() => void} props.onRemove - called when the chip is pressed
 * @param {string} props.removeLabel - accessible name, e.g. "Remove filter: Category airtime"
 * @returns {JSX.Element}
 */
export default function Chip({ children, onRemove, removeLabel }) {
  return (
    <button type="button" className="chip" onClick={onRemove} aria-label={removeLabel}>
      <span>{children}</span>
      <Icon name="close" size={14} />
    </button>
  )
}
