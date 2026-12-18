/**
 * Tabs.jsx - an accessible tab list (WAI-ARIA "tabs" pattern).
 *
 * Keyboard: Left/Right arrows move between tabs, Home/End jump to the first/last.
 * Only the active tab is in the Tab order (roving tabindex), so the tab list is one
 * stop for keyboard users. The component is controlled: the parent owns `value`.
 */
import { useId, useRef } from 'react'

/**
 * @param {object} props
 * @param {Array<{id: string, label: string}>} props.tabs - the tabs, in order
 * @param {string} props.value - id of the active tab
 * @param {(id: string) => void} props.onChange - called when the user picks a tab
 * @param {string} props.label - accessible name of the tab list, e.g. "Result sections"
 * @param {import('react').ReactNode} props.children - content of the ACTIVE tab (the parent decides what to render)
 * @returns {JSX.Element}
 */
export default function Tabs({ tabs, value, onChange, label, children }) {
  const baseId = useId()
  const tabRefs = useRef({})

  /** Move selection (and focus) to the tab at `index`, wrapping around. */
  function select(index) {
    const next = tabs[(index + tabs.length) % tabs.length]
    onChange(next.id)
    const element = tabRefs.current[next.id]
    if (element) element.focus()
  }

  function handleKeyDown(event, index) {
    if (event.key === 'ArrowRight') {
      event.preventDefault()
      select(index + 1)
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault()
      select(index - 1)
    } else if (event.key === 'Home') {
      event.preventDefault()
      select(0)
    } else if (event.key === 'End') {
      event.preventDefault()
      select(tabs.length - 1)
    }
  }

  return (
    <div className="tabs">
      <div className="tabs__list" role="tablist" aria-label={label}>
        {tabs.map((tab, index) => {
          const active = tab.id === value
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              id={`${baseId}-tab-${tab.id}`}
              aria-selected={active}
              aria-controls={`${baseId}-panel`}
              tabIndex={active ? 0 : -1}
              className={`tabs__tab ${active ? 'tabs__tab--active' : ''}`.trim()}
              ref={(element) => {
                tabRefs.current[tab.id] = element
              }}
              onClick={() => onChange(tab.id)}
              onKeyDown={(event) => handleKeyDown(event, index)}
            >
              {tab.label}
            </button>
          )
        })}
      </div>
      <div className="tabs__panel" role="tabpanel" id={`${baseId}-panel`} aria-labelledby={`${baseId}-tab-${value}`} tabIndex={0}>
        {children}
      </div>
    </div>
  )
}
