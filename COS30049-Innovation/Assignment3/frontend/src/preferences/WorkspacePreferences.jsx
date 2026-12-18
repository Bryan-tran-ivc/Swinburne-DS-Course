import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useState } from 'react'
import { useAuth } from '../auth/AuthContext.jsx'

const WorkspaceContext = createContext(null)
const options = { theme: ['light', 'dark'], navigation: ['top', 'sidebar'], density: ['comfortable', 'compact'], pins: ['none','bands','activity','both'], remember: ['off','on'] }

function readChoice(prefix, name) {
  try {
    const value = window.localStorage.getItem(prefix + name)
    if (options[name].includes(value)) return value
  } catch {
    // Private browsing can disable local storage. Preferences still work for this visit.
  }
  return options[name][0]
}

function PreferencesForAccount({ userId, children }) {
  const prefix = `fraudlens.workspace.${userId}.`
  const [theme, updateTheme] = useState(() => readChoice(prefix, 'theme'))
  const [navigation, updateNavigation] = useState(() => readChoice(prefix, 'navigation'))
  const [density, updateDensity] = useState(() => readChoice(prefix, 'density'))
  const [pins, updatePins] = useState(() => readChoice(prefix, 'pins'))
  const [remember, updateRemember] = useState(() => readChoice(prefix, 'remember'))
  const [saveErrors, setSaveErrors] = useState({ theme: false, navigation: false })
  const saveFailed = Object.values(saveErrors).some(Boolean)

  useLayoutEffect(() => {
    const root = document.documentElement
    root.dataset.theme = theme
    root.dataset.navigation = navigation
    root.dataset.density = density
    return () => {
      delete root.dataset.theme
      delete root.dataset.navigation
      delete root.dataset.density
    }
  }, [theme, navigation, density])

  useEffect(() => {
    function sync(event) {
      if (event.key === null || event.key === prefix + 'theme') updateTheme(readChoice(prefix, 'theme'))
      if (event.key === null || event.key === prefix + 'density') updateDensity(readChoice(prefix, 'density'))
      if (event.key === null || event.key === prefix + 'pins') updatePins(readChoice(prefix, 'pins'))
      if (event.key === null || event.key === prefix + 'remember') updateRemember(readChoice(prefix, 'remember'))
      if (event.key === null || event.key === prefix + 'navigation') updateNavigation(readChoice(prefix, 'navigation'))
    }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [prefix])

  const save = useCallback((name, value) => {
    let failed = false
    try {
      window.localStorage.setItem(prefix + name, value)
    } catch {
      failed = true
    }
    setSaveErrors((previous) => previous[name] === failed ? previous : { ...previous, [name]: failed })
  }, [prefix])

  const value = useMemo(() => ({
    theme,
    navigation,
    saveFailed, density, pins, remember, userId,
    setDensity(value) { if (options.density.includes(value)) {updateDensity(value);save('density',value)} },
    setPins(value) { if (options.pins.includes(value)) {updatePins(value);save('pins',value)} },
    setRemember(value) { if (options.remember.includes(value)) {updateRemember(value);save('remember',value)} },
    setTheme(next) {
      if (!options.theme.includes(next)) return
      updateTheme(next)
      save('theme', next)
    },
    setNavigation(next) {
      if (!options.navigation.includes(next)) return
      updateNavigation(next)
      save('navigation', next)
    },
  }), [theme, navigation, saveFailed, save, density, pins, remember, userId])

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}

export function WorkspacePreferencesProvider({ children }) {
  const { user } = useAuth()
  return <PreferencesForAccount key={user.id} userId={user.id}>{children}</PreferencesForAccount>
}

export function useWorkspacePreferences() {
  const preferences = useContext(WorkspaceContext)
  if (!preferences) throw new Error('Workspace preferences require a signed-in account.')
  return preferences
}
