/**
 * KpiRow.jsx - the headline numbers of the Overview page, in one band.
 *
 * The count of high-risk results waiting for review is not here: it is the page's
 * headline (see OverviewBody), because it is the one number that asks for action.
 */
import KpiCard from '../../components/KpiCard.jsx'
import { formatNumber, formatPercent } from '../../lib/format.js'

/**
 * @param {object} props
 * @param {{scored: number, flagged: number, flag_rate: number, median_latency_ms: number}} props.kpis
 * @returns {JSX.Element}
 */
export default function KpiRow({ kpis, allLink, flaggedLink }) {
  return (
    <section aria-label="Key numbers" className="grid-kpi">
      <KpiCard to={allLink} label="Payments scored" value={formatNumber(kpis.scored)} hint="View matching payments" />
      <KpiCard to={flaggedLink} label="Flagged for review" value={formatNumber(kpis.flagged)} hint="View flagged payments" />
      <KpiCard label="Flag rate" value={formatPercent(kpis.flag_rate)} hint="Of payments scored here" />
      <KpiCard label="Scoring time" value={`${formatNumber(kpis.median_latency_ms)} ms`} hint="Median per payment" />
    </section>
  )
}
