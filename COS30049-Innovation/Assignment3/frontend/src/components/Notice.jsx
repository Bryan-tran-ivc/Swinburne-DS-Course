/**
 * Notice.jsx - a boxed message that stays on the page: an explanation, a caution or a
 * "this is demonstration data" label.
 *
 * Tone is shown by an icon and a heading word as well as by colour, so it never depends
 * on colour alone. Colours are neutral blue-grey (info) or amber (caution); red is kept
 * for High risk.
 */
import Icon from './Icon.jsx'
import './extras.css'

/**
 * @param {object} props
 * @param {'info'|'caution'} [props.tone='info']
 * @param {string} [props.title] - bold first line
 * @param {import('react').ReactNode} props.children - the message
 * @param {string} [props.className]
 * @returns {JSX.Element}
 */
export default function Notice({ tone = 'info', title, children, className = '' }) {
  return (
    <div className={`notice-box notice-box--${tone} ${className}`.trim()}>
      <Icon name={tone === 'caution' ? 'warning' : 'info'} size={20} className="notice-box__icon" />
      <div className="notice-box__body">
        {title && <p className="notice-box__title">{title}</p>}
        <div className="notice-box__text">{children}</div>
      </div>
    </div>
  )
}
