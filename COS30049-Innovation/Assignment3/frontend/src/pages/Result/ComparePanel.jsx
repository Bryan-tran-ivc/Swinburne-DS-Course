import { useEffect, useRef, useState } from 'react'
import { http } from '../../api/client.js'
import Button from '../../components/Button.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import ModelComparison from '../../components/ModelComparison.jsx'
import Panel from '../../components/Panel.jsx'
import Skeleton from '../../components/Skeleton.jsx'
import { useDelayedFlag } from '../../hooks/useDelayedFlag.js'

/**
 * @param {object} props
 * @param {object} props.prediction - the saved Prediction
 * @param {string} props.setupLink - open the form with the same portfolio, model and base sample
 * @returns {JSX.Element}
 */
export default function ComparePanel({ prediction, setupLink }) {
  const [state, setState] = useState({ status: 'idle', data: null, error: null })
  const slow = useDelayedFlag(state.status === 'loading', 1000)
  const regionRef = useRef(null)

  // Move focus to the result when it arrives (keyboard and screen-reader users).
  useEffect(() => {
    if (state.status === 'done' && regionRef.current) regionRef.current.focus()
  }, [state.status])

  async function run() {
    setState({ status: 'loading', data: null, error: null })
    try {
      const { data } = await http.get(`/predictions/${prediction.id}/agreement`)
      setState({ status: 'done', data, error: null })
    } catch (error) {
      setState({ status: 'error', data: null, error })
    }
  }

  return (
    <Panel
      title="Compare model scores"
      subtitle="Run the same inputs through the other models in this portfolio."
      actions={
        <>
          <Button loading={state.status === 'loading'} onClick={run}>
            {state.status === 'done' ? 'Run comparison again' : 'Compare all models'}
          </Button>
          <Button variant="ghost" to={setupLink}>Open scoring setup</Button>
        </>
      }
    >
      {state.status === 'loading' && (
        <div className="stack" aria-busy="true" aria-label="Scoring with every model">
          <Skeleton height="12rem" />
          {slow && (
            <p className="muted text-sm" role="status">
              Still working. The first comparison for a dataset loads all of its models and can take several seconds.
            </p>
          )}
        </div>
      )}
      {state.status === 'error' && <ErrorState error={state.error} onRetry={run} title="The comparison could not be made" />}
      {state.status === 'done' && (
        <div ref={regionRef} tabIndex={-1} className="focus-region" aria-label="Comparison of all models">
          <ModelComparison results={state.data.results} />
        </div>
      )}
    </Panel>
  )
}
