import { useLayoutEffect, useRef } from 'react'
import { formatScore } from '../lib/format.js'

export default function AnimatedScore({ score, kind, from = 0 }) {
  const number = useRef(null)
  const label = formatScore(score, kind)
  useLayoutEffect(() => {
    const element = number.current
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    let frame
    const start = performance.now()
    function draw(now) {
      const progress = Math.min(1, (now - start) / 180)
      element.textContent = formatScore(from + (score - from) * (1 - (1 - progress) ** 3), kind)
      if (progress < 1) frame = requestAnimationFrame(draw)
    }
    function finish() { cancelAnimationFrame(frame); element.textContent = label }
    if (!motion.matches && from !== score) frame = requestAnimationFrame(draw)
    motion.addEventListener('change', finish)
    return () => { finish(); motion.removeEventListener('change', finish) }
  }, [score, kind, from, label])
  return <><span aria-hidden="true" ref={number}>{label}</span><span className="visually-hidden">{label}</span></>
}
