/**
 * RiskBadge.jsx - shows a risk level as WORD + ICON + COLOUR.
 *
 * Risk must never depend on colour alone, so each level has its own
 * word and its own icon shape: low = circle with tick, medium = diamond, high = triangle.
 * The shared risk tokens set the palette for the current theme.
 */
import Icon from './Icon.jsx'
import { RISK_META } from '../lib/risk.js'

/**
 * @param {object} props
 * @param {'low'|'medium'|'high'} props.level - the risk level from the API
 * @param {'md'|'lg'} [props.size='md'] - lg is used for the result page headline
 * @returns {JSX.Element}
 */
export default function RiskBadge({ level, size = 'md' }) {
  const meta = RISK_META[level]
  if (!meta) return <span className="risk-badge risk-badge--unknown">Unknown</span>
  return (
    <span className={`risk-badge risk-badge--${level} risk-badge--${size}`}>
      <Icon name={level} size={size === 'lg' ? 22 : 16} />
      <span>{meta.label}</span>
    </span>
  )
}
