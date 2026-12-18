import { useId, useState } from 'react'
import { formatNumber, formatPercent } from '../../lib/format.js'
import './score-distribution.css'

// Split contiguous score ranges as close to half the remaining area as possible.
// Each split preserves area in proportion to the exact count, including tiny bins.
function placeTiles(bins, x = 0, y = 0, width = 100, height = 100) {
  if (!bins.length) return []
  if (bins.length === 1) return [{ ...bins[0], x, y, width, height }]
  const total = bins.reduce((sum, bin) => sum + bin.count, 0)
  let split = 1
  let left = bins[0].count
  while (split < bins.length - 1 && Math.abs(left + bins[split].count - total / 2) < Math.abs(left - total / 2)) {
    left += bins[split].count
    split++
  }
  const fraction = left / total
  const first = bins.slice(0, split)
  const rest = bins.slice(split)
  // The plotted rectangle is twice as wide as it is tall.
  if (width * 2 >= height) {
    const cut = width * fraction
    return [...placeTiles(first, x, y, cut, height), ...placeTiles(rest, x + cut, y, width - cut, height)]
  }
  const cut = height * fraction
  return [...placeTiles(first, x, y, width, cut), ...placeTiles(rest, x, y + cut, width, height - cut)]
}

function shareText(count, total) {
  if (count > 0 && count / total < .001) return '<0.1%'
  if (count < total && count / total > .999) return '>99.9%'
  return formatPercent(count / total)
}

export default function ScoreDistribution({ histogram, scored }) {
  const id = useId()
  const [pickedEdge, setPickedEdge] = useState(null)
  const [hoverEdge, setHoverEdge] = useState(null)
  const bins = histogram.bin_edges.map((edge, i, edges) => ({
    edge,
    count: histogram.counts[i],
    label: i + 1 < edges.length ? `${edge}–${edges[i + 1]}×` : `${edge}× and above`,
  }))
  const total = bins.reduce((sum, bin) => sum + bin.count, 0)
  if (!total) return <p className="muted">No payments fall within the displayed score ranges.</p>
  const tiles = placeTiles(bins.filter(bin => bin.count > 0))
  const selected = bins.find(bin => bin.edge === pickedEdge) || tiles.reduce((a, b) => a.count >= b.count ? a : b)
  const inspected = bins.find(bin => bin.edge === hoverEdge) || selected

  function pick(edge) {
    setPickedEdge(edge)
    setHoverEdge(null)
  }

  return (
    <div className="score-distribution">
      <div className="score-distribution__legend">
        <span>Below cutoff</span><span>At or above cutoff</span>
      </div>
      <div className="score-distribution__plot" role="group" aria-label="Payment share by score range"
        onPointerLeave={() => setHoverEdge(null)}>
        {tiles.map(tile => (
          <button type="button" key={tile.edge}
            className={`score-distribution__tile${tile.edge >= 1 ? ' is-flagged' : ''}`}
            style={{
              left: tile.x + '%', top: tile.y + '%', width: tile.width + '%', height: tile.height + '%',
              '--tile-shade': Math.min(.7, (tile.edge < 1 ? tile.edge : Math.log10(tile.edge)) * .7) * 100 + '%',
            }}
            aria-label={`${shareText(tile.count, total)} ${tile.label}, ${formatNumber(tile.count)} ${tile.count === 1 ? 'payment' : 'payments'}`}
            aria-pressed={selected.edge === tile.edge}
            data-inspected={tile.edge === inspected.edge || undefined}
            tabIndex={-1}
            onPointerEnter={event => { if (event.pointerType !== 'touch') setHoverEdge(tile.edge) }}
            onClick={() => pick(tile.edge)}>
            <span aria-hidden="true" className="score-distribution__tile-copy">
              <strong>{shareText(tile.count, total)}</strong><small>{tile.label}</small>
            </span>
          </button>
        ))}
      </div>
      <p className="score-distribution__caption">Block area shows each range’s share of {formatNumber(total)} {total === 1 ? 'payment' : 'payments'}.
        {total < scored && ` ${formatNumber(scored - total)} outside the plotted ranges.`}</p>
      <div className="score-distribution__inspect">
        <div>
          <label htmlFor={id}>Inspect a score range</label>
          <select id={id} className="control" value={selected.edge} onChange={event => pick(Number(event.target.value))}>
            {bins.map(bin => <option key={bin.edge} value={bin.edge}>{bin.label}</option>)}
          </select>
        </div>
        <div className="score-distribution__readout" aria-live="polite" aria-atomic="true">
          <strong>{formatNumber(inspected.count)} {inspected.count === 1 ? 'payment' : 'payments'}</strong>
          <span>{shareText(inspected.count, total)} in the {inspected.label} range</span>
        </div>
      </div>
    </div>
  )
}
