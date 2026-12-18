import { Link, useSearchParams } from 'react-router-dom'
import { getPrediction } from '../../api/predictions.js'
import { useReportPortfolio } from '../../layout/PortfolioScope.jsx'
import { getAssistantStatus } from '../../api/assistant.js'
import AssistantPanel from '../../components/assistant/AssistantPanel.jsx'
import { useChat } from '../../components/assistant/ChatProvider.jsx'
import Button from '../../components/Button.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Select from '../../components/Select.jsx'
import RiskBadge from '../../components/RiskBadge.jsx'
import { formatScore } from '../../lib/format.js'
import { useAsync } from '../../hooks/useAsync.js'
import { useAutoRefresh } from '../../hooks/useAutoRefresh.js'
import './lens.css'

export default function LensPage() {
  const [params, setParams] = useSearchParams()
  const target = params.get('result')
  const about = /^[1-9]\d*$/.test(target) && Number.isSafeInteger(Number(target)) ? Number(target) : null
  const result = useAsync(({ signal }) => getPrediction(about, { signal }), [about], { enabled: about !== null })
  useReportPortfolio(result.data?.dataset_name, result.data?.dataset)
  const { messages, busy, failed } = useChat()
  const status = useAsync(getAssistantStatus, [])
  const model = status.data
  useAutoRefresh(status.reload, model?.status === 'loading', 4000)
  const recent = messages.map(message => message.about).filter(Number.isSafeInteger).reverse()
  const results = [...new Set([about, ...recent].filter(id => id != null))].slice(0, 8)
  const state = model?.status
  const invalidTarget = target !== null && about === null
  const available = state === 'ready' && !invalidTarget && (!about || Boolean(result.data))
  const showConversation = available || messages.length > 0 || busy || failed
  const returnToResult = result.data && '/predictions/' + about
  const scopeOptions = [
    { value: '', label: 'General questions' },
    ...results.map(id => ({ value: String(id), label: 'Payment result #' + id })),
  ]

  return <div className="page lens-page">
    <PageHeader title="Lens AI assistant" illustration="lens"
      description="Ask the FraudLens language model about a payment score, its contributing factors or the next review step." />
    <div className="lens-layout">
      <section className="lens-conversation" aria-labelledby="lens-conversation-title">
        <header className="lens-conversation__header">
          <h2 id="lens-conversation-title">Conversation</h2>
          <Select label="Questions about" value={about === null ? '' : String(about)} options={scopeOptions}
            onChange={value => setParams(value ? { result: value } : {})} />
        </header>
        {invalidTarget || result.error ? <div className="lens-recovery">
          {invalidTarget ? <p role="alert">The payment link has an invalid result number.</p> :
            <ErrorState title="This payment could not be opened" error={result.error} onRetry={result.reload} />}
          <Button onClick={() => setParams({})}>Use general questions</Button>
          <Button variant="ghost" to="/queue">Find a payment</Button>
        </div> : !showConversation && <div className="lens-availability-panel">
          <span className="lens-availability-panel__icon" aria-hidden="true"><Icon name="chat" size={25} /></span>
          <h3>{state === 'off' ? 'Lens is switched off' : state === 'failed' || status.error ? 'Lens is unavailable' :
            state === 'loading' ? 'Lens is starting' : about && result.loading ? 'Opening this payment…' : 'Checking Lens availability…'}</h3>
          {state === 'off' || state === 'failed' || status.error ? <>
            <p>{returnToResult ? 'The saved assessment includes the model score, review cutoff and recorded factors for this payment.' :
              'Open a saved payment to read its score, review cutoff and recorded factors.'}</p>
            <Button variant="primary" icon={returnToResult ? 'check_payment' : 'queue'} to={returnToResult || '/queue'}>
              {returnToResult ? 'Read saved assessment' : 'Browse saved payments'}
            </Button>
          </> : state === 'loading' && <p>The conversation opens when the language model is ready.</p>}
        </div>}
        <div hidden={!showConversation}><AssistantPanel about={about} available={available} /></div>
      </section>
      <aside className="lens-details">
        <section aria-labelledby="lens-status-title">
          <h2 id="lens-status-title">Model status</h2>
          <div id="lens-availability" role="status">
            <strong className="lens-state" data-online={state === 'ready'}>
              {state === 'ready' ? 'Online' : model || status.error ? 'Offline' : 'Checking…'}
            </strong>
          </div>
        </section>
        <section aria-labelledby="lens-context-title">
          <h2 id="lens-context-title">Payment context</h2>
          {about && result.data ? <><p className="lens-case-title">Result #{about} · {result.data.dataset_name}</p>
            <div className="lens-case-score"><strong>{formatScore(result.data.score, result.data.score_kind)}</strong><RiskBadge level={result.data.risk_level} /></div>
            <p>{result.data.model.name} · Review cutoff {formatScore(result.data.threshold, result.data.score_kind)}</p>
            {showConversation && <Link to={returnToResult}>View saved assessment</Link>}</> :
          about || invalidTarget ? <p>{result.loading ? 'Opening the saved result…' : 'Choose a saved result to use it in this conversation.'}</p> :
            <><p>Open a saved payment to analyse its score or ask a follow-up question here.</p>
              {showConversation && <Link to="/queue">Find a payment</Link>}</>}
        </section>
      </aside>
    </div>
  </div>
}
