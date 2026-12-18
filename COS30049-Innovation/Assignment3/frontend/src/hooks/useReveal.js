import { useEffect, useRef } from 'react'

/**
 * Adds `is-visible` to an element the first time it scrolls into view, so CSS can animate it in.
 * The hidden starting state lives only under `prefers-reduced-motion: no-preference` in CSS, and
 * browsers without IntersectionObserver show the element at once.
 * @returns {import('react').RefObject<HTMLElement>}
 */
export function useReveal() {
  const ref = useRef(null)
  useEffect(() => {
    const node = ref.current
    if (!node) return undefined
    if (!('IntersectionObserver' in window)) {
      node.classList.add('is-visible')
      return undefined
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        node.classList.add('is-visible')
        observer.disconnect()
      }
    }, { rootMargin: '0px 0px -10% 0px' })
    observer.observe(node)
    return () => observer.disconnect()
  }, [])
  return ref
}
