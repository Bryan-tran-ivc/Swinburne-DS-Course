/**
 * ErrorState.jsx - the "something went wrong" view of an async section.
 *
 * It shows the message from the API error (already written for people by the server,
 * or by api/client.js when the server is unreachable) and a Retry button wired to
 * `useAsync(...).reload`. role="alert" makes screen readers announce it.
 */
import Button from './Button.jsx'
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {{message?: string, code?: string, status?: number}|null} props.error - ApiError object from the API client
 * @param {() => void} [props.onRetry] - when given, a "Try again" button is shown
 * @param {string} [props.title='This could not be loaded'] - headline
 * @returns {JSX.Element}
 */
export default function ErrorState({ error, onRetry, title = 'This could not be loaded' }) {
  const message = (error && error.message) || 'An unexpected error occurred.'
  return (
    <div className="state state--error" role="alert">
      <Icon name="error" size={32} className="state__icon" />
      <h3 className="state__title">{title}</h3>
      <p className="state__message">{message}</p>
      {error && error.code && (
        <p className="state__detail">
          Error code: <code>{error.code}</code>
          {error.status ? ` (HTTP ${error.status})` : ''}
        </p>
      )}
      {onRetry && (
        <div className="state__action">
          <Button icon="refresh" onClick={onRetry}>
            Try again
          </Button>
        </div>
      )}
    </div>
  )
}
