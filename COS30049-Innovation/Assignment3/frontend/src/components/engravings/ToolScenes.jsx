import { Rosette } from './Rosette.jsx'

const paper = 'var(--color-panel)'
const backing = 'var(--color-panel-alt)'
const line = 'var(--color-muted)'

/** A shallow metal pan with three fine suspension wires. */
function ScalePan({ x, y }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <circle r="2" fill={paper} />
      <path d="m-1 2-23 46M0 3v45M1 2l23 46" stroke={line} strokeWidth=".9" />
      <path d="M-25 47Q0 58 25 47Q19 63 0 63T-25 47Z" fill={backing} />
      <path d="M-20 51Q0 59 20 51m-31 6q11 4 22 0" stroke={line} strokeWidth=".7" />
    </g>
  )
}

export function ThresholdScene() {
  return (
    <g>
      <path d="m147 49-1 98h9l-2-98Z" fill={backing} />
      <path d="M92 69q19-2 42-12l16-8 18-1q22 0 41-9l2 4q-14 10-44 11l-16 1-16 8q-22 9-43 10Z" fill={paper} />
      <ScalePan x={93} y={71} />
      <ScalePan x={209} y={42} />
      <circle cx="150" cy="51" r="4.5" fill={paper} />
      <path d="M142 144q0-8 8-10 8 2 8 10l2 10h-20Z" fill={backing} />
      <path d="m123 154 17-6h20l17 6v4h-54Z" fill={paper} />
      <path d="m113 164 10-6h54l10 6v4h-74Z" fill={backing} />
      <circle cx="150" cy="115" r="20" fill={paper} />
      <Rosette x={150} y={115} r={16} />
      <circle cx="150" cy="115" r="10" fill={paper} />
      <path d="M141.5 115h2m.7-6.5 1.5 1.5m4.3-3.5v2m6 0-1.5 1.5m4 5h-2m-6.5 0 4-4" strokeWidth=".9" />
      <circle cx="150" cy="115" r="1.3" fill={line} />
    </g>
  )
}

/** A seal and a contact chip keep the payment cards legible at small sizes. */
function EngravedCard({ transform, seal = 21, sheet = paper }) {
  return (
    <g transform={transform}>
      <rect width="132" height="82" rx="8" fill={sheet} />
      <rect x="4" y="4" width="124" height="74" rx="5" stroke={line} strokeWidth=".6" />
      <Rosette x={31} y={35} r={seal} />
      <rect x="92" y="17" width="19" height="14" rx="3" fill={backing} />
      <path d="M96 17v4l3 2v3l-3 2v3m11-14v4l-3 2v3l3 2v3m-15-7h7m5 0h7" strokeWidth=".65" />
      <path d="M13 62h30m4 0h12m23 0h28" strokeWidth="1.7" />
      <path d="M13 68h20m6 0h8m35 0h14" stroke={line} strokeWidth=".75" />
    </g>
  )
}

export function ModelsScene() {
  return (
    <g>
      <EngravedCard transform="rotate(-29 144 154) translate(85 53)" seal={17} sheet={backing} />
      <EngravedCard transform="rotate(-9 144 154) translate(85 61)" seal={19} />
      <EngravedCard transform="rotate(12 144 154) translate(85 71)" />
    </g>
  )
}

export function AccountScene() {
  return (
    <g transform="rotate(-9 150 103)">
      <path d="m147 56-7-22 5-5 8 25m-7 1 5-32 5 1-5 31" fill={backing} />
      <rect x="67" y="54" width="167" height="104" rx="8" fill={backing} />
      <rect x="64" y="50" width="167" height="104" rx="8" fill={paper} />
      <path d="M73 69h149m-149 70h149" stroke={line} strokeWidth=".7" />
      <rect x="135" y="56" width="25" height="4" rx="2" fill={backing} />
      <Rosette x={106} y={103} r={30} />
      <ellipse cx="106" cy="103" rx="15.5" ry="19" fill={backing} />
      <ellipse cx="106" cy="103" rx="12.5" ry="16" stroke={line} strokeWidth=".65" />
      <path d="M147 83h48" strokeWidth="2.6" />
      <path d="M147 94h61m-61 8h46m-46 8h56" stroke={line} />
      <path d="M148 120v9m3-9v9m4-9v9m2-9v9m5-9v9m3-9v9m5-9v9m3-9v9m4-9v9m3-9v9m5-9v9" />
      <path d="M75 145h23m6 0h11m82 0h20" stroke={line} strokeWidth=".75" />
    </g>
  )
}

