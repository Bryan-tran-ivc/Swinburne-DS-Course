import { useEffect } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext.jsx'
import BrandLogo from '../../components/BrandLogo.jsx'
import Icon from '../../components/Icon.jsx'
import ResearchNote from '../../components/ResearchNote.jsx'
import './public.css'

export default function PublicFrame({ title, children }) {
  const { status } = useAuth()
  const { pathname } = useLocation()
  useEffect(() => { document.title = `${title} · FraudLens` }, [title])
  return (
    <div className="public-site">
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="public-mast">
        <div className="public-width public-mast__inner">
          <Link className="wordmark" to="/" aria-label="FraudLens home"><BrandLogo /></Link>
          <nav aria-label="Public navigation">
            <NavLink to="/" end>Home</NavLink>
            <NavLink to="/about">About<span className="wide-label"> the project</span></NavLink>
          </nav>
          {pathname !== '/login' && <Link className="public-access" to={status === 'signed-in' ? '/overview' : '/login'}>
            <Icon name="user" size={17} />{status === 'signed-in' ? 'Workspace' : 'Sign in'}
          </Link>}
        </div>
      </header>
      <main id="main" tabIndex={-1}>{children}</main>
      <footer className="public-footer"><div className="public-width public-footer__inner">
        <div><Link to="/" className="wordmark" aria-label="FraudLens home"><BrandLogo /></Link>
          <p>COS30049 · Computing Technology Innovation Project</p></div>
        <ResearchNote />
      </div></footer>
    </div>
  )
}
