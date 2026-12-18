/**
 * FactsPanel.jsx - a short, factual summary of the chosen dataset: real or synthetic,
 * how it takes input, and its size and fraud rate in each split.
 *
 * All numbers come from the catalog `facts`; nothing is hard-coded. The split table
 * matters because the models were tuned on validation and judged on test, and fraud is
 * rare, so the analyst should see how rare.
 */
import DataTable from '../../components/DataTable.jsx'
import Panel from '../../components/Panel.jsx'
import { INPUT_MODE_LABELS } from '../../lib/datasetInfo.js'
import { formatNumber, formatPercent } from '../../lib/format.js'

const SPLIT_COLUMNS = [
  { key: 'split', header: 'Split' },
  { key: 'rows', header: 'Rows', align: 'right', render: (r) => formatNumber(r.rows) },
  { key: 'rate', header: 'Fraud rate', align: 'right', render: (r) => formatPercent(r.rate, 2) },
]

/**
 * @param {object} props
 * @param {object} props.dataset - normalised dataset (see modelsData.js)
 * @returns {JSX.Element}
 */
export default function FactsPanel({ dataset }) {
  const facts = dataset.facts || {}
  const splits = [
    { split: 'Train', rows: facts.train_rows, rate: facts.train_fraud_rate },
    { split: 'Validation', rows: facts.validation_rows, rate: facts.validation_fraud_rate },
    { split: 'Test', rows: facts.test_rows, rate: facts.test_fraud_rate },
  ]
  return (
    <Panel title={`About ${dataset.name}`}>
      <div className="stack">
        <dl className="facts-list">
          <div>
            <dt>Kind</dt>
            <dd>{dataset.kind === 'real' ? 'Real data' : 'Synthetic benchmark (simulated)'}</dd>
          </div>
          <div>
            <dt>Input mode</dt>
            <dd>{INPUT_MODE_LABELS[dataset.inputMode] || dataset.inputMode}</dd>
          </div>
          {dataset.entity && (
            <div>
              <dt>History kept per</dt>
              <dd>{dataset.entity.label}</dd>
            </div>
          )}
          <div>
            <dt>Final model</dt>
            <dd>{(dataset.models.find((m) => m.key === dataset.finalModel) || {}).name || dataset.finalModel}</dd>
          </div>
        </dl>
        <DataTable caption={`Rows and fraud rate per split for ${dataset.name}`} columns={SPLIT_COLUMNS} rows={splits} rowKey="split" />
        {facts.split_rule && <p className="muted text-sm">How the data was split: {facts.split_rule}.</p>}
        {dataset.replay && dataset.replay.note && (
          <p className="muted text-sm">
            Live monitor: {dataset.replay.note} The real test fraud rate is {formatPercent(dataset.replay.true_test_fraud_rate, 2)}.
          </p>
        )}
      </div>
    </Panel>
  )
}
