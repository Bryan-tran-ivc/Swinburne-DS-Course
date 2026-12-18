/**
 * AuthContext.jsx - who is signed in, for the whole app.
 *
 * On start-up it asks the server (GET /api/auth/me) whether the browser's session cookie is
 * still valid. Pages read the account with `useAuth()`. When any request later comes back
 * "not signed in" (the session expired, or an administrator deactivated the account), the API
 * client fires SIGNED_OUT_EVENT and this provider switches to signed out, which shows the
 * sign-in page. The cookie itself is HttpOnly, so nothing here can read or store the token.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { getMe, signIn as apiSignIn, signOut as apiSignOut } from '../api/auth.js'
import { SIGNED_OUT_EVENT } from '../api/client.js'

const AuthContext = createContext(null)

/**
 * @param {{children: import('react').ReactNode}} props
 * @returns {JSX.Element}
 */
export function AuthProvider({ children }) {
  // status: 'checking' until the server answers, then 'signed-in' or 'signed-out'
  const [state, setState] = useState({ status: 'checking', user: null, error: null })

  useEffect(() => {
    const controller = new AbortController()
    getMe({ signal: controller.signal }).then(
      (user) => setState({ status: 'signed-in', user, error: null }),
      (error) => {
        if (error.code === 'cancelled') return
        // A 401 is the normal "not signed in"; anything else (server down) is shown on the sign-in page.
        setState({ status: 'signed-out', user: null, error: error.status === 401 ? null : error })
      },
    )
    function onSignedOut() {
      setState((current) => (current.status === 'signed-in' ? { status: 'signed-out', user: null, error: null } : current))
    }
    window.addEventListener(SIGNED_OUT_EVENT, onSignedOut)
    return () => {
      controller.abort()
      window.removeEventListener(SIGNED_OUT_EVENT, onSignedOut)
    }
  }, [])

  const signIn = useCallback(async (username, password) => {
    const user = await apiSignIn(username, password)
    setState({ status: 'signed-in', user, error: null })
    return user
  }, [])

  const signOut = useCallback(async () => {
    try {
      await apiSignOut()
    } finally {
      setState({ status: 'signed-out', user: null, error: null })
    }
  }, [])

  /** Replace the stored account after it changed (for example a new display name). */
  const updateUser = useCallback((user) => setState((current) => ({ ...current, user })), [])

  const value = useMemo(() => ({ ...state, signIn, signOut, updateUser }), [state, signIn, signOut, updateUser])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

/**
 * The sign-in state and actions.
 * @returns {{status: 'checking'|'signed-in'|'signed-out', user: object|null, error: object|null,
 *            signIn: (username: string, password: string) => Promise<object>, signOut: () => Promise<void>,
 *            updateUser: (user: object) => void}}
 */
export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>.')
  return context
}
