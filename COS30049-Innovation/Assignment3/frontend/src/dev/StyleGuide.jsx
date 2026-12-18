/**
 * StyleGuide.jsx - DEVELOPMENT-ONLY page (/styleguide) that shows every shared
 * component, the schema-driven form and every chart with fixture data.
 *
 * It is registered in App.jsx only when `import.meta.env.DEV` is true, so it and
 * src/dev/fixtures.js never reach the production build. Use it to check a component's
 * look and keyboard behaviour in isolation, and to see how each one is called.
 */
import { useState } from 'react'
import BarChart from '../components/charts/BarChart.jsx'
import HeatMap from '../components/charts/HeatMap.jsx'
import Histogram from '../components/charts/Histogram.jsx'
import LineChart from '../components/charts/LineChart.jsx'
import ScatterChart from '../components/charts/ScatterChart.jsx'
import { getXRange } from '../components/charts/chartTheme.js'
import Button from '../components/Button.jsx'
import DataTable from '../components/DataTable.jsx'
import Drawer from '../components/Drawer.jsx'
import DynamicForm from '../components/DynamicForm.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorState from '../components/ErrorState.jsx'
import ErrorSummary from '../components/ErrorSummary.jsx'
import FileDrop from '../components/FileDrop.jsx'
import KpiCard from '../components/KpiCard.jsx'
import Modal from '../components/Modal.jsx'
import NumberField from '../components/NumberField.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Pagination from '../components/Pagination.jsx'
import Panel from '../components/Panel.jsx'
import RiskBadge from '../components/RiskBadge.jsx'
import ScoreGauge from '../components/ScoreGauge.jsx'
import Select from '../components/Select.jsx'
import Skeleton from '../components/Skeleton.jsx'
import Spinner from '../components/Spinner.jsx'
import Tabs from '../components/Tabs.jsx'
import TextField from '../components/TextField.jsx'
import { useToast } from '../components/Toast.jsx'
import { formatDateTime, formatScore } from '../lib/format.js'
import {
  fixtureCompare,
  fixtureF1Matrix,
  fixtureLiveScores,
  fixtureOverview,
  fixturePrediction,
  fixtureQueueRows,
  fixtureSchemaFields,
  fixtureServerFieldErrors,
  fixtureThresholds,
} from './fixtures.js'

/** Colour tokens to display as swatches. */
const SWATCHES = [
  ['--color-ink', 'ink / primary button'],
  ['--color-strip', 'utility strip'],
  ['--color-bg', 'page background'],
  ['--color-panel', 'panel'],
  ['--color-risk-high', 'risk high'],
  ['--color-risk-medium', 'risk medium'],
  ['--color-risk-low', 'risk low'],
  ['--chart-1', 'chart 1'],
  ['--chart-2', 'chart 2'],
  ['--chart-3', 'chart 3'],
  ['--chart-4', 'chart 4'],
  ['--chart-5', 'chart 5'],
]

/** Table columns for the queue-like example. */
const QUEUE_COLUMNS = [
  { key: 'id', header: 'ID', sortable: true, align: 'right' },
  { key: 'entity_id', header: 'Entity', sortable: true },
  { key: 'risk_level', header: 'Risk', render: (row) => <RiskBadge level={row.risk_level} />, sortable: true, sortValue: (row) => ['low', 'medium', 'high'].indexOf(row.risk_level) },
  { key: 'score', header: 'Score', sortable: true, align: 'right', render: (row) => formatScore(row.score) },
  { key: 'created_at', header: 'Created', render: (row) => formatDateTime(row.created_at) },
]

/**
 * @returns {JSX.Element}
 */
