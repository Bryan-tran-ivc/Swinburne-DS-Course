/**
 * LinkList.jsx - a short list of "go here next" links: an icon, the words, and a red
 * arrow at the right edge, with a hairline between rows.
 *
 * Used where the page offers a few next steps (the Overview hero, the first-run panel).
 * The whole row is the link, so it is an easy target for a finger as well as a mouse.
 */
import { Link } from 'react-router-dom'
import Icon from './Icon.jsx'
import './extras.css'

/**
 * @param {object} props
 * @param {Array<{to: string, label: string, icon?: string}>} props.items - links in order
 * @param {string} [props.label] - accessible name for the list
 * @returns {JSX.Element}
 */
export default function LinkList({ items, label }) {
  return (
    <ul className="link-list" aria-label={label}>
      {items.map((item) => (
        <li key={item.to}>
          <Link className="link-row" to={item.to}>
            {item.icon && <Icon name={item.icon} size={20} className="link-row__icon" />}
            <span className="link-row__label">{item.label}</span>
            <Icon name="chevronRight" size={20} className="link-row__arrow" />
          </Link>
        </li>
      ))}
    </ul>
  )
}
