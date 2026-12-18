import { useId } from 'react'
import { Rosette } from './Rosette.jsx'

const paper = 'var(--color-panel)'
const reverse = 'var(--color-panel-alt)'
const rule = 'var(--color-border-strong)'
const ink = 'var(--color-ink-soft)'

function PaymentCard() {
  return (
    <g>
      <rect width="134" height="80" rx="7" fill={paper} />
      <rect x="3.5" y="3.5" width="127" height="73" rx="5" stroke={rule} strokeWidth=".55" />
      <rect x="13" y="17" width="21" height="15" rx="3" fill={reverse} />
      <path d="M19 17v4l3 2v3l-3 2v4m9-15v4l-3 2v3l3 2v4m-15-8h7m7 0h7" strokeWidth=".8" />
      <Rosette x={97} y={37} r={25} />
      <path d="M14 52h11m4 0h11m4 0h11m4 0h10" strokeWidth="2.4" />
      <path d="M14 65h31m4 0h10m41 0h18" strokeWidth="1" />
    </g>
  )
}

export function OverviewScene() {
  return (
    <>
      <g transform="rotate(9 179 100)">
        <rect x="137" y="28" width="85" height="134" rx="3" fill={reverse} />
        <rect x="134" y="25" width="85" height="134" rx="3" fill={paper} />
        <path d="M143 26v132m9-119h30" />
        <g stroke={rule} strokeWidth=".8">
          <path d="M151 48h59m-59 10h59m-59 13h59m-59 13h59m-59 13h59m-59 13h59m-59 13h59m-59 13h59m-59 13h59M187 58v91" />
        </g>
      </g>
      <g transform="translate(55 78) rotate(-16)">
        <rect width="134" height="80" rx="7" fill={reverse} />
        <path d="M1 14h132v9H1z" fill={ink} stroke="none" />
      </g>
      <g transform="translate(62 88) rotate(-6)"><PaymentCard /></g>
    </>
  )
}

export function CheckScene() {
  const lensId = useId()
  return (
    <>
      <g transform="translate(64 72) rotate(-9)"><PaymentCard /></g>
      <g transform="rotate(-40 171 91)">
        <path d="M167 123h8v15h-8z" fill={reverse} />
        <rect x="163" y="135" width="16" height="50" rx="6" fill={reverse} />
        <path d="M167 145v30m4-30v32m4-32v30" stroke={rule} strokeWidth=".75" />
        <path d="M164 141h14" />
      </g>
      <circle cx="171" cy="91" r="38" fill={reverse} />
      <circle cx="171" cy="91" r="34" fill={paper} />
      <defs><clipPath id={lensId}><circle cx="171" cy="91" r="32" /></clipPath></defs>
      <g clipPath={`url(#${lensId})`}>
        <Rosette x={168} y={88} r={37} />
      </g>
    </>
  )
}

const receiptEdge = 'M0 0h90l10 10v118' + 'l-5 -3 -5 3'.repeat(10) + 'Z'

export function QueueScene() {
  return (
    <>
      <g transform="translate(122 32) rotate(13 50 64)">
        <path d={receiptEdge} fill={reverse} />
        <path d="M81 26h10m-10 9h10m-10 9h10m-10 10h10m-10 9h10" stroke={rule} />
      </g>
      <g transform="translate(112 36) rotate(4 50 64)">
        <path d={receiptEdge} fill={paper} />
        <path d="M9 109h82m-62 7h62" stroke={rule} />
      </g>
      <g transform="translate(88 27) rotate(-11 50 64)">
        <path d={receiptEdge} fill={paper} />
        <path d="M90 0v10h10z" fill={reverse} />
        <path d="M10 13h33" strokeWidth="2.4" />
        <path d="M10 19h20M10 39h27m4 0h7m23 0h16M10 48h17m4 0h14m28 0h14M10 57h31m36 0h10" />
        <path d="M9 29h81m-81 37h81m-81 48h81" stroke={rule} strokeDasharray="2 2" />
        <Rosette x={66} y={90} r={17} />
        <path d="M11 80h19m-19 5h12m-12 9v10m3-10v10m4-10v10m2-10v10m5-10v10m3-10v10" strokeWidth="1.25" />
      </g>
    </>
  )
}

export function MonitorScene() {
  return (
    <g transform="rotate(-6 150 100)">
      <path
        d="M31 82C59 99 78 49 112 49c36 0 51 43 87 43 24 0 44-15 66-28l-2 6 4 4-3 6 4 4-3 6 4 4-3 6 4 4-3 6 4 4-3 6c-22 13-42 28-66 28-36 0-51-43-87-43-34 0-53 50-81 33l2-6-4-4 3-6-4-4 3-6-4-4 3-6-4-4 3-6-4-4z"
        fill={paper}
      />
      <g stroke={rule} strokeWidth=".9" strokeDasharray="2.2 3">
        <path d="m81 63 4 51m73-42 4 51m56-31 4 51" />
      </g>
      <path d="M40 95c12 2 20-9 30-16m-29 26c11 1 16-6 23-11m-23 22c10 1 20-10 30-17M92 63q10-6 19-5" />
      <g transform="rotate(12 131 82)">
        <Rosette x={131} y={82} r={14} />
      </g>
      <path d="M95 86q7-4 14-5m-14 13q6-3 12-4M170 92q15 10 31 10m-31 0q9 6 19 7m-18 5q16 10 32 10M230 93l23-14m-22 22 15-9m-15 17 24-14" />
      <path d="m175 124 .4 6m3-4 .4 6m3-5 .4 6m2-5 .4 6m4-4 .4 6m3-5 .4 6" strokeWidth="1.25" />
    </g>
  )
}
