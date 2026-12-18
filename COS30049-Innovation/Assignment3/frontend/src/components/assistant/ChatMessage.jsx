/**
 * ChatMessage.jsx - one message in the conversation with Lens, the assistant.
 *
 * The analyst's messages sit on the right in dark bubbles; Lens's sit on the left with its
 * avatar. What the fact check found (or that an answer could not be checked) is a short
 * quiet note under the answer, so it is never missed but does not shout.
 */
import Icon from '../Icon.jsx'
import LensAvatar from './LensAvatar.jsx'

/**
 * @param {object} props
 * @param {{role: 'analyst'|'assistant', text: string, warnings?: string[],
 *   sources?: {n: number, title: string, publisher: string, year: number|null, url: string, section: string|null}[]}} props.message
 * @returns {JSX.Element}
 */
export default function ChatMessage({ message }) {
  if (message.role === 'analyst') {
    return (
      <li className="chat-row chat-row--analyst">
        <span className="visually-hidden">You: </span>
        <p className="chat-msg chat-msg--analyst">{message.text}</p>
      </li>
    )
  }
  return (
    <li className="chat-row chat-row--assistant">
      <LensAvatar />
      <div className="chat-row__body">
        <span className="visually-hidden">Lens: </span>
        <p className="chat-msg chat-msg--assistant"><CitedText text={message.text} sources={message.sources} /></p>
        <AnswerNotes sources={message.sources} warnings={message.warnings} />
      </div>
    </li>
  )
}

/** Only link citation markers which resolve to metadata in this reply. */
export function CitedText({ text, sources = [] }) {
  if (!sources.length) return text
  return text.split(/(\[\d+\])/g).map((part, index) => {
    const source = sources.find((item) => part === `[${item.n}]`)
    return source ? <a key={index} href={source.url} target="_blank" rel="noopener noreferrer"
      aria-label={`Source ${source.n}: ${source.title} (opens in a new tab)`}>{part}</a> : part
  })
}

/** Source links and fact-check notes for a Lens reply, in chat or on a result. */
export function AnswerNotes({ sources = [], warnings = [] }) {
  return (
    <>
      {sources.length > 0 && (
        <div className="chat-sources">
          <p className="chat-sources__label">Sources</p>
          <ol className="chat-sources__list">
            {sources.map((source) => (
              <li key={source.n} className="chat-sources__item">
                <span className="chat-sources__n">[{source.n}]</span>{' '}
                <a href={source.url} target="_blank" rel="noopener noreferrer">{source.title}</a>
                <span className="chat-sources__meta">
                  {' '}· {source.publisher}{source.year ? `, ${source.year}` : ''}
                  {source.section ? ` · ${source.section}` : ''}
                  {source.jurisdiction ? ` · ${source.jurisdiction}` : ''}
                </span>
                {source.attribution && (
                  <small className="chat-source-credit">
                    {source.attribution} <a href={source.rights_url} target="_blank" rel="noopener noreferrer">{source.licence}</a>
                  </small>
                )}
                <span className="visually-hidden"> (opens in a new tab)</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      {warnings.map((warning) => (
        <p key={warning} className="chat-note">
          <Icon name="warning" size={14} />
          <span>{warning}</span>
        </p>
      ))}
    </>
  )
}
