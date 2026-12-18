/**
 * DatasetSelect.jsx - a compact drop-down to choose one portfolio (dataset), grouped by
 * product line.
 *
 * Why a second dataset chooser next to DatasetPicker: the card picker is the right size
 * for the Check page, where the choice is the first step. The Overview, Monitor, Queue and
 * Threshold pages have the dataset as a small filter among other controls, so they need
 * something that fits in one row. Exactly one dataset is always selected, so results are
 * never mixed.
 */
import { useId } from 'react'
import Field from './Field.jsx'
import { DATASET_DESCRIPTIONS, groupDatasets } from '../lib/datasetInfo.js'

/**
 * @param {object} props
 * @param {object[]} props.datasets - `datasets` array of the catalog
 * @param {string} props.value - key of the selected dataset
 * @param {(key: string) => void} props.onChange - called with the new dataset key
 * @param {string} [props.label='Portfolio']
 * @param {boolean} [props.showHelp=true] - show the one-line description of the chosen dataset
 * @param {boolean} [props.disabled]
 * @returns {JSX.Element}
 */
export default function DatasetSelect({ datasets, value, onChange, label = 'Portfolio', showHelp = true, disabled }) {
  const id = useId()
  const groups = groupDatasets(datasets)
  const help = showHelp ? DATASET_DESCRIPTIONS[value] : undefined
  return (
    <Field id={id} label={label} help={help}>
      <select
        id={id}
        className="control control--select"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        aria-describedby={help ? `${id}-help` : undefined}
      >
        {groups.map((group) => (
          <optgroup key={group.id} label={group.title}>
            {group.items.map((dataset) => (
              <option key={dataset.key} value={dataset.key}>
                {dataset.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </Field>
  )
}
