// The same woven security seal appears on the sign-in card and the payment receipt.
const angles = Array.from({ length: 36 }, (_, index) => index * 5)

export function Rosette({ x, y, r = 32 }) {
  return (
    <g transform={`translate(${x} ${y})`} fill="none" stroke="var(--color-muted)" strokeWidth={r / 50}>
      {angles.map((angle) => <ellipse key={angle} rx={r * .44} ry={r} transform={`rotate(${angle})`} />)}
      <circle r={r * .4} fill="var(--color-panel-alt)" />
      <circle r={r * .33} stroke="var(--color-border-strong)" />
    </g>
  )
}
