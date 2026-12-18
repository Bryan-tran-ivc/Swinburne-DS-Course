import { useId, useState } from 'react'
import { exampleTransactions } from './exampleTransactions.js'
import bankEngraving from '../../assets/backgrounds/clearing-house-engraving.svg'
import { PaymentTrails } from './PaperIllustration.jsx'

const WIDTH = 560
const HEIGHT = 318
const merchantX = 208
const firstY = 108
const rowHeight = 35
const rowY = index => firstY + index * rowHeight
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const graphite = '#383735'
const rose = '#967470'
const fraudInk = '#9c3543'

// Each illustration fits the same 24-unit square in the ledger's merchant column.
const merchantDrawings = {
  'Metro fare': 'M6 17V6Q6 3 9 3h6q3 0 3 3v11H6z M6 11h12M12 4v7M9 14h.1m5.8 0h.1M8 18l-3 3m11-3 3 3M7 20h10',
  'Corner market': 'M3 10h18l-3 10H6z M6 10l4-6m8 6-4-6M9 13l1 4m5-4-1 4',
  'Electronics': 'M4 16V5h16v11z M2 17h20l-2 3H4z M10 17h4',
  'Travel booking': 'M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4z M15 8.5v2m0 3v2M6 10h5m-5 4h3',
  'Utility bill': 'M7 4v5m6-5v5M5 9h10v3a5 5 0 0 1-10 0z M10 17v2a2 2 0 0 0 2 2h3a3 3 0 0 0 3-3v-2',
}

export default function TransactionLens({ index, onSelect, descriptionId }) {
  const id = useId()
  const [pointer, setPointer] = useState(null)
  const payment = exampleTransactions[index]
  const isFraud = payment.outcome === 'Confirmed fraud'
  const lastIndex = exampleTransactions.length - 1
  const x = pointer?.index === index ? pointer.x : merchantX
  const y = pointer?.index === index ? pointer.y : rowY(index)

  function inspect(event) {
    const bounds = event.currentTarget.getBoundingClientRect()
    const x = (event.clientX - bounds.left) * WIDTH / bounds.width
    const y = (event.clientY - bounds.top) * HEIGHT / bounds.height
    const row = Math.round((y - firstY) / rowHeight)
    const next = row >= 0 && row <= lastIndex ? row : index
    setPointer({ index: next, x: Math.min(498, Math.max(43, x)), y: Math.min(256, Math.max(44, y)) })
    onSelect(next)
  }

  function step(event) {
    const stops = { ArrowLeft: index - 1, ArrowUp: index - 1, ArrowRight: index + 1, ArrowDown: index + 1, Home: 0, End: lastIndex }
    if (!(event.key in stops)) return
    event.preventDefault()
    setPointer(null)
    onSelect(Math.max(0, Math.min(lastIndex, stops[event.key])))
  }

  return (
      <svg className="transaction-lens" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="slider" tabIndex={0}
        aria-label="Inspect example transactions" aria-valuemin="1" aria-valuemax={exampleTransactions.length}
        aria-valuenow={index + 1} aria-valuetext={payment.id + ', ' + payment.merchant + ', ' + usd.format(payment.amount) + ', ' + payment.outcome}
        aria-describedby={descriptionId} onKeyDown={step} onPointerDown={inspect} onPointerMove={inspect}
        onPointerLeave={() => setPointer(null)}>
        <defs>
          <clipPath id={id + '-glass'}><circle r="39" /></clipPath>
          <clipPath id={id + '-masthead'}><path d="M293 29h212l11 10v25H293Z" /></clipPath>
          <g id={id + '-paper'}>
            <path d="M44 28H507L517 38V275H44Z" fill="#fffdf8" stroke="#a99f94" strokeWidth="1.3" />
            <path d="M45 29H506L516 39V65H45Z" fill="#f3eee5" />
            <image className="transaction-lens__watermark" href={bankEngraving} x="301" y="24" width="132" height="66"
              clipPath={'url(#' + id + '-masthead)'} opacity=".27" />
            <path d="M45 65h471m-10 -36v10h10" fill="none" stroke="#d1c7ba" />
            <g fill={rose}><rect x="58" y="40" width="7" height="7" /><rect x="65" y="47" width="7" height="7" /></g>
            <text x="84" y="53" fill={graphite} fontSize="18" fontWeight="650">Example transactions</text>
            <g stroke="#a69c90" strokeWidth="1.6">{[450, 454, 459, 465, 468, 474, 481, 485, 491, 496, 499].map(x =>
              <path key={x} d={`M${x} 40v13`} />)}</g>
            <g fill="#615e58" fontSize="12" fontWeight="600" letterSpacing=".7">
              <text x="60" y="83">TIME</text><text x="160" y="83">MERCHANT</text><text x="498" y="83" textAnchor="end">USD</text>
            </g>
            {exampleTransactions.map((item, i) => (
              <g key={item.id} transform={`translate(0 ${rowY(i)})`}>
                {i === index && <>
                  <rect x="45" y="-15" width="471" height="34" fill={isFraud ? '#f5e5df' : '#f1eee7'} />
                  <rect x="45" y="-15" width="3" height="34" fill={isFraud ? fraudInk : '#8e8579'} />
                </>}
                <path d="M56 19h448" stroke="#dfd9cf" />
                <text x="60" y="7" className="transaction-lens__time" fontSize="15" fill="#53504b" fontFamily="var(--font-mono)">{item.time}</text>
                <path d={merchantDrawings[item.merchant]} transform="translate(128 -10)" fill="none" stroke="#75675e" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                <text x="160" y="7" className="transaction-lens__merchant" fill={graphite} fontSize="19" fontWeight="600">{item.merchant}</text>
                <text x="498" y="7" className="transaction-lens__sum" fill={graphite} textAnchor="end" fontSize="17" fontFamily="var(--font-mono)">{usd.format(item.amount)}</text>
              </g>
            ))}
          </g>
        </defs>
        <g aria-hidden="true">
          <PaymentTrails transactions={exampleTransactions} rowY={rowY} selected={index} />
          <path d="M51 35H523V281H51Z" fill="#65594a" opacity=".15" />
          <use href={'#' + id + '-paper'} />
          <g transform={`translate(${x} ${y})`} pointerEvents="none">
            <path d="M31 31l35 35" stroke={graphite} strokeWidth="13" strokeLinecap="round" />
            <path d="M42 42l24 24" stroke={rose} strokeWidth="8" strokeLinecap="round" />
            <circle r="40" fill="#fffdfa" />
            <g clipPath={'url(#' + id + '-glass)'}>
              <use href={'#' + id + '-paper'} transform={`scale(1.58) translate(${-x} ${-y})`} />
            </g>
            <circle r="42" fill="none" stroke={graphite} strokeWidth="5" />
            <circle r="39.5" fill="none" stroke="white" strokeWidth="3" />
            <circle r="37.7" fill="none" stroke={isFraud ? fraudInk : rose} strokeWidth="1.3" />
            <path d="M-33 -9a35 35 0 0 1 19 -22" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" />
            {isFraud && (
              <g transform="translate(31 -30)">
                <circle r="10" fill={fraudInk} stroke="white" strokeWidth="2" />
                <path d="M0 -5v6m0 2v.5" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" />
              </g>
            )}
          </g>
        </g>
      </svg>
  )
}
