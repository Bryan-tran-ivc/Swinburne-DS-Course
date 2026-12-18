import { useEffect, useId, useRef, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { PortfolioScope, PortfolioLabel, useCurrentPortfolio } from './PortfolioScope.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import BrandLogo from '../components/BrandLogo.jsx'
import Drawer from '../components/Drawer.jsx'
import Icon from '../components/Icon.jsx'
import ResearchNote from '../components/ResearchNote.jsx'
import { ChatProvider, clearChat } from '../components/assistant/ChatProvider.jsx'
import { useNarrowScreen } from '../hooks/useNarrowScreen.js'
import { useWorkspacePreferences } from '../preferences/WorkspacePreferences.jsx'
import ApiStatus from './ApiStatus.jsx'

const portfolioRoutes = new Set(['/overview', '/check', '/queue', '/visualization', '/thresholds', '/models'])

const sections = [
  { title: 'Payments', items: [
    { to: '/overview', label: 'Overview', icon: 'overview' },
    { to: '/check', label: 'Check a payment', icon: 'check_payment' },
    { to: '/queue', label: 'CSV upload & queue', icon: 'queue' },
  ] },
  { title: 'Analysis', items: [
    { to: '/visualization', label: 'Visualization', icon: 'models' },
    { to: '/lens', label: 'Lens AI assistant', icon: 'chat' },
  ] },
]

function BrandLink() {
  const scope = useCurrentPortfolio()
  return <Link to={{ pathname: '/overview', search: scope?.dataset ? '?' + new URLSearchParams({ dataset: scope.dataset }) : '' }}
    className="wordmark" aria-label="FraudLens workspace overview"><BrandLogo /></Link>
}

function Destination({ item, onClick }) {
  const { pathname, search } = useLocation()
  const scope = useCurrentPortfolio()
  const path = item.to
  const params = new URLSearchParams(search)
  const isCheck = path === '/check' && pathname === path
  const active = pathname === path
  // Keep the sample and model within Check. Only the portfolio follows across tools.
  const next = isCheck ? new URLSearchParams(params) : new URLSearchParams()
  const dataset = scope?.dataset || params.get('dataset')
  if (portfolioRoutes.has(path) && dataset) next.set('dataset', dataset)
  const to = { pathname: path, search: next.toString() }
  return <Link to={to} onClick={onClick} className="nav-link" aria-current={active ? 'page' : undefined}>
    <Icon name={item.icon} size={19} /><span>{item.label}</span>
  </Link>
}

function SideNavigation({ onNavigate }) {
  return <nav className="side-nav" aria-label="Main navigation">
    {sections.map(section => <div className="side-nav__group" key={section.title}>
      <p>{section.title}</p>
      {section.items.map(item => <Destination key={item.to} item={item} onClick={onNavigate} />)}
    </div>)}
  </nav>
}

function Disclosure({ label, className, trigger, children }) {
  const [open, setOpen] = useState(false)
  const group = useRef(null)
  const button = useRef(null)
  const id = useId()
  useEffect(() => {
    if (!open) return undefined
    function dismiss(event) { if (!group.current?.contains(event.target)) setOpen(false) }
    document.addEventListener('pointerdown', dismiss)
    return () => document.removeEventListener('pointerdown', dismiss)
  }, [open])
  return <div ref={group} className="nav-more"
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false) }}
    onKeyDown={event => {
      if (open && event.key === 'Escape') { setOpen(false); button.current?.focus() }
    }}>
    <button type="button" ref={button} aria-label={label} aria-expanded={open} aria-controls={id} className={className} onClick={() => setOpen(!open)}>{trigger}</button>
    <div className="nav-popover" id={id} hidden={!open}>{children(() => setOpen(false))}</div>
  </div>
}

