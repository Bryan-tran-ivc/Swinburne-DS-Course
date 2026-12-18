/**
 * ModelPicker.jsx - drop-down of the models of ONE dataset, grouped by family, with
 * the final model first in its group and marked "(final model)".
 *
 * The expected-amount regressor is never offered because it predicts a money amount,
 * not a risk score (see scoringModels in lib/datasetInfo.js). Under the drop-down the
 * chosen model's one-line description is shown, so the choice is explained.
 */
import { useId } from 'react'
import Field from './Field.jsx'
import { modelsByFamily, scoringModels } from '../lib/datasetInfo.js'
import { formatScore } from '../lib/format.js'

/**
 * @param {object} props
 * @param {object} props.dataset - catalog entry whose models are offered
 * @param {string} props.value - key of the selected model
 * @param {(key: string) => void} props.onChange
 * @param {boolean} [props.disabled]
 * @returns {JSX.Element}
 */
export default function ModelPicker({ dataset, value, onChange, disabled }) {
  const id = useId()
  const selected = scoringModels(dataset).find((m) => m.key === value)
  const help = selected
    ? `${selected.description} Alert threshold ${formatScore(selected.threshold, selected.score_kind)} (${selected.score_kind} score).`
    : undefined
  return (
    <Field id={id} label="Model" help={help}>
      <select
        id={id}
        className="control control--select"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        aria-describedby={help ? `${id}-help` : undefined}
      >
        {modelsByFamily(dataset).map((group) => (
          <optgroup key={group.family} label={group.label}>
            {group.models.map((model) => (
              <option key={model.key} value={model.key}>
                {model.name}
                {model.is_final ? ' (final model)' : ''}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </Field>
  )
}
