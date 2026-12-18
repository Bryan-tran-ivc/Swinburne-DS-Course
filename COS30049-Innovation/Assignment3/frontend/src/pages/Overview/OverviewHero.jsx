import { useEffect } from 'react'
import Button from '../../components/Button.jsx'
import { formatNumber } from '../../lib/format.js'

function headline(kpis, filtered, applications) {
  if (!kpis) return 'Portfolio overview'
  if (!kpis.scored) return filtered ? 'No results match these filters.' : 'Your first check starts here.'
  if (!kpis.unreviewed_high) return 'No high-risk items awaiting review.'
  const n = kpis.unreviewed_high
  const noun = applications ? 'application' : 'payment'
  return `${formatNumber(n)} high-risk ${noun}${n === 1 ? ' needs' : 's need'} review.`
}

export default function OverviewHero({ dataset, kpis, filtersActive, queueLink }) {
  useEffect(() => { document.title = 'Portfolio overview · FraudLens' }, [])
  const date = new Date().toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
  return <header className="overview-heading fraudlens-hero">
    <div>
      <div className="overview-heading__context"><span>Portfolio overview</span><time>{date}</time></div>
      <h1>{headline(kpis, filtersActive, dataset?.key === 'baf')}</h1>
      {dataset && <p>{dataset.name}{kpis?.scored > 0 ? ` · ${formatNumber(kpis.scored)} scored in this view` : ''}</p>}
    </div>
    {dataset && <div className="overview-heading__actions">
      {kpis?.unreviewed_high > 0 && <Button to={queueLink} variant="primary" icon="queue">Open review queue</Button>}
      <Button to={`/check?dataset=${encodeURIComponent(dataset.key)}`} icon="check_payment">Check a payment</Button>
      <Button to={`/visualization?dataset=${encodeURIComponent(dataset.key)}`} icon="overview">View charts</Button>
    </div>}
  </header>
}
