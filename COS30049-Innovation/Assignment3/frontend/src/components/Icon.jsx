/**
 * Icon.jsx - a tiny set of inline SVG icons.
 *
 * Why inline SVG: no icon font or extra dependency to load, and the icons take their
 * colour from the surrounding text (`currentColor`). Icons are decorative by default
 * (hidden from screen readers) because the words next to them carry the meaning; pass
 * `label` when an icon stands alone.
 */

/** SVG path data (24 x 24 grid, stroke style) for each icon name. */
const PATHS = {
  // risk levels: different SHAPES so risk is never shown by colour alone
  high: 'M12 3 2.5 20h19L12 3Zm0 6.5v5m0 3v.01',
  medium: 'M12 2.5 21.5 12 12 21.5 2.5 12 12 2.5Zm0 6v4.5m0 3v.01',
  low: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z',
  // general
  check: 'm4 12.5 5 5L20 6.5',
  close: 'm6 6 12 12M18 6 6 18',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 8v5m0-8.5v.01',
  warning: 'M12 3 2.5 20h19L12 3Zm0 6.5v5m0 3v.01',
  error: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm-3.5 5.5 7 7m0-7-7 7',
  chevronDown: 'm6 9 6 6 6-6',
  chevronUp: 'm6 15 6-6 6 6',
  chevronLeft: 'm15 6-6 6 6 6',
  chevronRight: 'm9 6 6 6-6 6',
  sort: 'm8 9 4-4 4 4M8 15l4 4 4-4',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm5 12 4.5 4.5',
  upload: 'M12 16V4m0 0L7 9m5-5 5 5M4 20h16',
  download: 'M12 4v12m0 0 5-5m-5 5-5-5M4 20h16',
  refresh: 'M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7',
  inbox: 'M3 13l3-8h12l3 8v6H3v-6Zm0 0h5l1.5 2.5h5L16 13h5',
  book: 'M3 5c3-1 6-1 9 1 3-2 6-2 9-1v14c-3-1-6-1-9 1-3-2-6-2-9-1V5Zm9 1v14',
  menu: 'M4 6h16M4 12h16M4 18h16',
  device: 'M8 2.5h8a2 2 0 0 1 2 2v15a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2v-15a2 2 0 0 1 2-2Zm2.5 3h3m-2.5 13h2',
  globe: 'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0Zm0 0h18M12 3c5 5 5 13 0 18-5-5-5-13 0-18Z',
  night: 'M20.3 14.7A8.7 8.7 0 0 1 9.3 3.7a8.7 8.7 0 1 0 11 11Z',
  // navigation
  overview: 'M4 13h6V4H4v9Zm10 7h6V4h-6v16ZM4 20h6v-4H4v4Z',
  library: 'M3 3h8v8H3zM15 3h6v8h-6zM3 15h8v6H3zM15 15h6v6h-6z',
  check_payment: 'M3 6h18v12H3V6Zm0 4h18M7 15h3',
  monitor: 'M3 12h4l3-8 4 16 3-8h4',
  queue: 'M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01',
  thresholds: 'M4 7h10m4 0h2M4 17h2m4 0h10M14 4v6m-8 4v6',
  models: 'M5 20V10m7 10V4m7 16v-7',
  chat: 'M4 5h16v11H10l-5 4v-4H4V5Zm4 5.5h.01m3.99 0h.01m3.99 0h.01',
  send: 'M5 12h13M13 6l6 6-6 6',
  // account
  user: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM4.5 20.5a7.5 7.5 0 0 1 15 0',
  people: 'M9 4a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7ZM2 20a7 7 0 0 1 14 0m0-15a3 3 0 0 1 0 6m2 3a6 6 0 0 1 4 6',
  logout: 'M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10',
}

/**
 * Draw one icon.
 * @param {object} props
 * @param {keyof PATHS} props.name - which icon to draw
 * @param {number} [props.size=18] - width and height in pixels
 * @param {string} [props.label] - accessible name; when omitted the icon is hidden from screen readers
 * @param {string} [props.className] - extra CSS classes
 * @returns {JSX.Element}
 */
export default function Icon({ name, size = 18, label, className = '' }) {
  const path = PATHS[name] || PATHS.info
  const a11y = label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': 'true' }
  return (
    <svg
      className={`icon ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      focusable="false"
      {...a11y}
    >
      <path d={path} />
    </svg>
  )
}
