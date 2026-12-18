import { useId, useMemo, useState } from 'react'
import RiskBadge from '../../components/RiskBadge.jsx'
import { formatScore } from '../../lib/format.js'
import Icon from '../../components/Icon.jsx'
import './score-demo.css'

const SIGNALS = [
  { icon: 'device', key: 'device', label: 'New device', weight: 1.3 },
  { icon: 'globe', key: 'abroad', label: 'Outside the usual country', weight: 1.1 },
  { icon: 'night', key: 'night', label: 'Paid between 1 am and 5 am', weight: 0.9 },
  { icon: 'user', key: 'payee', label: 'First payment to this recipient', weight: 0.8 },
]
const REVIEW = 0.5
const HIGH = 0.75
const WIDTH = 500
const HEIGHT = 180
const AMOUNT_TICKS = ['$5', '$50', '$500', '$5,000']
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
const percent = value => formatScore(value, 'probability')
const amountFor = position => Math.round(5 * 1000 ** (position / 100))

// The curve and readout use the same illustrative weights at every slider position.
function riskAt(position, signalWeight) {
  const amountWeight = Math.log10(amountFor(position)) / Math.log10(5000) * 2.2
  return 1 / (1 + Math.exp(3.2 - signalWeight - amountWeight))
}

function ScoreCurve({ position, onChange, signalWeight }) {
  const id = useId()
  const score = riskAt(position, signalWeight)
  const level = score >= HIGH ? 'high' : score >= REVIEW ? 'medium' : 'low'
  const line = useMemo(() => {
    const points = Array.from({ length: 101 }, (_, i) =>
      (i * WIDTH / 100) + ' ' + ((1 - riskAt(i, signalWeight)) * HEIGHT).toFixed(2))
    return 'M' + points.join(' L')
  }, [signalWeight])
  return (
    <div className="demo-curve">
      <div className="demo-curve__header" role="status">
        <div><span>Example score</span><strong className="demo-curve__score">{percent(score)}</strong></div>
        <RiskBadge level={level} />
      </div>
      <div className="demo-curve__axes">
        <span className="demo-curve__limit" style={{ top: '25%' }}>75% high</span>
        <span className="demo-curve__limit" style={{ top: '50%' }}>50% review</span>
        <div className="demo-curve__surface">
          <svg viewBox={'0 0 ' + WIDTH + ' ' + HEIGHT} preserveAspectRatio="none" aria-hidden="true" focusable="false">
            <defs>
              <linearGradient id={id + '-fill'} x1="0" y1="0" x2="0" y2="1" gradientUnits="objectBoundingBox">
                <stop offset="0" stopColor="var(--demo-accent)" stopOpacity=".15" />
                <stop offset="1" stopColor="var(--demo-accent)" stopOpacity=".015" />
              </linearGradient>
            </defs>
            {[0, 1, 2, 3].map(i => <line key={i} className="demo-curve__grid" x1={i * WIDTH / 3} x2={i * WIDTH / 3} y1="0" y2={HEIGHT} />)}
            <path className="demo-curve__shape" d={line + ' L500 180 L0 180 Z'} fill={'url(#' + id + '-fill)'} />
            {[HIGH, REVIEW].map(value => <line key={value} className="demo-curve__threshold" x1="0" x2={WIDTH} y1={(1 - value) * HEIGHT} y2={(1 - value) * HEIGHT} />)}
            <path className="demo-curve__shape demo-curve__line" d={line} fill="none" />
          </svg>
          <span aria-hidden="true" className="demo-curve__guide" style={{ top: ((1 - score) * 100) + '%', width: position + '%' }} />
          <span aria-hidden="true" className="demo-curve__cursor" style={{ left: position + '%' }}>
            <i style={{ top: ((1 - score) * 100) + '%' }} />
          </span>
          <input className="demo-curve__slider" id={id} type="range" min="0" max="100" value={position}
            onChange={event => onChange(Number(event.target.value))}
            aria-label="Explore amount on score curve"
            aria-valuetext={money.format(amountFor(position)) + ', illustrative score ' + percent(score)} />
        </div>
      </div>
      <div className="demo-curve__ticks" aria-hidden="true">{AMOUNT_TICKS.map((tick, i) => (
        <span key={tick} style={{ left: (i * 100 / (AMOUNT_TICKS.length - 1)) + '%' }}>{tick}</span>
      ))}</div>
      <div className="demo-curve__amount">Amount on curve (USD) <strong>{money.format(amountFor(position))}</strong></div>
    </div>
  )
}

export default function ScoreDemo() {
  const [position, setPosition] = useState(45)
  const [on, setOn] = useState({ device: true, abroad: false, night: false, payee: true })
  const amountId = useId()
  const weight = SIGNALS.reduce((sum, signal) => sum + (on[signal.key] ? signal.weight : 0), 0)
  const score = riskAt(position, weight)
  const effects = [
    { label: 'Amount above $5', delta: score - riskAt(0, weight) },
    ...SIGNALS.filter(signal => on[signal.key]).map(signal => ({
      label: signal.label, delta: score - riskAt(position, weight - signal.weight),
    })),
  ].sort((a, b) => b.delta - a.delta)
  return (
    <div className="public-score-lab">
      <div>
        <fieldset className="public-score-lab__controls">
          <legend>Payment details</legend>
          <div className="public-score-lab__amount">
            <div className="public-score-lab__amount-label">
              <label htmlFor={amountId}>Payment amount (USD)</label>
              <strong>{money.format(amountFor(position))}</strong>
            </div>
            <input id={amountId} type="range" min="0" max="100" value={position}
              aria-valuetext={money.format(amountFor(position))}
              onChange={event => setPosition(Number(event.target.value))} />
          </div>
          {SIGNALS.map(({ key, label, icon }) => (
            <label key={key} className="public-score-lab__switch">
              <span className="signal-icon"><Icon name={icon} size={19} /></span>
              <span>{label}</span>
              <input type="checkbox" checked={on[key]} onChange={event => setOn({ ...on, [key]: event.target.checked })} />
              <span className="public-score-lab__knob" aria-hidden="true" />
            </label>
          ))}
        </fieldset>
        <details className="public-score-lab__effects">
          <summary>What raised this score?</summary>
          <p>Score increases in percentage points, testing one change at a time.</p>
          <ol>{effects.map(effect => <li key={effect.label}><span>{effect.label}</span><strong>+{(effect.delta * 100).toFixed(1)}</strong></li>)}</ol>
        </details>
      </div>
      <ScoreCurve position={position} onChange={setPosition} signalWeight={weight} />
      <p className="public-score-lab__note">This example uses illustrative weights. The workspace scores payments with each portfolio’s trained models.</p>
    </div>
  )
}
