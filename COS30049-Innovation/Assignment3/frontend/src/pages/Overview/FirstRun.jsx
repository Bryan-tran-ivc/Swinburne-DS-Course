import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Button from '../../components/Button.jsx'
import Icon from '../../components/Icon.jsx'
import { illustrations } from '../../assets/illustrations/index.js'
import SampleModal from '../Check/SampleModal.jsx'

export default function FirstRun({ dataset }) {
  const [browsing, setBrowsing] = useState(false)
  const navigate = useNavigate()
  const query = `dataset=${encodeURIComponent(dataset.key)}`
  const firstCheck = dataset.input_mode === 'sample'
    ? 'Choose a stored example and see which details contribute to its risk score.'
    : 'Try a stored example or enter a payment to see its risk score and what contributed to it.'

  return (
    <section className="overview-start" aria-labelledby="first-check-title">
      <div className="overview-start__primary">
        <div className="overview-start__content">
          <h2 id="first-check-title">Check your first payment</h2>
          <p>{firstCheck}</p>
          <Button variant="primary" icon="search" onClick={() => setBrowsing(true)}>Browse sample payments</Button>
        </div>
        <img className="overview-start__art" src={illustrations.payment} alt="" width="1120" height="560" />
      </div>
      <div className="overview-start__options">
        <Link className="overview-task" to={`/check?mode=live&${query}`}>
          <span className="overview-task__icon"><Icon name="monitor" size={22} /></span>
          <span><strong>Replay recorded payments</strong><small>Watch payments arrive and see which ones are flagged.</small></span>
        </Link>
        <Link className="overview-task" to={`/queue?${query}&upload=1`}>
          <span className="overview-task__icon"><Icon name="upload" size={22} /></span>
          <span><strong>Upload a CSV</strong><small>Check a batch of payments together and review the results.</small></span>
        </Link>
      </div>
      {browsing && <SampleModal open onClose={() => setBrowsing(false)} datasetKey={dataset.key} datasetName={dataset.name}
        onPick={id => navigate(`/check?${query}&sample=${id}`)} />}
    </section>
  )
}