export function GuideScene() {
  return (
    <g transform="rotate(-7 150 105)">
      <path d="M52 57q45-11 98 7 39-20 92-12l2 104q-49-8-92 10-48-15-98-6Z" fill={backing} />
      <path d="M55 52q50-10 94 8 46-18 89-12l2 103q-44-8-88 11-50-16-96-8Z" fill={paper} />
      <path d="M59 46q48-9 90 9 47-17 85-12l2 103q-43-5-84 12-47-16-93-8Z" fill={paper} />
      <path d="m149 55 3 103m-7-103 3 100m6-100 2 99" stroke={line} strokeWidth=".75" />
      <Rosette x={103} y={91} r={23} />
      <path d="M76 122q26-3 54 4m-54 3q18-2 38 2" strokeWidth="1" />
      <path d="M164 73q23-9 44-9" strokeWidth="2.2" />
      <path d="M164 85q26-9 53-8m-53 17q26-9 53-8m-53 17q26-9 53-8m-53 17q19-7 36-7m-36 20q27-10 53-8" stroke={line} />
      <path d="M208 44q5-1 10-1l1 34-5-4-5 5Z" fill={backing} />
    </g>
  )
}

/** Four engraved medallions joined by a dotted line: the team, one per part of the pipeline. */
export function TeamScene() {
  const seals = [[72, 118, 21], [124, 82, 24], [178, 118, 21], [230, 82, 24]]
  return (
    <g>
      <path d="M72 118 124 82 178 118 230 82" stroke={line} strokeWidth=".9" strokeDasharray="1.5 3.5" />
      {seals.map(([x, y, r]) => (
        <g key={x}>
          <circle cx={x} cy={y} r={r + 6} fill={paper} />
          <circle cx={x} cy={y} r={r + 6} stroke={line} strokeWidth=".6" />
          <Rosette x={x} y={y} r={r} />
        </g>
      ))}
      <path d="M58 158h172m-150 9h128" stroke={line} strokeWidth=".7" />
    </g>
  )
}

export function MissingScene() {
  return <EngravedCard transform="translate(218 115) rotate(19) scale(.6)" />
}

export function StyleScene() {
  return (
    <g>
      <g transform="rotate(-8 142 93)">
        <path d="M77 41h125l10 10v103H77Z" fill={paper} />
        <path d="m202 41 10 10h-10Z" fill={backing} />
        <path d="M88 64h109M88 105h109M88 119h103" stroke={line} strokeWidth=".65" strokeDasharray="2 3" />
        <path d="m94 105 15-40h7l15 40h-6l-4-11h-19l-4 11Zm10-16h15l-7.5-20Z" fill="var(--color-ink-soft)" stroke="none" fillRule="evenodd" />
        <Rosette x={168} y={85} r={19} />
        <path d="M88 130h46m6 0h10m-62 7h30m7 0h10" strokeWidth=".9" />
      </g>
      <g transform="rotate(15 153 139)">
        <rect x="66" y="131" width="173" height="21" rx="2" fill={backing} />
        {Array.from({ length: 27 }, (_, i) => (
          <path key={i} d={`M${83 + i * 5.5} 131v${i % 5 === 0 ? 11 : 5}`} strokeWidth=".85" />
        ))}
        <circle cx="73" cy="142" r="2" fill={paper} />
      </g>
    </g>
  )
}
