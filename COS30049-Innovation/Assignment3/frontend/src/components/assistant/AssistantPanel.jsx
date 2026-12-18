/**
 * The conversation on the Lens assistant page.
 *
 * The messages come from ChatProvider, so they stay for the whole session. Lens opens with a short greeting
 * (written here, not by the model). Where the topic changes (general questions or a result), a divider line says
 * so; a divider at the end shows what the next question will be about. While an answer is on its way, Lens shows
 * "typing" dots; if the model cannot answer, a one-line note with a Retry link takes the answer's place.
 *
 * Accessibility: the message list is an aria-live region so new answers are announced, and the
 * typing dots are a status message with words, not only an animation.
 */
import { Fragment, useEffect, useRef, useState } from 'react'
import { useDelayedFlag } from '../../hooks/useDelayedFlag.js'
import Icon from '../Icon.jsx'
import ChatComposer from './ChatComposer.jsx'
import ChatMessage from './ChatMessage.jsx'
import { useChat } from './ChatProvider.jsx'
import LensAvatar from './LensAvatar.jsx'
import './assistant.css'

const GREETING = 'Ask me about risk scores, review cutoffs or the evidence behind a saved payment.'

/** How long to wait before showing the slow-response hint. */
const SLOW_HINT_MS = 6000

/** The divider text for a topic. */
function topic(about) {
  return about === null ? 'General questions' : `About result #${about}`
}

/** A thin line with the topic in the middle. */
function Divider({ about }) {
  return (
    <li className="chat-divider">
      <span>{topic(about)}</span>
    </li>
  )
}

/**
 * @param {object} props
 * @param {number|null} props.about - the saved payment in scope, or null for general questions
 * @param {boolean} props.available - the language model is ready to answer
 * @returns {JSX.Element}
 */
export default function AssistantPanel({ about, available }) {
  const { messages, busy, failed, ask, retry } = useChat()
  const [draft, setDraft] = useState('')
  const listRef = useRef(null)
  const slow = useDelayedFlag(busy, SLOW_HINT_MS)

  // Scroll the list so the TOP of the newest message is visible: a long answer is read from its first line,
  // not from its last one. The typing dots and a failure note count as the newest message too.
  useEffect(() => {
    const list = listRef.current
    const newest = list && list.lastElementChild
    if (newest && (messages.length > 0 || busy || failed)) {
      list.scrollTop += newest.getBoundingClientRect().top - list.getBoundingClientRect().top - 8
    }
  }, [messages, busy, failed, about])

  function handleSend() {
    const text = draft.trim()
    if (!text || busy || !available) return
    setDraft('')
    ask(text, about)
  }

  const last = messages.length ? messages[messages.length - 1].about : null
  return (
    <div className="assistant">
      {/* role="log" is a polite live region: a screen reader announces each new message. */}
      <ol className="assistant__log" ref={listRef} role="log" aria-live="polite" aria-label="Conversation" tabIndex={0}>
        <ChatMessage message={{ role: 'assistant', text: GREETING }} />
        {messages.map((message, index) => {
          const before = index === 0 ? null : messages[index - 1].about
          return (
            <Fragment key={message.id}>
              {message.about !== before && <Divider about={message.about} />}
              <ChatMessage message={message} />
            </Fragment>
          )
        })}
        {busy && (
          <li className="chat-row chat-row--assistant" role="status">
            <LensAvatar />
            <div className="chat-row__body">
              <p className="chat-msg chat-msg--assistant chat-typing">
                <span className="visually-hidden">Lens is thinking</span>
                <span className="chat-typing__dot" aria-hidden="true" />
                <span className="chat-typing__dot" aria-hidden="true" />
                <span className="chat-typing__dot" aria-hidden="true" />
              </p>
              {slow && <p className="chat-note">Still thinking. This one is taking a little longer.</p>}
            </div>
          </li>
        )}
        {failed && !busy && (
          <li className="chat-row chat-row--assistant" role="alert">
            <LensAvatar />
            <p className="chat-failed">
              <Icon name="error" size={14} />
              <span>{failed.message}</span>
              <button type="button" className="chat-failed__retry" disabled={!available} onClick={retry}>
                Retry
              </button>
            </p>
          </li>
        )}
        {/* What the next question will be about, when that differs from the last message. */}
        {!busy && about !== last && <Divider about={about} />}
      </ol>

      <ChatComposer value={draft} onChange={setDraft} onSend={handleSend} busy={busy} available={available} />
    </div>
  )
}