export default function StyleGuide() {
  const toast = useToast()
  const [modalOpen, setModalOpen] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [tab, setTab] = useState('one')
  const [text, setText] = useState('')
  const [num, setNum] = useState('12')
  const [pick, setPick] = useState('')
  const [file, setFile] = useState(null)
  const [page, setPage] = useState(2)
  const [serverErrors, setServerErrors] = useState([])
  const [submitted, setSubmitted] = useState(null)
  const [zoom, setZoom] = useState('none')
  const [clicked, setClicked] = useState('nothing yet')
  const [btnLoading, setBtnLoading] = useState(false)

  const overview = fixtureOverview
  const byRisk = ['low', 'medium', 'high']

  return (
    <div className="page">
      <PageHeader title="Style guide" description="Development only. Every shared component and chart, with fixture data." />

      <div className="stack">
        <Panel title="Colour tokens" subtitle="Red = High risk only. Amber = Medium. Blue-grey = Low (never green).">
          <div className="sg-row">
            {SWATCHES.map(([name, label]) => (
              <div className="sg-swatch" key={name}>
                <div className="sg-swatch__chip" style={{ background: `var(${name})` }} />
                <p className="sg-swatch__name">{label}</p>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Buttons, risk badges, KPI cards">
          <div className="stack">
            <div className="sg-row">
              <Button variant="primary">Primary</Button>
              <Button>Secondary</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="danger" icon="close">Delete</Button>
              <Button variant="primary" disabled>Disabled</Button>
              <Button
                variant="primary"
                loading={btnLoading}
                onClick={() => {
                  setBtnLoading(true)
                  window.setTimeout(() => setBtnLoading(false), 1500)
                }}
              >
                Loading demo
              </Button>
              <Button variant="secondary" size="sm" to="/">Link button (small)</Button>
            </div>
            <div className="sg-row">
              {byRisk.map((level) => (
                <RiskBadge key={level} level={level} />
              ))}
              <RiskBadge level="high" size="lg" />
            </div>
            <div className="grid-kpi">
              <KpiCard label="Payments scored" value={overview.kpis.scored} hint="all time" />
              <KpiCard label="Flagged" value={overview.kpis.flagged} hint="to review" />
              <KpiCard label="Loading card" loading />
            </div>
          </div>
        </Panel>

        <Panel title="Score gauge" subtitle="Same component for probability, distance and anomaly scores (drawn in units of score_ratio).">
          <div className="layout-3">
            <div>
              <h3 className="text-sm">Probability, high</h3>
              <ScoreGauge score={0.91} threshold={0.5824} highThreshold={0.7912} scoreRatio={1.56} />
            </div>
            <div>
              <h3 className="text-sm">Distance, medium</h3>
              <ScoreGauge score={51.2} threshold={42.8} highThreshold={70} scoreKind="distance" />
            </div>
            <div>
              <h3 className="text-sm">Anomaly, low</h3>
              <ScoreGauge score={0.41} threshold={0.55} highThreshold={0.7} scoreKind="anomaly" />
            </div>
          </div>
        </Panel>

        <Panel title="Form controls">
          <div className="form-grid">
            <TextField label="Text field" value={text} onChange={setText} help="Helper text under the field." />
            <NumberField label="Number field" value={num} onChange={setNum} unit="UGX" help="Raw text is kept until you submit." />
            <Select label="Select" value={pick} onChange={setPick} options={['One', 'Two', { value: 'three', label: 'Three (value "three")' }]} placeholder="Choose..." />
            <TextField label="With error" value="bad" onChange={() => {}} error="This value is not allowed." />
            <NumberField label="With warning" value="99999999" onChange={() => {}} warning="Above the training range. The score may be less reliable." />
            <TextField label="Note (multiline)" value={text} onChange={setText} multiline maxLength={500} />
          </div>
          <div style={{ marginTop: '1rem' }}>
            <FileDrop label="CSV file (FileDrop)" file={file} onFile={setFile} maxBytes={2 * 1024 * 1024} help="CSV, at most 2 MB." />
          </div>
        </Panel>

        <Panel title="Error summary" subtitle="Each message links to its field.">
          <ErrorSummary
            errors={[
              { field: 'amount', id: 'field-amount', message: 'Enter an amount above 0.' },
              { field: 'general', message: 'A general message with no field.' },
            ]}
            focusToken={0}
          />
        </Panel>

        <Panel
          title="DynamicForm"
          subtitle="Rendered from fixture schema fields. History and advanced groups start collapsed."
          actions={
            <Button size="sm" onClick={() => setServerErrors([...fixtureServerFieldErrors])}>
              Simulate server 422
            </Button>
          }
        >
          <DynamicForm
            fields={fixtureSchemaFields}
            serverErrors={serverErrors}
            onSubmit={(result) => {
              setSubmitted(result)
              toast.success('Form is valid. Payload shown below.')
            }}
          />
          {submitted && (
            <pre className="text-sm" style={{ overflowX: 'auto' }}>
              {JSON.stringify({ fields: submitted.fields, changed: submitted.changed }, null, 2)}
            </pre>
          )}
        </Panel>

        <Panel title="DataTable and Pagination">
          <DataTable
            caption="Example review queue"
            columns={QUEUE_COLUMNS}
            rows={fixtureQueueRows}
            onRowClick={(row) => toast.info(`Row ${row.id} activated`)}
          />
          <Pagination page={page} pageSize={25} total={132} onPageChange={setPage} />
          <h3 className="text-sm" style={{ marginTop: '1rem' }}>Loading and empty</h3>
          <DataTable caption="Loading example" columns={QUEUE_COLUMNS} rows={[]} loading />
          <DataTable caption="Empty example" columns={QUEUE_COLUMNS} rows={[]} emptyTitle="No payments match" emptyMessage="Try removing a filter." />
        </Panel>

        <Panel title="Tabs, modal, drawer, toasts">
          <Tabs
            label="Example tabs"
            value={tab}
            onChange={setTab}
            tabs={[
              { id: 'one', label: 'First' },
              { id: 'two', label: 'Second' },
              { id: 'three', label: 'Third' },
            ]}
          >
            <p>Content of the {tab} tab. Use the arrow keys to move between tabs.</p>
          </Tabs>
          <div className="sg-row" style={{ marginTop: '1rem' }}>
            <Button onClick={() => setModalOpen(true)}>Open modal</Button>
            <Button onClick={() => setDrawerOpen(true)}>Open drawer</Button>
            <Button onClick={() => toast.info('Information message')}>Info toast</Button>
            <Button onClick={() => toast.success('Saved')}>Success toast</Button>
            <Button onClick={() => toast.error('Something failed')}>Error toast</Button>
          </div>
          <Modal
            open={modalOpen}
            onClose={() => setModalOpen(false)}
            title="Example modal"
            footer={
              <>
                <Button variant="ghost" onClick={() => setModalOpen(false)}>Cancel</Button>
                <Button variant="primary" onClick={() => setModalOpen(false)}>Confirm</Button>
              </>
            }
          >
            <p>Focus is trapped here. Press Escape to close.</p>
            <TextField label="A field to focus" value={text} onChange={setText} />
          </Modal>
          <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="Example drawer">
            <p>A detail panel that slides in from the right.</p>
            <RiskBadge level={fixturePrediction.risk_level} />
          </Drawer>
        </Panel>

        <Panel title="Loading, empty and error states">
          <div className="layout-3">
            <div className="stack">
              <Spinner label="Loading data" showLabel />
              <Skeleton height="1.5rem" />
              <Skeleton height="1.5rem" width="70%" />
            </div>
            <EmptyState title="No payments scored yet" message="Score a payment to see it here." action={<Button variant="primary" to="/check">Check a payment</Button>} />
            <ErrorState error={{ message: 'Cannot reach the FraudLens server. Check that the back end is running.', code: 'network_error', status: 0 }} onRetry={() => toast.info('Retry pressed')} />
          </div>
        </Panel>

        <Panel title="Charts" subtitle={`Last zoom: ${zoom}. Last click: ${clicked}.`}>
          <div className="stack">
            <div className="layout-2">
              <div>
                <h3 className="text-sm">LineChart (drag to zoom, double-click to reset)</h3>
                <LineChart
                  ariaLabel="Payments scored and flagged per minute"
                  xType="date"
                  xTitle="Time"
                  yTitle="Payments"
                  yUnit="per minute"
                  series={[
                    { name: 'Scored', x: overview.timeseries.map((p) => p.t), y: overview.timeseries.map((p) => p.scored) },
                    { name: 'Flagged', x: overview.timeseries.map((p) => p.t), y: overview.timeseries.map((p) => p.flagged), dash: 'dash', markers: true },
                  ]}
                  onRelayout={(update) => {
                    const range = getXRange(update)
                    if (range !== undefined) setZoom(range ? `${range.from} to ${range.to}` : 'reset')
                  }}
                />
              </div>
              <div>
                <h3 className="text-sm">BarChart (click a bar)</h3>
                <BarChart
                  ariaLabel="Scored and flagged payments by product category"
                  xTitle="Product category"
                  yTitle="Payments"
                  series={[
                    { name: 'Scored', x: overview.by_category.items.map((i) => i.value), y: overview.by_category.items.map((i) => i.scored) },
                    { name: 'Flagged', x: overview.by_category.items.map((i) => i.value), y: overview.by_category.items.map((i) => i.flagged) },
                  ]}
                  onPointClick={(point) => setClicked(`bar ${point.x} (${point.seriesName})`)}
                />
              </div>
            </div>

            <div className="layout-2">
              <div>
                <h3 className="text-sm">ScatterChart (risk by colour and shape; click a point)</h3>
                <ScatterChart
                  ariaLabel="Payment amount against score ratio, coloured by risk level"
                  xTitle="Amount"
                  xUnit="UGX"
                  yTitle="Score ratio"
                  yUnit="score / threshold"
                  xLog
                  horizontalLines={[{ value: 1, label: 'Alert threshold' }]}
                  series={byRisk.map((level) => {
                    const points = overview.scatter.filter((p) => p.risk_level === level)
                    return {
                      name: `${level[0].toUpperCase()}${level.slice(1)} risk`,
                      riskLevel: level,
                      x: points.map((p) => p.amount),
                      y: points.map((p) => p.score_ratio),
                      customdata: points.map((p) => p.id),
                    }
                  })}
                  onPointClick={(point) => setClicked(`prediction ${point.customdata}`)}
                />
              </div>
              <div>
                <h3 className="text-sm">Histogram with threshold line</h3>
                <Histogram
                  ariaLabel="Validation score histogram for legitimate and fraud payments with the alert threshold marked"
                  xTitle="Score"
                  yTitle="Payments"
                  yLog
                  binEdges={fixtureThresholds.histogram.bin_edges}
                  series={[
                    { name: 'Legitimate', counts: fixtureThresholds.histogram.legit },
                    { name: 'Fraud', counts: fixtureThresholds.histogram.fraud, color: '#8a6d3b' },
                  ]}
                  verticalLines={[{ value: fixtureThresholds.threshold, label: 'Threshold' }]}
                />
              </div>
            </div>

            <div className="layout-2">
              <div>
                <h3 className="text-sm">HeatMap (F1 by dataset and model)</h3>
                <HeatMap
                  ariaLabel="F1 score of each model on each dataset"
                  xTitle="Model"
                  yTitle="Dataset"
                  valueTitle="F1"
                  zmin={0}
                  zmax={1}
                  x={fixtureF1Matrix.models}
                  y={fixtureF1Matrix.datasets}
                  z={fixtureF1Matrix.z}
                  onPointClick={(point) => setClicked(`cell ${point.y} / ${point.x} = ${point.z}`)}
                />
              </div>
              <div>
                <h3 className="text-sm">Line chart of live scores, and compare-all bars</h3>
                <LineChart
                  ariaLabel="Live model scores of the last twelve payments"
                  xTitle="Payment number"
                  yTitle="Score"
                  yUnit="probability"
                  height={170}
                  horizontalLines={[{ value: fixturePrediction.threshold, label: 'Threshold' }]}
                  series={[{ name: 'Score', x: fixtureLiveScores.x, y: fixtureLiveScores.y, markers: true }]}
                />
                <BarChart
                  ariaLabel="Score ratio of each model for one payment"
                  orientation="h"
                  height={170}
                  xTitle="Score ratio"
                  xUnit="score / threshold"
                  yTitle="Model"
                  showValues
                  series={[
                    {
                      name: 'Score ratio',
                      y: fixtureCompare.results.map((r) => r.model.name),
                      x: fixtureCompare.results.map((r) => r.score_ratio),
                    },
                  ]}
                  verticalLines={[{ value: 1, label: 'Threshold' }]}
                />
              </div>
            </div>
          </div>
        </Panel>
      </div>
    </div>
  )
}
