import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import Icon from './Icon.jsx'
import { illustrations } from '../assets/illustrations/index.js'

export default function PageHeader({ title, documentTitle, description, back, actions, illustration, embedded = false }) {
  const tabTitle = documentTitle || title
  const artwork = illustrations[illustration]
  useEffect(() => { document.title = `${tabTitle} · FraudLens` }, [tabTitle])

  return (
    <header
      className={embedded ? 'page-header' : 'page-header page-header--hero fraudlens-hero'}
      style={!embedded && artwork ? { '--hero-art': `url("${artwork}")` } : undefined}
    >
      <div className="page-header__copy">
        {back && <Link className="page-header__back" to={back.to}><Icon name="chevronLeft" size={16} />{back.label}</Link>}
        <h1>{title}</h1>
        {description && <p className="page-header__description">{description}</p>}
      </div>
      {actions && <div className="page-header__actions">{actions}</div>}
    </header>
  )
}
