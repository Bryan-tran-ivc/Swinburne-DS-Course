/**
 * Spinner.jsx - a rotating ring for "working on it" states.
 *
 * The visible ring is decorative; the label is announced by screen readers through
 * role="status". With prefers-reduced-motion the ring stops rotating (see tokens.css)
 * and the text label still tells the user what is happening.
 */

/**
 * @param {object} props
 * @param {string} [props.label='Loading'] - text read out to screen readers
 * @param {boolean} [props.showLabel=false] - also show the label next to the ring
 * @returns {JSX.Element}
 */
export default function Spinner({ label = 'Loading', showLabel = false }) {
  return (
    <span className="spinner-wrap" role="status">
      <span className="spinner" aria-hidden="true" />
      <span className={showLabel ? 'spinner__label' : 'visually-hidden'}>{label}</span>
    </span>
  )
}
