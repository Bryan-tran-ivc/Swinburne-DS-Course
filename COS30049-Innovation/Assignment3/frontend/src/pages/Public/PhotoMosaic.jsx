import { useEffect, useId, useRef, useState } from 'react'
import Icon from '../../components/Icon.jsx'
import { DraftingGuides } from './PaperIllustration.jsx'
import './photo-mosaic.css'

const inks = ['#706962', '#918981', '#ada69d', '#c6c0b7', '#dcd7ce', '#ebe7df', '#f7f4ee']
const roses = ['#a27a77', '#b5918a', '#c9a7a0', '#dfc6bd', '#efe0d8']

// Sample once when the photo loads. Drawing the tiles needs no further pixel reads.
function samplePhoto(image) {
  const sample = document.createElement('canvas')
  sample.width = 96
  sample.height = Math.max(1, Math.round(96 * image.naturalHeight / image.naturalWidth))
  const context = sample.getContext('2d', { willReadFrequently: true })
  if (!context) return null
  context.drawImage(image, 0, 0, sample.width, sample.height)
  return { width: sample.width, height: sample.height, pixels: context.getImageData(0, 0, sample.width, sample.height).data }
}

function pattern(context, x, y, side, motif) {
  context.save()
  context.beginPath()
  context.rect(x, y, side, side)
  context.clip()
  context.strokeStyle = 'rgba(255,250,242,.44)'
  context.lineWidth = Math.max(1, side / 50)
  context.beginPath()
  if (motif === 0) {
    for (let r = 1; r <= 5; r++) {
      context.moveTo(x + side * r / 5, y)
      context.arc(x, y, side * r / 5, 0, Math.PI / 2)
    }
  } else {
    for (let line = -5; line < 6; line++) {
      context.moveTo(x + side * line / 5, y)
      context.lineTo(x + side * (line / 5 + 1), y + side)
    }
  }
  context.stroke()
  context.restore()
}

function drawTiles(context, sample, width, height, detail, lens) {
  context.clearRect(0, 0, width, height)
  if (detail >= 1) return
  const cover = Math.max(width / sample.width, height / sample.height)
  const left = (width - sample.width * cover) * .64
  const top = (height - sample.height * cover) / 2
  const block = Math.max(36, Math.round(width / 8))
  const lensSize = Math.max(72, Math.min(width, height) * .38)

  function tile(x, y, side, depth, seed) {
    if (x >= width || y >= height) return
    const cx = x + side / 2
    const cy = y + side / 2
    const hash = Math.imul(seed ^ (seed >>> 16), 0x45d9f3b) >>> 0
    const variation = (hash % 97) / 97
    // A staggered diagonal transition keeps the initial subject legible.
    const exposure = 1.65 * (detail - .4) + .73 * cx / width + .16 * Math.cos(cy / height * 5 - 1.8) +
      .12 * variation + .03
    const proximity = lens.strength * Math.max(0, 1 - Math.hypot(cx - lens.x, cy - lens.y) / lensSize)
    const reveal = exposure + proximity * 1.85
    if (reveal >= .88) return
    if (depth < 2 && reveal > .34 + depth * .24) {
      const half = side / 2
      for (let child = 0; child < 4; child++) {
        tile(x + (child % 2) * half, y + Math.floor(child / 2) * half, half, depth + 1, hash + child * 127 + 1)
      }
      return
    }
    const sx = Math.max(0, Math.min(sample.width - 1, Math.floor((cx - left) / cover)))
    const sy = Math.max(0, Math.min(sample.height - 1, Math.floor((cy - top) / cover)))
    const i = (sy * sample.width + sx) * 4
    const light = (sample.pixels[i] * .25 + sample.pixels[i + 1] * .6 + sample.pixels[i + 2] * .15) / 255
    const palette = hash % 5 === 0 ? roses : inks
    const tone = Math.max(0, Math.min(.999, (light - .12) * 1.1 + (variation - .5) * .4))
    context.globalAlpha = 1 - Math.max(0, reveal - .52) * 2.5
    context.fillStyle = palette[Math.floor(tone * palette.length)]
    context.fillRect(x, y, side + .2, side + .2)
    if (side >= 30 && hash % 7 === 0) pattern(context, x, y, side, hash % 2)
  }
  for (let row = 0; row * block < height; row++) {
    for (let col = 0; col * block < width; col++) {
      tile(col * block, row * block, block, 0, (col + 7) * 3191 + (row + 5) * 4447)
    }
  }
  context.globalAlpha = 1
}

