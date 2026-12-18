import { Rosette } from '../../components/engravings/Rosette.jsx'
const TORN_EDGE = 'l-5 -3 -5 3'.repeat(13)

export default function ReceiptEngraving({ riskLevel }) {
  return (
    <svg
      className="receipt-engraving" viewBox="0 0 300 224" width="300"
      style={{ display: 'block', maxWidth: '100%', height: 'auto' }}
      fill="none" aria-hidden="true" focusable="false"
    >
      <circle cx="152" cy="112" r="99" stroke="var(--color-border-strong)" strokeDasharray="1 4" strokeLinecap="round" />
      <g transform="rotate(-12 150 112)" strokeLinecap="round" strokeLinejoin="round">
        <path
          d={`M85 24h118l12 13v160${TORN_EDGE}Z`}
          fill="var(--color-panel-alt)" stroke="var(--color-ink-soft)"
        />
        <path d="m203 24 12 13h-12z" fill="var(--color-border)" stroke="var(--color-ink-soft)" />
        <g stroke="var(--color-ink-soft)">
          <path d="M99 41h51" strokeWidth="2.7" />
          <path d="M99 48h30M99 75h28m3 0h15m33 0h22M99 85h46m39 0h16M99 95h23m4 0h10m47 0h17" />
        </g>
        <g stroke="var(--color-border-strong)" strokeWidth=".8">
          <path d="M99 61h101M99 107h101" />
          <path d="M91 182h118" strokeDasharray="2 3" />
        </g>
        <Rosette x={166} y={145} r={32} />
        <path d="M99 124h29m-29 5h18" stroke="var(--color-ink-soft)" />
        <path d="M99 153v14m3-14v14m4-14v14m2-14v14m4-14v14m5-14v14m3-14v14m4-14v14" stroke="var(--color-ink-soft)" strokeWidth="1.6" />
        {riskLevel === 'high' && <path d="M180 24h8v15l-4-3-4 3z" fill="var(--color-risk-high)" />}
      </g>
    </svg>
  )
}
