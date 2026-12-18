/**
 * SampleBanner.jsx - the notice shown while a sample payment is the base of the form.
 *
 * It must be obvious that a sample is loaded because it changes what is sent: the
 * server starts from the sample's stored values and only the changed fields are
 * sent. "Clear" returns to a normal form.
 */
import Button from '../../components/Button.jsx'
import Icon from '../../components/Icon.jsx'

/** Words for the known outcome of a sample. */
const OUTCOME_WORDS = { fraud: 'fraud', legit: 'legitimate' }

/**
 * @param {object} props
 * @param {number} props.sampleId
 * @param {string|null} [props.actualLabel] - 'fraud' | 'legit' | null
 * @param {import('react').Ref} props.headingRef - focus target after selecting a sample
 * @param {boolean} props.busy - prevent sample changes while submitting
 * @param {() => void} props.onClear - drop the sample and reset the form
 * @param {() => void} [props.onChange] - open the sample list again
 * @returns {JSX.Element}
 */
export default function SampleBanner({ sampleId, actualLabel, headingRef, busy, onClear, onChange }) {
  return (
    <div className="sample-banner">
      <span className="check-sample-start__icon"><Icon name="check_payment" size={24} /></span>
      <div className="sample-banner__text">
        <h3 ref={headingRef} tabIndex={-1}>Sample {sampleId}</h3>
        <p>{actualLabel ? `Recorded outcome for the original sample: ${OUTCOME_WORDS[actualLabel] || actualLabel}.` : 'Stored demonstration payment.'}</p>
      </div>
      <div className="sample-banner__actions">
        {onChange && (
          <Button size="sm" disabled={busy} onClick={onChange}>
            Change sample
          </Button>
        )}
        <Button size="sm" variant="ghost" disabled={busy} onClick={onClear}>
          Clear sample
        </Button>
      </div>
    </div>
  )
}
