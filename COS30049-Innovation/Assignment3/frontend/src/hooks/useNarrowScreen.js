/**
 * useNarrowScreen.js - true while the browser window is narrower than a given width.
 *
 * Why: a few charts need a different shape on a phone (for example horizontal bars, so long model names
 * stay readable) and CSS alone cannot change what is drawn. The hook follows the window as it is resized or the
 * phone is turned, using the same media-query API the style sheets use.
 */
import { useEffect, useState } from 'react'

/**
 * @param {number} [maxWidth=560] - the window width in pixels below which the screen counts as narrow
 * @returns {boolean} true when the window is narrower than `maxWidth`
 */
export function useNarrowScreen(maxWidth = 560) {
  const query = `(max-width: ${maxWidth - 1}px)`
  const [narrow, setNarrow] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const media = window.matchMedia(query)
    const update = () => setNarrow(media.matches)
    update()
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [query])
  return narrow
}
