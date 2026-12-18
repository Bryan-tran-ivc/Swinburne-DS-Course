/**
 * Score an unchanged stored payment directly. Portfolios with editable fields can
 * also open the full form. IEEE-CIS always uses the saved sample inputs.
 */
import Button from '../../components/Button.jsx'

/**
 * @param {object} props
 * @param {'save'|'compare'|null} props.busy - which action is running
 * @param {boolean} props.slow - true when a request has taken more than about a second
 * @param {(mode: 'save'|'compare') => void} props.onRun - start an action (sends no fields: the sample is the payment)
 * @param {() => void} [props.onEdit] - edit the sample when the portfolio accepts input fields
 * @returns {JSX.Element}
 */
export default function SampleOnlyForm({ busy, slow, onRun, onEdit }) {
  return (
    <form
      className="dynamic-form"
      onSubmit={(event) => {
        event.preventDefault()
        onRun('save')
      }}
    >
      <div className="form-actions">
        <Button type="submit" variant="primary" icon="check_payment" loading={busy === 'save'} disabled={busy === 'compare'}>
          Check payment
        </Button>
        {onEdit && <Button disabled={Boolean(busy)} onClick={onEdit}>Edit sample details</Button>}
        <Button variant="ghost" loading={busy === 'compare'} disabled={busy === 'save'} onClick={() => onRun('compare')}>
          Compare all models
        </Button>
        {slow && (
          <p className="form-actions__note text-sm muted" role="status">
            Loading the portfolio’s models. Your check will continue automatically.
          </p>
        )}
      </div>
    </form>
  )
}
