import { createContext, useContext, useLayoutEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'

const ReadScope = createContext(null)
const SetScope = createContext(null)

export function PortfolioScope({ children }) {
  const [scope, setScope] = useState(null)
  return <SetScope.Provider value={setScope}><ReadScope.Provider value={scope}>{children}</ReadScope.Provider></SetScope.Provider>
}

export function useReportPortfolio(name, dataset) {
  const setScope = useContext(SetScope)
  const { key } = useLocation()
  useLayoutEffect(() => {
    if (!setScope || !name) return
    setScope({ key, name, dataset })
    return () => setScope(null)
  }, [key, name, dataset, setScope])
}

export function useCurrentPortfolio() {
  const scope = useContext(ReadScope)
  const { key } = useLocation()
  return scope?.key === key ? scope : null
}

export function PortfolioLabel() {
  const scope = useCurrentPortfolio()
  return scope && <div className="portfolio-label">Portfolio <strong>{scope.name}</strong></div>
}
