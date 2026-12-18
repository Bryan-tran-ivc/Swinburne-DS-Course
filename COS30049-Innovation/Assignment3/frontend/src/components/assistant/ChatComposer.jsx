/**
 * ChatComposer.jsx - the message box at the bottom of the chat: one rounded field with a
 * round send button inside it.
 *
 * Enter sends, Shift+Enter starts a new line (the usual chat habit). The API accepts at most
 * 500 characters; the count appears only in the last 50, so it is not noise the rest of the time.
 */
import Icon from '../Icon.jsx'

/** Longest message the API accepts. */
export const MESSAGE_LIMIT = 500

/**
 * @param {object} props
 * @param {string} props.value - the text being typed (controlled)
 * @param {(value: string) => void} props.onChange
 * @param {() => void} props.onSend - called when the analyst sends a valid, non-empty question
 * @param {boolean} props.busy - an answer is on its way; sending is disabled
 * @param {boolean} props.available - the language model is ready to accept a question
 * @returns {JSX.Element}
 */
export default function ChatComposer({ value, onChange, onSend, busy, available }) {
  const empty = value.trim().length === 0
  const left = MESSAGE_LIMIT - value.length

  function handleSubmit(event) {
    event.preventDefault()
    if (!empty && !busy && available) onSend()
  }

  function handleKeyDown(event) {
    // isComposing: do not send while an input method (for example Japanese) is still choosing characters.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      if (!empty && !busy && available) onSend()
    }
  }

  return (
    <form className="chat-composer" onSubmit={handleSubmit}>
      <textarea
        className="chat-composer__input"
        disabled={!available}
        aria-describedby="lens-availability"
        rows={1}
        maxLength={MESSAGE_LIMIT}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
        aria-label="Message Lens"
        placeholder={available ? 'Message Lens…' : 'Messaging is available when Lens is online'}
      />
      <button type="submit" className="chat-composer__send" disabled={!available || empty || busy} aria-label="Send">
        <Icon name="send" size={18} />
      </button>
      {left <= 50 && (
        <p className="chat-composer__count" aria-live="polite">
          {left} characters left
        </p>
      )}
    </form>
  )
}
