/**
 * ExplanationBox.jsx - the plain-English explanation of a result: light grey box with a
 * dark left border so it reads as a quotation of the system's reasoning, not as a control.
 */
import { sendChatMessage } from '../../api/assistant.js'
import { AnswerNotes, CitedText } from '../../components/assistant/ChatMessage.jsx'
import Button from '../../components/Button.jsx'
import Notice from '../../components/Notice.jsx'
import Panel from '../../components/Panel.jsx'
import { useAsync } from '../../hooks/useAsync.js'

/** Short note on who wrote the text. */
const SOURCE_NOTES = {
  template: 'Written automatically from the recorded factors.',
  assistant: 'Written by the assistant.',
}

/** Extra pause before "Analyse with AI" sends its first question. */
const ANALYSIS_DELAY_MS = 2000

/** Resolve after `ms`; on abort it never resolves, so no request is sent (useAsync ignores aborted calls). */
const wait = (ms, signal) => new Promise(resolve => {
  const timer = window.setTimeout(resolve, ms)
  signal.addEventListener('abort', () => window.clearTimeout(timer), { once: true })
})

/**
 * @param {object} props
 * @param {{text: string, source?: string}} props.explanation - `explanation` of the Prediction
 * @param {number} props.predictionId - saved result being analysed
 * @returns {JSX.Element}
 */
export default function ExplanationBox({ explanation, predictionId, requested }) {
  const why = useAsync(
    async ({ signal }) => {
      await wait(ANALYSIS_DELAY_MS, signal)
      return sendChatMessage({ prediction_id: predictionId, message: 'Why does it have this risk level?' }, { signal })
    },
    [predictionId], { enabled: requested },
  )
  const next = useAsync(
    ({ signal }) => sendChatMessage({ prediction_id: predictionId, message: 'What should I do next?' }, { signal }),
    [predictionId], { enabled: Boolean(why.data) },
  )
  const failed = why.error ? why : next.error ? next : null

  return (
    <Panel
      title="What the score means"
      actions={<Button size="sm" icon="chat" to={`/lens?result=${predictionId}`}>Ask Lens a question</Button>}
    >
      <blockquote className="explanation">
        <p>{explanation.text}</p>
        {SOURCE_NOTES[explanation.source] && <footer className="explanation__source">{SOURCE_NOTES[explanation.source]}</footer>}
      </blockquote>
      <div aria-live="polite">
        {requested && (
          <section className="result-analysis" aria-label="Lens analysis">
            <h3>Lens analysis</h3>
            {why.data && <AnalysisReply title="Why this risk level?" reply={why.data} />}
            {next.data && <AnalysisReply title="Next step" reply={next.data} />}
            {why.loading && <p>Analysing this payment…</p>}
            {next.loading && <p>Preparing the next step…</p>}
            {failed && (
              <Notice tone="caution" title="Lens could not finish the analysis">
                <p>{failed.error.message}</p>
                <Button size="sm" onClick={failed.reload}>Retry analysis</Button>
              </Notice>
            )}
          </section>
        )}
      </div>
    </Panel>
  )
}

function AnalysisReply({ title, reply }) {
  return (
    <div className="result-analysis__reply">
      <h4>{title}</h4>
      <p><CitedText text={reply.answer} sources={reply.sources} /></p>
      <AnswerNotes warnings={reply.warnings} sources={reply.sources} />
    </div>
  )
}