export default function PhotoMosaic({ photo, description, children }) {
  const [detail, setDetail] = useState(50)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const id = useId()
  const canvas = useRef(null)
  const image = useRef(null)
  const detailRef = useRef(detail)
  const redraw = useRef(null)

  useEffect(() => {
    const element = canvas.current
    const img = image.current
    const context = element.getContext('2d')
    if (!context) return undefined
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    const lens = { x: 0, y: 0, strength: 0 }
    let sample = null
    let width = 0
    let height = 0
    let frame = 0
    let target = 0

    function render() {
      frame = 0
      if (!sample || !width || !height) return
      lens.strength += (target - lens.strength) * .28
      if (motion.matches || Math.abs(lens.strength - target) < .015) lens.strength = target
      drawTiles(context, sample, width, height, detailRef.current / 100, lens)
      if (lens.strength !== target) schedule()
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(render)
    }
    function resize() {
      width = element.clientWidth
      height = element.clientHeight
      const scale = Math.min(window.devicePixelRatio || 1, 2)
      element.width = Math.round(width * scale)
      element.height = Math.round(height * scale)
      context.setTransform(scale, 0, 0, scale, 0, 0)
      schedule()
    }
    function load() {
      if (!img.naturalWidth) return
      sample = samplePhoto(img)
      element.closest('figure').toggleAttribute('data-interactive', Boolean(sample))
      schedule()
    }
    function point(event) {
      const rect = element.getBoundingClientRect()
      lens.x = event.clientX - rect.left
      lens.y = event.clientY - rect.top
      target = 1
      schedule()
    }
    function clear() {
      target = 0
      schedule()
    }
    function leave(event) {
      if (event.pointerType !== 'touch') clear()
    }
    redraw.current = clear
    const observer = new ResizeObserver(resize)
    observer.observe(element)
    img.addEventListener('load', load)
    if (img.complete) load()
    element.addEventListener('pointerdown', point)
    element.addEventListener('pointermove', point)
    element.addEventListener('pointerleave', leave)
    element.addEventListener('pointercancel', clear)
    resize()
    return () => {
      redraw.current = null
      element.closest('figure')?.removeAttribute('data-interactive')
      cancelAnimationFrame(frame)
      observer.disconnect()
      img.removeEventListener('load', load)
      element.removeEventListener('pointerdown', point)
      element.removeEventListener('pointermove', point)
      element.removeEventListener('pointerleave', leave)
      element.removeEventListener('pointercancel', clear)
    }
  }, [photo])

  return (
    <figure className={'photo-mosaic' + (children ? ' photo-mosaic--transactions' : '')}>
      <div className="photo-mosaic__surface">
        <img ref={image} src={photo} alt={description} width="1536" height="1024" />
        <canvas ref={canvas} aria-hidden="true" />
      </div>
      {!children && <DraftingGuides detail={detail} />}
      <div className="photo-mosaic__settings" data-open={settingsOpen}>
        <button className="photo-mosaic__toggle" type="button" aria-label="Adjust image detail" aria-expanded={settingsOpen}
          aria-controls={id + '-settings'} onClick={() => setSettingsOpen(!settingsOpen)}><Icon name="thresholds" size={16} /></button>
        <div className="photo-mosaic__controls" id={id + '-settings'}>
          <label htmlFor={id}>Image detail</label>
          <input id={id} type="range" min="0" max="100" step="5" value={detail}
            aria-valuetext={detail + '% detail'} onChange={event => {
              const value = Number(event.target.value)
              detailRef.current = value
              setDetail(value)
              redraw.current?.()
            }} />
        </div>
      </div>
      {children}
    </figure>
  )
}
