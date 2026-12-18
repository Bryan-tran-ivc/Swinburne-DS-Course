/**
 * KpiCard.jsx - one headline number with a label, for the KPI row of a page.
 */
import CountUp from './CountUp.jsx'
import Skeleton from './Skeleton.jsx'
import { Link } from 'react-router-dom'
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {string} props.label - what the number is, e.g. "Payments scored"
 * @param {string|number} [props.value] - the number, already formatted for display
 * @param {string} [props.hint] - small grey line under the number, e.g. "last 24 hours"
 * @param {boolean} [props.loading=false] - show a skeleton instead of the value
 * @returns {JSX.Element}
 */
export default function KpiCard({ label, value, hint, loading = false, to }) {
  const Card = to ? Link : 'div'
  return (
    <Card className="kpi" to={to}>
      <p className="kpi__label">{label}</p>
      {loading ? <Skeleton height="2rem" width="60%" /> : <p className="kpi__value num"><CountUp value={value ?? '—'} /></p>}
      {hint && <p className="kpi__hint">{hint} {to && <Icon name="chevronRight" size={14} />}</p>}
    </Card>
  )
}
