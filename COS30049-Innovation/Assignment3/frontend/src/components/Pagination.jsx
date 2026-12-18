/**
 * Pagination.jsx - Previous / page numbers / Next controls for a paged list.
 *
 * Matches the API: pages start at 1, and the list response gives `total`, `page` and
 * `page_size`. The component only reports the page the user wants; the parent fetches it.
 */
import Icon from './Icon.jsx'

/**
 * Pick which page numbers to show: always the first and last, and a window around the
 * current page, with null for a gap ("...").
 * @param {number} page - current page (1-based)
 * @param {number} pageCount - total pages
 * @returns {Array<number|null>}
 */
function visiblePages(page, pageCount) {
  const wanted = new Set([1, pageCount, page - 1, page, page + 1])
  const pages = [...wanted].filter((n) => n >= 1 && n <= pageCount).sort((a, b) => a - b)
  const out = []
  pages.forEach((n, index) => {
    if (index > 0 && n - pages[index - 1] > 1) out.push(null)
    out.push(n)
  })
  return out
}

/**
 * @param {object} props
 * @param {number} props.page - current page, starting at 1
 * @param {number} props.pageSize - rows per page
 * @param {number} props.total - total rows across all pages
 * @param {(page: number) => void} props.onPageChange - called with the requested page
 * @returns {JSX.Element|null} nothing when there are no rows
 */
export default function Pagination({ page, pageSize, total, onPageChange }) {
  if (total <= 0) return null
  const pageCount = Math.max(1, Math.ceil(total / pageSize))
  const first = (page - 1) * pageSize + 1
  const last = Math.min(total, page * pageSize)

  return (
    <nav className="pagination" aria-label="Pagination">
      <p className="pagination__summary" aria-live="polite">
        Showing {first}&ndash;{last} of {total}
      </p>
      <ul className="pagination__list">
        <li>
          <button type="button" className="pagination__button" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
            <Icon name="chevronLeft" size={16} />
            <span>Previous</span>
          </button>
        </li>
        {visiblePages(page, pageCount).map((n, index) =>
          n === null ? (
            <li key={`gap-${index}`} className="pagination__gap" aria-hidden="true">
              &hellip;
            </li>
          ) : (
            <li key={n}>
              <button
                type="button"
                className={`pagination__button ${n === page ? 'pagination__button--current' : ''}`.trim()}
                aria-current={n === page ? 'page' : undefined}
                aria-label={`Page ${n}`}
                onClick={() => onPageChange(n)}
              >
                {n}
              </button>
            </li>
          ),
        )}
        <li>
          <button type="button" className="pagination__button" disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>
            <span>Next</span>
            <Icon name="chevronRight" size={16} />
          </button>
        </li>
      </ul>
    </nav>
  )
}
