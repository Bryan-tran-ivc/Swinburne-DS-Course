/**
 * ChatProvider.jsx - one conversation with Lens for the whole signed-in session.
 *
 * The conversation is shared across workspace navigation. It is stored per account in sessionStorage
 * and cleared at sign-out.
 *
 * Every message records what it was about: `about` is a result id, or null for a general question. The analyst
 * can switch between general questions and any result at any time; each question is sent with its own `about`.
 * The model still answers each question on its own (it was trained on single questions): the history is for the
 * analyst to read, not something the model remembers.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { sendChatMessage } from '../../api/assistant.js'
import { SIGNED_OUT_EVENT } from '../../api/client.js'

/** Most messages kept in storage; older ones drop off so the session store stays small. */
const KEEP = 200
const ChatContext = createContext(null)

function storageKey(userId) {
  return `fraudlens.chat.${userId}`
}

/** The saved conversation, or an empty one when there is none or storage is unavailable. */
function load(key) {
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) || 'null')
    if (saved && Array.isArray(saved.messages)) {
      return saved.messages
    }
  } catch {
    // private window, blocked storage or damaged data: start a fresh conversation
  }
  return []
}

/** Forget an account's conversation (called on sign-out). */
export function clearChat(userId) {
  try {
    sessionStorage.removeItem(storageKey(userId))
  } catch {
    // nothing stored, or storage unavailable
  }
}

/**
 * @param {object} props
 * @param {number|string} props.userId - the signed-in account; each account has its own conversation
 * @param {import('react').ReactNode} props.children
 * @returns {JSX.Element}
 */
export function ChatProvider({ userId, children }) {
  const key = storageKey(userId)
  const [messages, setMessages] = useState(() => load(key)) // {id, role, text, about, warnings?, sources?}
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(null) // {text, about, message}: the question that could not be answered
  const nextId = useRef(messages.reduce((most, m) => Math.max(most, m.id), 0) + 1)
  const busyRef = useRef(false) // read inside async code, where `busy` could be stale
  const controllerRef = useRef(null)

  useEffect(() => {
    try {
      sessionStorage.setItem(key, JSON.stringify({ messages: messages.slice(-KEEP) }))
    } catch {
      // storage full or blocked: the conversation still works for this page view
    }
  }, [key, messages])

  // The provider goes away only on sign-out: stop a request that is still running.
  useEffect(() => () => controllerRef.current && controllerRef.current.abort(), [])

  // The session expired (the API client signs out on a 401): forget the conversation.
  useEffect(() => {
    const forget = () => clearChat(userId)
    window.addEventListener(SIGNED_OUT_EVENT, forget)
    return () => window.removeEventListener(SIGNED_OUT_EVENT, forget)
  }, [userId])

  const add = useCallback((message) => {
    const entry = { id: nextId.current++, ...message }
    setMessages((current) => [...current, entry])
  }, [])

  /**
   * Ask one question about `target` (a result id, or null for a general question).
   * @returns {Promise<boolean>} true when an answer was added
   */
  const ask = useCallback(
    async (text, target, isRetry = false) => {
      if (busyRef.current) return false
      busyRef.current = true
      setBusy(true)
      setFailed(null)
      if (!isRetry) add({ role: 'analyst', text, about: target })
      const controller = new AbortController()
      controllerRef.current = controller
      try {
        const reply = await sendChatMessage({ prediction_id: target, message: text }, { signal: controller.signal })
        if (controller.signal.aborted) return false
        add({ role: 'assistant', text: reply.answer, source: reply.source, about: target, warnings: reply.warnings, sources: reply.sources })
        return true
      } catch (error) {
        if (!controller.signal.aborted) {
          setFailed({ text, about: target, message: error.message || 'The assistant could not answer.' })
        }
        return false
      } finally {
        busyRef.current = false
        if (!controller.signal.aborted) setBusy(false)
      }
    },
    [add],
  )

  const retry = useCallback(() => failed && ask(failed.text, failed.about, true), [ask, failed])

  const value = useMemo(
    () => ({ messages, busy, failed, ask, retry }),
    [messages, busy, failed, ask, retry],
  )
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}

/**
 * The session's conversation with Lens.
 * @returns {{messages: object[], busy: boolean, failed: object|null, ask: Function, retry: Function}}
 */
export function useChat() {
  const chat = useContext(ChatContext)
  if (!chat) throw new Error('useChat must be used inside <ChatProvider>')
  return chat
}
