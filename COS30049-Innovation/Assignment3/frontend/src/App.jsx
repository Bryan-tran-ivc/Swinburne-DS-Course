/**
 * App.jsx - the route table of the whole application.
 *
 * Home, About and sign-in are public. The workspace shares an authenticated shell.
 * `/styleguide` is registered only in development:
 * `import.meta.env.DEV` is replaced by `false` at build time, so the style guide and
 * its fixtures are not part of the production bundle at all.
 */
import { lazy, Suspense, useLayoutEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import RequireAuth from './auth/RequireAuth.jsx'
import Spinner from './components/Spinner.jsx'
import AppShell from './layout/AppShell.jsx'
import { WorkspacePreferencesProvider } from './preferences/WorkspacePreferences.jsx'
import GuidePage from './pages/Guide/GuidePage.jsx'
import AccountPage from './pages/Account/AccountPage.jsx'
import PeoplePage from './pages/Account/PeoplePage.jsx'
import CheckPage from './pages/Check/CheckPage.jsx'
import LoginPage from './pages/Login/LoginPage.jsx'
import ModelsPage from './pages/Models/ModelsPage.jsx'
import NotFoundPage from './pages/NotFound/NotFoundPage.jsx'
import OverviewPage from './pages/Overview/OverviewPage.jsx'
import { LandingPage, AboutPage } from './pages/Public/PublicPages.jsx'
import QueuePage from './pages/Queue/QueuePage.jsx'
import ResultPage from './pages/Result/ResultPage.jsx'
import LensPage from './pages/Lens/LensPage.jsx'
import ThresholdsPage from './pages/Thresholds/ThresholdsPage.jsx'

// Dynamic import + DEV check: Vite removes this whole branch from production builds.
const StyleGuide = import.meta.env.DEV ? lazy(() => import('./dev/StyleGuide.jsx')) : null

function VisualizationRedirect() {
  const { search, state } = useLocation()
  const params = new URLSearchParams(search)
  if (params.get('view') !== 'categories') params.delete('view')
  return <Navigate to={{ pathname: '/visualization', search: params.toString() }} state={state} replace />
}

function OverviewRoute() {
  const { search } = useLocation()
  return ['studio', 'categories'].includes(new URLSearchParams(search).get('view'))
    ? <VisualizationRedirect /> : <OverviewPage />
}

function HomePage() {
  const { search } = useLocation()
  // Older bookmarks opened a specific portfolio on the dashboard at /?dataset=...
  return new URLSearchParams(search).has('dataset')
    ? <Navigate to={`/overview${search}`} replace />
    : <LandingPage />
}

function MonitorRedirect() {
  const { search } = useLocation()
  const params = new URLSearchParams(search)
  params.set('mode', 'live')
  return <Navigate to={`/check?${params}`} replace />
}

/**
 * On every route change, move focus to the page content. In a single-page app the
 * browser does not do this itself, so keyboard and screen-reader users would
 * otherwise stay on the link they pressed.
 * @returns {null}
 */
function FocusOnNavigate() {
  const { pathname, hash } = useLocation()
  useLayoutEffect(() => {
    const target = hash && document.getElementById(hash.slice(1))
    if (target) {
      target.focus({ preventScroll: true })
      target.scrollIntoView()
    } else {
      document.getElementById('main')?.focus({ preventScroll: true })
      window.scrollTo(0, 0)
    }
  }, [pathname, hash])
  return null
}

/**
 * @returns {JSX.Element}
 */
export default function App() {
  return (
    <>
      <FocusOnNavigate />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route
          element={
            <RequireAuth>
              <WorkspacePreferencesProvider>
                <AppShell />
              </WorkspacePreferencesProvider>
            </RequireAuth>
          }
        >
          <Route path="/overview" element={<OverviewRoute />} />
          <Route path="/visualization" element={<OverviewPage visualization />} />
          <Route path="/lens" element={<LensPage />} />
          <Route path="/guide" element={<GuidePage />} />
          <Route path="/library" element={<VisualizationRedirect />} />
          <Route path="/team" element={<Navigate to="/people" replace />} />
          <Route path="/settings" element={<AccountPage />} />
          <Route path="/people" element={<PeoplePage />} />
          <Route path="/account" element={<Navigate to="/settings" replace />} />
          <Route path="/check" element={<CheckPage />} />
          <Route path="/predictions/:id" element={<ResultPage />} />
          <Route path="/monitor" element={<MonitorRedirect />} />
          <Route path="/queue" element={<QueuePage />} />
          <Route path="/thresholds" element={<ThresholdsPage />} />
          <Route path="/models" element={<ModelsPage />} />
          {StyleGuide && (
            <Route
              path="/styleguide"
              element={
                <Suspense fallback={<Spinner label="Loading style guide" showLabel />}>
                  <StyleGuide />
                </Suspense>
              }
            />
          )}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </>
  )
}
