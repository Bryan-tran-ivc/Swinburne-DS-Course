/**
 * Skeleton.jsx - a grey placeholder block shown while data loads.
 *
 * It keeps the layout from jumping when the real content arrives. It is hidden from
 * screen readers; the surrounding view should announce loading with a Spinner or
 * an aria-busy region.
 */

/**
 * @param {object} props
 * @param {string} [props.width='100%'] - any CSS width
 * @param {string} [props.height='1rem'] - any CSS height
 * @param {string} [props.className]
 * @returns {JSX.Element}
 */
export default function Skeleton({ width = '100%', height = '1rem', className = '' }) {
  return <span className={`skeleton ${className}`.trim()} style={{ width, height }} aria-hidden="true" />
}
