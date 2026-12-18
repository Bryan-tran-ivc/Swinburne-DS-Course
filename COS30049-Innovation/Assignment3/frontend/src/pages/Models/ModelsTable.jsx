/**
 * ModelsTable.jsx - every model of the chosen dataset with its threshold and TEST
 * metrics, sortable by any numeric column, plus the expected-amount regressor in its own
 * summary (it uses regression metrics).
 *
 * Test metrics are shown because they were measured on payments the models never saw
 * while being tuned. Where Assignment 2 logged nothing the cell shows a dash with a
 * tooltip and a screen-reader text saying so.
 */
import DataTable from '../../components/DataTable.jsx'
import Panel from '../../components/Panel.jsx'
import { FAMILY_LABELS } from '../../lib/datasetInfo.js'
import { formatMoney, formatNumber, formatScore } from '../../lib/format.js'

/**
 * A number, or a dash that explains itself when the value is missing.
 * @param {number|null|undefined} value
 * @param {(n: number) => string} format
 * @returns {JSX.Element|string}
 */
function metricCell(value, format) {
  if (value === null || value === undefined) {
    return (
      <span title="not logged in Assignment 2">
        —<span className="visually-hidden"> not logged in Assignment 2</span>
      </span>
    )
  }
  return format(value)
}

const fixed3 = (n) => n.toFixed(3)

/**
 * Column for one test metric.
 * @param {string} key - metric key in `model.test`
 * @param {string} header
 * @returns {object} DataTable column
 */
function metricColumn(key, header) {
  const valueOf = (m) => (m.test ? (m.test[key] ?? null) : null)
  return { key, header, align: 'right', sortable: true, sortValue: valueOf, render: (m) => metricCell(valueOf(m), fixed3) }
}

const MODEL_COLUMNS = [
  {
    key: 'name',
    header: 'Model',
    sortable: true,
    sortValue: (m) => m.name,
    render: (m) => (
      <>
        {m.name}
        {m.description && <span className="table-sub">{m.description}</span>}
      </>
    ),
  },
  { key: 'family', header: 'Family', sortable: true, sortValue: (m) => m.family, render: (m) => FAMILY_LABELS[m.family] || m.family },
  { key: 'learningType', header: 'Learning', sortable: true, sortValue: (m) => m.learningType },
  {
    key: 'threshold',
    header: 'Alert threshold',
    align: 'right',
    sortable: true,
    sortValue: (m) => m.threshold,
    render: (m) => metricCell(m.threshold, (value) => formatScore(value, m.scoreKind)),
  },
  metricColumn('precision', 'Precision'),
  metricColumn('recall', 'Recall'),
  metricColumn('f1', 'F1'),
  metricColumn('pr_auc', 'PR-AUC'),
  {
    key: 'isFinal',
    header: 'Final model',
    sortable: true,
    sortValue: (m) => (m.isFinal ? 0 : 1),
    render: (m) => (m.isFinal ? <span className="final-tag">Final</span> : ''),
  },
]

/**
 * @param {object} props
 * @param {object} props.dataset - normalised dataset (see modelsData.js)
 * @returns {JSX.Element}
 */
export default function ModelsTable({ dataset }) {
  return (
    <Panel title={`Models for ${dataset.name}`} subtitle="Choose a column heading to sort the test results. F1 balances precision and recall. PR-AUC measures that trade-off across thresholds.">
      <div className="stack">
        <DataTable
          caption={`Models and test metrics for ${dataset.name}`}
          columns={MODEL_COLUMNS}
          rows={dataset.models}
          rowKey="key"
          emptyTitle="No models"
          emptyMessage="This dataset has no models in the catalog."
        />
        {dataset.regressor && (
          <section aria-labelledby="regressor-title">
            <h3 id="regressor-title" className="panel__title regressor-title">
              Expected-amount regressor
            </h3>
            <p className="muted text-sm">
              {dataset.regressor.description} It predicts a money amount, not a risk score, so it has no threshold and is not offered
              for scoring.
            </p>
            <dl className="facts-list regressor-metrics" aria-label="Held-out test metrics">
              <div><dt>Model</dt><dd>{dataset.regressor.name}</dd></div>
              <div><dt>Mean absolute error</dt><dd>{metricCell(dataset.regressor.test?.mae_amount, n => formatMoney(n, dataset.regressor.test.currency))}</dd></div>
              <div><dt>Median absolute error</dt><dd>{metricCell(dataset.regressor.test?.median_ae_amount, n => formatMoney(n, dataset.regressor.test.currency))}</dd></div>
              <div><dt>R² (log amount)</dt><dd>{metricCell(dataset.regressor.test?.r2_log, fixed3)}</dd></div>
              <div><dt>Rows with history</dt><dd>{metricCell(dataset.regressor.test?.with_history, n => `${formatNumber(n * 100, 1)}%`)}</dd></div>
            </dl>
          </section>
        )}
      </div>
    </Panel>
  )
}
