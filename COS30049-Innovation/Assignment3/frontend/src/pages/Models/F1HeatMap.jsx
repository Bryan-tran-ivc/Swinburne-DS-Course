import HeatMap from '../../components/charts/HeatMap.jsx'
import Panel from '../../components/Panel.jsx'

export default function F1HeatMap({ dataset }) {
  const models = dataset.models
  return <Panel title="F1 by evaluation split" subtitle={dataset.name}>
    <HeatMap x={['Validation', 'Held-out test']} y={models.map(m => m.name)}
      z={models.map(m => [m.validation?.f1 ?? null, m.test?.f1 ?? null])}
      xTitle="Evaluation split" yTitle="Model" valueTitle="F1" zmin={0} zmax={1}
      height={160 + models.length * 42} fileName={dataset.key + '-f1'}
      ariaLabel={'Validation and test F1 for models trained on ' + dataset.name} />
    <details><summary>Read F1 values</summary><ul>{models.map(m => <li key={m.key}>{m.name} · Validation {m.validation?.f1?.toFixed(3) ?? 'unavailable'} · Test {m.test?.f1?.toFixed(3) ?? 'unavailable'}</li>)}</ul></details>
  </Panel>
}
