import { useId } from 'react'
import './paper-illustration.css'

// Each trace meets the same row the magnifier is inspecting.
export function PaymentTrails({ transactions, rowY, selected }) {
  const middle = (transactions.length - 1) / 2
  const ink = useId()
  return (
    <g className="payment-trails" aria-hidden="true" fill="none" stroke="currentColor">
      <defs>
        <linearGradient id={ink} gradientUnits="userSpaceOnUse" x1="-14" x2="760">
          <stop stopColor="var(--public-red)" stopOpacity="0" />
          <stop offset=".08" stopColor="var(--public-red)" />
          <stop offset=".70" stopColor="var(--public-red)" />
          <stop offset="1" stopColor="var(--public-red)" stopOpacity="0" />
        </linearGradient>
      </defs>
      {transactions.map((payment, i) => {
        const y = rowY(i)
        const spread = (i - middle) * 19
        return (
          <g key={payment.id} data-active={i === selected || undefined}>
            <path stroke={'url(#' + ink + ')'} d={`M-14 ${y + spread} C12 ${y + spread} 10 ${y} 35 ${y} H44
              M517 ${y} H527 C548 ${y} 548 ${y + spread} 572 ${y + spread} H760`} />
            <circle cx="531" cy={y} r={i === selected ? 3.8 : 2.2} />
          </g>
        )
      })}
    </g>
  )
}

export function DraftingGuides({ detail }) {
  const id = useId()
  return (
    <div className="drafting-guides" aria-hidden="true">
      <span className="drafting-guides__drawing" style={{ opacity: 1 - detail / 100 }} />
      <svg viewBox="0 0 560 318" preserveAspectRatio="none" fill="none" focusable="false">
        <defs>
          <pattern id={id + '-ticks'} width="20" height="10" patternUnits="userSpaceOnUse">
            <path d="M0 0v9m5-9v3m5-3v5m5-5v3" />
          </pattern>
        </defs>
        <path d="M0 -12h560" />
        <rect x="0" y="-10" width="560" height="9" fill={'url(#' + id + '-ticks)'} stroke="none" />
        <path d="M-10 12V-1H4M557 -1h12v13M569 307v12h-12M4 319h-14v-12" />
      </svg>
    </div>
  )
}
