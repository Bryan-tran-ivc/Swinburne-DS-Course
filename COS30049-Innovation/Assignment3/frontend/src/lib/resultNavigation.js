import { flushSync } from 'react-dom'

export function openResult(navigate, id, options) {
  const go = () => navigate('/predictions/' + id, options)
  if (typeof document.startViewTransition === 'function' && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    document.startViewTransition(() => flushSync(go))
  } else go()
}
