import { useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext.jsx'
import PublicFrame from '../Public/PublicFrame.jsx'
import Button from '../../components/Button.jsx'
import Field, { describedBy } from '../../components/Field.jsx'
import Icon from '../../components/Icon.jsx'
import './login.css'

function loginError(failure) {
  if (failure.status === 401) return 'The username or password didn’t match. Check both and try again.'
  if (failure.code === 'network_error') return 'We couldn’t reach the server. Check your connection and try signing in again.'
  if (failure.code === 'timeout') return 'The server took longer than expected. Try signing in again.'
  return failure.message || 'Something went wrong while signing in. Please try again.'
}

const destinations = {
  check: 'Check a payment', queue: 'CSV upload & queue', visualization: 'Visualization',
  lens: 'Lens AI', models: 'Models', thresholds: 'Thresholds', people: 'People',
  settings: 'Settings', guide: 'the analyst guide', predictions: 'your payment result', overview: 'your workspace overview',
}

export default function LoginPage() {
  const { status, error: startError, signIn } = useAuth()
  const { state } = useLocation()
  const from = typeof state?.from === 'string' && /^\/(?![\\/])/.test(state.from) ? state.from : '/overview'
  const destination = state?.from && destinations[from.split(/[/?#]/)[1]]
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [attempted, setAttempted] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const usernameInput = useRef(null)
  const passwordInput = useRef(null)
  const missingUsername = attempted && !username.trim() ? 'Enter your username.' : null
  const missingPassword = attempted && !password ? 'Enter your password.' : null

  if (status === 'signed-in') return <Navigate to={from} replace />

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    setAttempted(true)
    setError('')
    if (!username.trim() || !password) {
      const firstMissing = username.trim() ? passwordInput : usernameInput
      requestAnimationFrame(() => firstMissing.current?.focus())
      return
    }
    setSubmitting(true)
    try {
      await signIn(username.trim(), password)
    } catch (failure) {
      setError(loginError(failure))
      setSubmitting(false)
      if (failure.status === 401) {
        passwordInput.current?.focus()
        passwordInput.current?.select()
      }
    }
  }

  return (
    <PublicFrame title="Sign in">
      <div className="signin">
        <div className="signin-card">
          <section className="signin__content" aria-labelledby="signin-title">
            <p className="editorial-label">Analyst access</p>
            <h1 id="signin-title">Sign in</h1>
            <p className="signin__intro">{destination ? `Sign in to continue to ${destination}.` : 'Use the account your team administrator gave you.'}</p>
            {startError && !attempted && (
              <p className="signin__connection" role="status">
                <Icon name="warning" size={18} />
                <span>We couldn’t check your session. Make sure the FraudLens server is running, then sign in.</span>
              </p>
            )}

            <form className="signin__form" onSubmit={handleSubmit} noValidate>
              <Field id="login-username" label="Username" error={missingUsername}>
                <input id="login-username" name="username" className="control" ref={usernameInput}
                  autoComplete="username" autoCapitalize="none" spellCheck={false} required readOnly={submitting}
                  aria-invalid={missingUsername ? true : undefined}
                  aria-describedby={describedBy('login-username', { error: missingUsername })}
                  value={username} onChange={(event) => { setUsername(event.target.value); setError('') }} />
              </Field>
              <Field id="login-password" label="Password" error={missingPassword}>
                <div className="signin__password">
                  <input id="login-password" name="password" className="control" ref={passwordInput}
                    type={showPassword ? 'text' : 'password'} autoComplete="current-password" required readOnly={submitting}
                    aria-invalid={missingPassword ? true : undefined}
                    aria-describedby={describedBy('login-password', { error: missingPassword })}
                    value={password} onChange={(event) => { setPassword(event.target.value); setError('') }} />
                  <button type="button" className="signin__reveal" aria-controls="login-password"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPassword((current) => !current)}>
                    {showPassword ? 'Hide' : 'Show'}
                  </button>
                </div>
              </Field>
              {error && (
                <p className="signin__error" role="alert">
                  <Icon name="error" size={18} /><span>{error}</span>
                </p>
              )}
              <Button type="submit" variant="primary" loading={submitting} className="signin__submit">
                {submitting ? 'Signing in…' : 'Sign in'}
              </Button>
            </form>
            <details className="signin__help">
              <summary>Need help signing in?<Icon name="chevronDown" size={16} /></summary>
              <p>Your team administrator can confirm your username, reset your password, or create an account for you.</p>
            </details>
          </section>
          <aside className="signin__feature fraudlens-hero">
            <div><h2>Fraud operations workspace</h2>
              <p>Follow the evidence behind a flagged payment and record your review.</p></div>
          </aside>
        </div>
      </div>
    </PublicFrame>
  )
}
