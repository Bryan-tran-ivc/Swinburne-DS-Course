/**
 * ThresholdsPage.jsx - "Threshold explorer" (route /thresholds): what
 * would happen if the review threshold moved, measured on validation data only.
 *
 * The page chooses the dataset and model (URL first, then the choice remembered by the
 * other pages) and keeps them in the URL, so a link opens the same view. The explorer
 * below is created with `key={dataset/model}`: a new model starts at its own threshold and
 * fetches its own curve, and nothing from the previous model can linger.
 */
import { useSearchParams } from 'react-router-dom'
import DatasetSelect from '../../components/DatasetSelect.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import ModelPicker from '../../components/ModelPicker.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useDatasetChoice } from '../../hooks/useDatasetChoice.js'
import ThresholdExplorer from './ThresholdExplorer.jsx'
import './thresholds.css'

/**
 * @returns {JSX.Element}
 */
export default function ThresholdsPage() {
  const [params, setParams] = useSearchParams()
  const { catalog, datasets, dataset, modelKey } = useDatasetChoice({
    dataset: params.get('dataset'),
    model: params.get('model'),
    withModel: true,
  })

  /** Write the choice into the URL (replace, so the back button skips drop-down changes). */
  function updateUrl(next) {
    if (params.get('view') === 'capacity') next.view = 'capacity'
    setParams(next, { replace: true })
  }

  return (
    <div className="page">
      <PageHeader
        title="Threshold explorer"
        description="Test a cutoff on validation data. Saved results and the live scoring threshold stay fixed."
      />
      {catalog.error && <ErrorState error={catalog.error} onRetry={catalog.reload} title="The portfolios could not be loaded" />}
      {datasets?.length === 0 && <EmptyState title="No portfolios available" message="A model with validation data is needed to preview a cutoff." />}
      {catalog.loading && (
        <div className="stack" aria-busy="true" aria-label="Loading portfolios">
          <Skeleton height="8rem" />
          <Skeleton height="14rem" />
        </div>
      )}
      {dataset && modelKey && (
        <div className="stack">
          <Panel className="threshold-scope" title="Portfolio and model">
            <div className="layout-2">
              <DatasetSelect datasets={datasets} value={dataset.key} onChange={(key) => updateUrl({ dataset: key })} />
              <ModelPicker dataset={dataset} value={modelKey} onChange={(model) => updateUrl({ dataset: dataset.key, model })} />
            </div>
          </Panel>
          <ThresholdExplorer key={`${dataset.key}/${modelKey}`} datasetKey={dataset.key} modelKey={modelKey}
            showCapacity={params.get('view') === 'capacity'} />
        </div>
      )}
    </div>
  )
}