function MobileMenu() {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  return <>
    <button type="button" className="menu-toggle" aria-label="Open navigation" aria-expanded={open} aria-haspopup="dialog" onClick={() => setOpen(true)}><Icon name="menu" size={22} /></button>
    <Drawer open={open} onClose={close} title="Workspace navigation" side="left"><SideNavigation onNavigate={close} /></Drawer>
  </>
}

function HeaderUtilities({ user, onSignOut }) {
  const name = user.display_name || user.username
  const initials = name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('')
  const role = user.role === 'admin' ? 'Administrator' : 'Analyst'
  return <div className="header-utilities">
    <Disclosure label={`Account menu for ${name}`} className="header-account"
      trigger={<><span className="account-initials" aria-hidden="true">{initials}</span><span className="account-name">{name}</span><Icon name="chevronDown" size={14} /></>}>
      {close => <>
        <div className="nav-profile"><strong>{name}</strong><small>{role}</small></div>
        <Destination item={{ to: '/settings', label: 'Settings', icon: 'thresholds' }} onClick={close} />
        <Destination item={{ to: '/people', label: 'People', icon: 'people' }} onClick={close} />
        <Destination item={{ to: '/guide', label: 'Analyst guide', icon: 'book' }} onClick={close} />
        <button type="button" className="nav-link" onClick={() => { close(); onSignOut() }}><Icon name="logout" />Sign out</button>
      </>}
    </Disclosure>
  </div>
}

function WorkspaceHeader({ user, rail, compact, onSignOut }) {
  const { pathname } = useLocation()
  const section = sections.find(group => group.items.some(item => item.to === pathname))
  const secondary = {
    '/guide': ['Account', 'Analyst guide'], '/settings': ['Account', 'Settings'], '/people': ['Account', 'People'],
    '/thresholds': ['Analysis', 'Threshold explorer'], '/models': ['Analysis', 'Models'],
  }
  const [sectionName, pageName] = section
    ? [section.title, section.items.find(item => item.to === pathname).label]
    : secondary[pathname] || (pathname.startsWith('/predictions/') ? ['Payments', 'Risk result'] : ['Workspace', null])
  return <header className="workspace-header">
    <div className="workspace-header__inner">
      {compact && <MobileMenu />}
      {rail ? <div className="workspace-context"><span>{sectionName}</span>{pageName && <><Icon name="chevronRight" size={14} /><strong>{pageName}</strong></>}</div> : <BrandLink />}
      {!rail && !compact && <nav className="top-nav" aria-label="Main navigation">
        {sections.flatMap(group => group.items.map(item => <Destination key={item.to} item={item} />))}
      </nav>}
      {rail && <PortfolioLabel />}
      <HeaderUtilities user={user} key={pathname} onSignOut={onSignOut} />
    </div>
    {!rail && <PortfolioLabel />}
  </header>
}

export default function AppShell() {
  const { user, signOut } = useAuth()
  const { pathname } = useLocation()
  const { navigation } = useWorkspacePreferences()
  const compact = useNarrowScreen(navigation === 'sidebar' ? 960 : 1140)
  const rail = navigation === 'sidebar' && !compact
  const navigate = useNavigate()

  function handleSignOut() {
    clearChat(user.id)
    signOut().catch(() => {}).finally(() => navigate('/login', { replace: true }))
  }

  return <ChatProvider key={user.id} userId={user.id}>
    <PortfolioScope><div className={`shell${rail ? ' shell--rail' : ''}`}>
      <a className="skip-link" href="#main">Skip to main content</a>
      {rail && <aside className="workspace-sidebar"><BrandLink /><SideNavigation /></aside>}
      <div className="workspace-content">
        <WorkspaceHeader user={user} rail={rail} compact={compact} onSignOut={handleSignOut} />
        <ApiStatus />
        <main key={pathname} id="main" tabIndex={-1} className="shell__main"><Outlet /></main>
        <footer className="workspace-footer"><ResearchNote /><Link to="/about">About FraudLens</Link></footer>
      </div>
    </div></PortfolioScope>
  </ChatProvider>
}
