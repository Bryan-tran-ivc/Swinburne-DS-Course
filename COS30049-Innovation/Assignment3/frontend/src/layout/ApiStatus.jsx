/**
 * ApiStatus.jsx - a bar under the header that appears only when the back end cannot be reached.
 *
 * It asks GET /api/health when the app starts and then every 30 seconds. While the server
 * answers, nothing is shown: a working connection is the normal case and does not need a
 * badge. When it stops answering, a full-width bar says so in plain words, because every
 * page depends on it. Nothing else on the page breaks.
 */
import { useEffect, useState } from 'react'
import { getHealth } from '../api/health.js'
import Icon from '../components/Icon.jsx'

/** How often to re-check, in milliseconds. */
const POLL_MS = 30000

/**
 * @returns {JSX.Element}
 */
export default function ApiStatus() {
  // status: 'checking' | 'online' | 'offline'
  const [status, setStatus] = useState('checking')

  useEffect(() => {
    let cancelled = false
    const controller = new AbortController()

    /** One health check. State is only set after the response arrives (async). */
    function check() {
      getHealth({ signal: controller.signal }).then(
        () => {
          if (!cancelled) setStatus('online')
        },
        (error) => {
          if (cancelled || (error && error.code === 'cancelled')) return
          setStatus('offline')
        },
      )
    }

    check()
    const timer = window.setInterval(check, POLL_MS)
    return () => {
      cancelled = true
      controller.abort()
      window.clearInterval(timer)
    }
  }, [])

  // The live region is always in the page, so a screen reader announces the message when it appears.
  return (
    <div role="status">
      {status === 'offline' && (
        <div className="server-banner">
          <p className="server-banner__inner">
            <Icon name="warning" size={20} />
            <span>
              <strong>We can&rsquo;t reach the scoring server.</strong> We’ll check the connection again automatically.
            </span>
          </p>
        </div>
      )}
    </div>
  )
}
