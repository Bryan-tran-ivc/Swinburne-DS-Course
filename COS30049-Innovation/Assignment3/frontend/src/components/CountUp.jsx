/**
 * CountUp.jsx - shows a formatted number counting up from zero when it first appears, and from the
 * old value to the new one when it changes (for example on an auto-refresh).
 *
 * Screen readers get the final value only; the moving digits are hidden from them. With
 * prefers-reduced-motion the final value is shown at once.
 */
import { useEffect, useRef, useState } from 'react'
import { formatLike, splitNumber } from '../lib/countUp.js'

const DURATION_MS = 900

const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * @param {object} props
 * @param {string|number} props.value - the number, already formatted for display
 * @returns {JSX.Element}
 */
export default function CountUp({ value }) {
  const text = String(value)
  const animates = splitNumber(text) !== null && !reducedMotion()
  const from = useRef(0)
  const [shown, setShown] = useState(() => {
    const parts = splitNumber(text)
    return parts ? formatLike(0, parts) : text
  })

  useEffect(() => {
    const parts = splitNumber(text)
    if (!parts || reducedMotion()) return undefined
    const start = performance.now()
    const begin = from.current
    let frame = 0
    const tick = now => {
      const t = Math.min(1, (now - start) / DURATION_MS)
      const eased = 1 - (1 - t) ** 3 // ease-out: fast start, gentle landing
      const current = begin + (parts.target - begin) * eased
      from.current = current
      // The last frame shows the original text, so the final value is exactly what was passed in.
      setShown(t < 1 ? formatLike(current, parts) : text)
      if (t < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [text])

  return <><span aria-hidden="true">{animates ? shown : text}</span><span className="visually-hidden">{text}</span></>
}
