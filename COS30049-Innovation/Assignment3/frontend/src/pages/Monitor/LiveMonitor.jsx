import { getMonitorStatus } from '../../api/monitor.js'
import ErrorState from '../../components/ErrorState.jsx'
import { useAsync } from '../../hooks/useAsync.js'
import { formatPercent } from '../../lib/format.js'
import MonitorSession from './MonitorSession.jsx'
import './monitor.css'

export default function LiveMonitor({ dataset, modelKey }) {
  const status = useAsync(({ signal }) => getMonitorStatus(dataset.key, { signal }), [dataset.key])

  return (
    <div className="stack">
      {status.error && <ErrorState error={status.error} onRetry={status.reload} title="The replay details could not be loaded" />}
      <MonitorSession
        key={`${dataset.key}/${modelKey}`}
        dataset={dataset}
        modelKey={modelKey}
        totalRows={status.data?.rows}
      />
      {status.data && (
        <details className="monitor-sample">
          <summary>About the research replay</summary>
          <p>The sample includes extra known fraud cases. Its fraud rate differs from the full test period.</p>
          <p>{status.data.note}</p>
          <dl className="monitor-rates">
            <div><dt>Payments in replay</dt><dd>{status.data.rows.toLocaleString('en-AU')}</dd></div>
            <div><dt>Fraud in replay</dt><dd>{formatPercent(status.data.replay_fraud_rate, 2)}</dd></div>
            <div><dt>Fraud in test period</dt><dd>{formatPercent(status.data.true_test_fraud_rate, 3)}</dd></div>
          </dl>
        </details>
      )}
    </div>
  )
}
