/**
 * RequireAuth.jsx - route guard: shows its children only to a signed-in user.
 *
 * While the app is still asking the server, a workspace placeholder is shown (not the sign-in page, which
 * would flash for users who are signed in). Signed-out users go to /login, which sends them
 * back to the page they wanted after signing in.
 */
import { Navigate, useLocation } from 'react-router-dom'
import Skeleton from '../components/Skeleton.jsx'
import { useAuth } from './AuthContext.jsx'

/**
 * @param {{children: import('react').ReactNode}} props
 * @returns {JSX.Element}
 */
export default function RequireAuth({ children }) {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'checking') {
    return (
      <div className="page stack" role="status" aria-busy="true">
        <span className="visually-hidden">Checking your sign-in</span>
        <Skeleton height="3rem" /><Skeleton width="55%" height="5rem" /><Skeleton height="14rem" />
      </div>
    )
  }
  if (status !== 'signed-in') {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />
  }
  return children
}
