/**
 * DatasetPicker.jsx - choose one portfolio (dataset), shown as radio cards grouped by
 * product line: cards, online and mobile payments, banking.
 *
 * Why radio cards and not a drop-down: each choice needs a name, a one-line
 * description and its fraud rate, which a native <select> cannot show. Native radio
 * inputs keep the keyboard behaviour for free (arrow keys move, Space selects).
 * Datasets are never mixed, so exactly one is always selected.
 */
import { useId } from 'react'
import { PORTFOLIOS, groupDatasets } from '../lib/datasetInfo.js'
import { formatPercent } from '../lib/format.js'
import './DatasetPicker.css'

/**
 * One radio card.
 * @param {object} props
 * @param {object} props.dataset - catalog entry
 * @param {boolean} props.checked
 * @param {string} props.name - radio group name
 * @param {(key: string) => void} props.onChange
 * @returns {JSX.Element}
 */
function DatasetCard({ dataset, checked, name, onChange }) {
  const id = `${name}-${dataset.key}`
  const portfolio = PORTFOLIOS[dataset.key]
  const provider = portfolio?.exampleProvider
  return (
    <label className="dataset-card">
      <input
        type="radio" name={name} value={dataset.key} checked={checked} onChange={() => onChange(dataset.key)}
        aria-labelledby={`${id}-name`}
        aria-describedby={provider ? `${id}-details ${id}-provider` : `${id}-details`}
      />
      <span className="dataset-card__copy">
        <span className="dataset-card__name" id={`${id}-name`}>{dataset.name}</span>
        <span className="dataset-card__details" id={`${id}-details`}>
          {portfolio?.description && <span>{portfolio.description}</span>}
          <span className="dataset-card__meta">
            Historic fraud rate {formatPercent(dataset.facts?.test_fraud_rate, 2)}
            {dataset.input_mode === 'sample' ? ' · stored cases only' : ''}
          </span>
        </span>
      </span>
      {provider && (
        <span className="dataset-card__provider" id={`${id}-provider`}>
          <img src={`${import.meta.env.BASE_URL}portfolio-providers/${provider.logo}`} width="32" height="32" alt="" />
          <span className="dataset-card__provider-text">
            <span>Example provider</span>
            <strong>{provider.name}</strong>
          </span>
        </span>
      )}
    </label>
  )
}

/**
 * @param {object} props
 * @param {object[]} props.datasets - `datasets` array of the catalog
 * @param {string} props.value - key of the selected dataset
 * @param {(key: string) => void} props.onChange - called with the new dataset key
 * @param {string} [props.legend='Portfolio'] - accessible group name
 * @returns {JSX.Element}
 */
export default function DatasetPicker({ datasets, value, onChange, legend = 'Portfolio' }) {
  const name = useId()
  const groups = groupDatasets(datasets)
  return (
    <fieldset className="dataset-picker">
      <legend className="dataset-picker__legend">{legend}</legend>
      {groups.map(
        (group) => (
          <div key={group.id} className="dataset-picker__group">
            <h3 className="dataset-picker__title">{group.title}</h3>
            <div className="dataset-picker__list">
              {group.items.map((dataset) => (
                <DatasetCard key={dataset.key} dataset={dataset} checked={dataset.key === value} name={name} onChange={onChange} />
              ))}
            </div>
          </div>
        ),
      )}
    </fieldset>
  )
}
