import Button from '../../components/Button.jsx'
import MetricRange from '../../components/design/MetricRange.jsx'
import Panel from '../../components/Panel.jsx'
import { ScoreSpread } from '../Check/ModelInsights.jsx'

export default function PortfolioBenchmarks({ dataset }) {
  const finalModel = dataset.models.find(model => model.key === dataset.final_model)
  const rows = dataset.models.filter(model => model.family !== 'regression').map(model => ({
    label: model.name,
    first: model.metrics?.test?.precision,
    second: model.metrics?.test?.recall,
  }))
  return <div className="layout-2 overview-pair">
    <Panel title="Precision and recall by model"
      subtitle={`Held-out test data for ${dataset.name}. Precision measures how often flags were correct. Recall measures how much known fraud was flagged.`}
      actions={<Button size="sm" to={`/models?dataset=${dataset.key}`}>Model details</Button>}>
      {rows.length ? <MetricRange rows={rows} firstLabel="Precision" secondLabel="Recall" /> : <p>No classification metrics were recorded.</p>}
    </Panel>
    {finalModel && <ScoreSpread key={dataset.key} datasetKey={dataset.key} model={finalModel} />}
  </div>
}
