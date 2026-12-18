/**
 * ThresholdControl.jsx - choose a threshold with a slider AND a number box.
 *
 * Why the slider moves over curve points and not over the number line: model scores are
 * very skewed (most probabilities sit near 0), so an even slider would spend nearly all
 * of its travel on thresholds where nothing changes. The server's curve lists at most 200
 * thresholds where something does, so the slider is an index into that list: every step
 * is a meaningful change.
 *
 * The number box accepts any value inside the score range, typed freely. It is applied on
 * Enter or when the box loses focus, so half-typed numbers never send a request, and a
 * bad value is explained next to the box.
 */
import { useId, useMemo, useState } from 'react'
import Button from '../../components/Button.jsx'
import NumberField from '../../components/NumberField.jsx'
import { parseNumber } from '../../lib/validation.js'
import { formatScore } from '../../lib/format.js'
import { nearestIndex, thresholdText } from './thresholdMath.js'

/**
 * @param {object} props
 * @param {number[]} props.points - ascending thresholds of the curve (slider steps)
 * @param {{min: number, max: number}} props.scoreRange - lowest and highest validation score
 * @param {number} props.value - the current threshold
 * @param {number} props.defaultThreshold - the model's own threshold
 * @param {boolean} props.isDefault - the current threshold is the model's own
 * @param {(threshold: number|null) => void} props.onChange - new threshold, or null for "back to the model's threshold"
 * @returns {JSX.Element}
 */
export default function ThresholdControl({ points, scoreRange, value, defaultThreshold, isDefault, onChange, scoreKind }) {
  const sliderId = useId()
  const [draft, setDraft] = useState(null) // text being typed, or null when the box shows the threshold
  const [error, setError] = useState(null)
  // Quantile sampling can omit the recommendation or the highest observed score.
  const steps = useMemo(
    () => [...new Set([...points, defaultThreshold, scoreRange.min, scoreRange.max])].sort((a, b) => a - b),
    [points, defaultThreshold, scoreRange.min, scoreRange.max],
  )
  const index = nearestIndex(steps, value)
  const scale = scoreKind === 'probability' ? 100 : 1
  const unit = scoreKind === 'probability' ? '%' : ''
  const minimum = Number((scoreRange.min * scale).toPrecision(12))
  const maximum = Number((scoreRange.max * scale).toPrecision(12))

  /** Apply the typed text if it is a number inside the score range. */
  function commit() {
    if (draft === null) return
    const parsed = parseNumber(draft)
    if (!Number.isFinite(parsed)) {
      setError('Enter a number.')
      return
    }
    if (parsed < minimum || parsed > maximum) {
      setError(`Enter a value from ${minimum}${unit} to ${maximum}${unit}.`)
      return
    }
    setError(null)
    setDraft(null)
    onChange(parsed === minimum ? scoreRange.min : parsed === maximum ? scoreRange.max : parsed / scale)
  }

  return (
    <div className="threshold-control">
      <div className="threshold-control__slider field">
        <label htmlFor={sliderId} className="field__label">
          Preview cutoff · {formatScore(value, scoreKind)}
        </label>
        <input
          id={sliderId}
          className="range-input"
          type="range"
          min={0}
          max={steps.length - 1}
          step={1}
          value={index}
          onChange={(event) => {
            setDraft(null)
            setError(null)
            onChange(steps[Number(event.target.value)])
          }}
          aria-valuetext={`Cutoff ${formatScore(value, scoreKind)}`}
          aria-describedby={`${sliderId}-help`}
        />
        <p id={`${sliderId}-help`} className="field__help">
          Move left to review more payments. Move right to review fewer, which can leave more fraud unflagged.
        </p>
      </div>
      <div
        className="threshold-control__number"
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault()
            commit()
          }
        }}
      >
        <NumberField
          label={unit ? 'Exact cutoff (%)' : 'Exact cutoff'}
          value={draft ?? thresholdText(value * scale)}
          onChange={(text) => {
            setDraft(text)
            setError(null)
          }}
          onBlur={commit}
          error={error}
          help={`Range ${minimum}${unit} to ${maximum}${unit}. Press Enter to apply.`}
        />
      </div>
      <div className="threshold-control__reset">
        <Button
          icon="refresh"
          disabled={isDefault && draft === null}
          onClick={() => {
            setDraft(null)
            setError(null)
            onChange(null)
          }}
        >
          Use recommended cutoff
        </Button>
      </div>
    </div>
  )
}
