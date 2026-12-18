import { formatPercent } from '../../lib/format.js'
import './instruments.css'

/** Paired rates share a fixed 0–100% axis, even when the two values coincide. */
export default function MetricRange({ rows, firstLabel, secondLabel }) {
  return (
    <div className="metric-range">
      <div className="metric-range__legend">
        <span><i className="metric-range__dot" />{firstLabel}</span>
        <span><i className="metric-range__square" />{secondLabel}</span>
      </div>
      <ul>
        {rows.map(({ label, first, second }) => {
          const hasFirst = Number.isFinite(first) && first >= 0 && first <= 1
          const hasSecond = Number.isFinite(second) && second >= 0 && second <= 1
          return (
            <li key={label}>
              <div className="metric-range__values">
                <strong>{label}</strong>
                <span><span className="visually-hidden">{firstLabel} </span>{hasFirst ? formatPercent(first, 1) : 'Unreported'} <b aria-hidden="true">→</b> <span className="visually-hidden">{secondLabel} </span>{hasSecond ? formatPercent(second, 1) : 'Unreported'}</span>
              </div>
              <div className="metric-range__track" aria-hidden="true">
                {hasFirst && hasSecond && <span className="metric-range__join" style={{ left: Math.min(first, second) * 100 + '%', width: Math.abs(first - second) * 100 + '%' }} />}
                {hasFirst && <i className="metric-range__point metric-range__dot" style={{ left: first * 100 + '%' }} />}
                {hasSecond && <i className="metric-range__point metric-range__square" style={{ left: second * 100 + '%' }} />}
              </div>
            </li>
          )
        })}
      </ul>
      <div className="metric-range__axis" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div>
    </div>
  )
}
