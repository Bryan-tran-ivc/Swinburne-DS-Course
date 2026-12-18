/**
 * DataTable.jsx - a sortable table with row click, loading skeleton and empty state.
 *
 * Two sorting modes:
 *  - Controlled (server-side sorting, e.g. the review queue): pass `sort` and
 *    `onSortChange`. The table only shows the arrow and reports clicks; the parent
 *    asks the API for the sorted page.
 *  - Uncontrolled (small lists held in memory): omit `sort`; the table sorts `rows`
 *    itself using each column's `sortValue` (or `row[column.key]`).
 *
 * Accessibility: a real <table> with a caption, <th scope="col">, `aria-sort` on the
 * sorted column, header buttons for sorting, and rows that can be clicked also work
 * with Enter or Space. A wide table scrolls inside its own box so the page itself
 * never scrolls sideways.
 */
import { useMemo, useState } from 'react'
import EmptyState from './EmptyState.jsx'
import Icon from './Icon.jsx'
import Skeleton from './Skeleton.jsx'

/**
 * @typedef {object} Column
 * @property {string} key - unique id; also the default field to read from each row
 * @property {string} header - header text
 * @property {(row: object) => import('react').ReactNode} [render] - custom cell content
 * @property {boolean} [sortable=false] - show a sort button in the header
 * @property {(row: object) => string|number} [sortValue] - value used for client-side sorting
 * @property {'left'|'right'} [align='left'] - right-align numbers
 */

/**
 * @param {object} props
 * @param {string} props.caption - describes the table for screen readers (visually hidden)
 * @param {Column[]} props.columns
 * @param {object[]} props.rows
 * @param {string|((row: object) => string|number)} [props.rowKey='id'] - field name or function giving a unique key
 * @param {(row: object) => void} [props.onRowClick] - makes rows clickable and keyboard-activatable
 * @param {{key: string, order: 'asc'|'desc'}|null} [props.sort] - controlled sort state
 * @param {(sort: {key: string, order: 'asc'|'desc'}) => void} [props.onSortChange]
 * @param {boolean} [props.loading=false] - show skeleton rows instead of data
 * @param {string} [props.emptyTitle='Nothing to show']
 * @param {string} [props.emptyMessage]
 * @param {import('react').ReactNode} [props.emptyAction]
 * @returns {JSX.Element}
 */
export default function DataTable({
  caption,
  columns,
  rows,
  rowKey = 'id',
  onRowClick,
  onRowShortcut,
  sort,
  onSortChange,
  loading = false,
  emptyTitle = 'Nothing to show',
  emptyMessage,
  emptyAction,
}) {
  const controlled = sort !== undefined
  const [internalSort, setInternalSort] = useState(null)
  const activeSort = controlled ? sort : internalSort

  // Client-side sorting only happens in uncontrolled mode.
  const shownRows = useMemo(() => {
    if (controlled || !internalSort) return rows
    const column = columns.find((c) => c.key === internalSort.key)
    if (!column) return rows
    const valueOf = column.sortValue || ((row) => row[column.key])
    const direction = internalSort.order === 'asc' ? 1 : -1
    return [...rows].sort((a, b) => {
      const x = valueOf(a)
      const y = valueOf(b)
      if (x === y) return 0
      if (x === null || x === undefined) return 1 // empty values always last
      if (y === null || y === undefined) return -1
      return (x < y ? -1 : 1) * direction
    })
  }, [rows, columns, controlled, internalSort])

  /** Toggle the sort order of a column (first click: ascending). */
  function handleSort(key) {
    const order = activeSort && activeSort.key === key && activeSort.order === 'asc' ? 'desc' : 'asc'
    const next = { key, order }
    if (controlled) onSortChange(next)
    else {
      setInternalSort(next)
      if (onSortChange) onSortChange(next)
    }
  }

  const keyOf = typeof rowKey === 'function' ? rowKey : (row) => row[rowKey]

  if (!loading && rows.length === 0) {
    return <EmptyState title={emptyTitle} message={emptyMessage} action={emptyAction} />
  }

  return (
    <div className="table-scroll" aria-busy={loading || undefined}>
      <table className="table">
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => {
              const isSorted = activeSort && activeSort.key === column.key
              const ariaSort = isSorted ? (activeSort.order === 'asc' ? 'ascending' : 'descending') : column.sortable ? 'none' : undefined
              return (
                <th key={column.key} scope="col" aria-sort={ariaSort} className={column.align === 'right' ? 'table__right' : undefined}>
                  {column.sortable ? (
                    <button type="button" className="table__sort" onClick={() => handleSort(column.key)}>
                      <span>{column.header}</span>
                      <Icon name={isSorted ? (activeSort.order === 'asc' ? 'chevronUp' : 'chevronDown') : 'sort'} size={14} />
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {loading
            ? Array.from({ length: 5 }, (_, index) => (
                <tr key={`skeleton-${index}`}>
                  {columns.map((column) => (
                    <td key={column.key}>
                      <Skeleton height="1rem" />
                    </td>
                  ))}
                </tr>
              ))
            : shownRows.map((row) => (
                <tr
                  key={keyOf(row)}
                  className={onRowClick ? 'table__row--clickable' : undefined}
                  tabIndex={onRowClick ? 0 : undefined}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  onKeyDown={
                    onRowClick
                      ? (event) => {
                          if (event.target !== event.currentTarget || event.ctrlKey || event.metaKey || event.altKey) return
                          if (onRowShortcut && ['a','d','?','j','k'].includes(event.key.toLowerCase())) {
                            event.preventDefault()
                            if (event.repeat) return
                            const key = event.key.toLowerCase()
                            if (key === 'j') event.currentTarget.nextElementSibling?.focus()
                            else if (key === 'k') event.currentTarget.previousElementSibling?.focus()
                            else onRowShortcut(key, row)
                            return
                          }
                          if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault()
                            onRowClick(row)
                          } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                            // Move between rows with the arrow keys, so a long list needs one Tab stop's worth of effort.
                            event.preventDefault()
                            const sibling = event.key === 'ArrowDown' ? event.currentTarget.nextElementSibling : event.currentTarget.previousElementSibling
                            if (sibling instanceof HTMLElement) sibling.focus()
                          }
                        }
                      : undefined
                  }
                >
                  {columns.map((column) => (
                    <td key={column.key} className={column.align === 'right' ? 'table__right num' : undefined}>
                      {column.render ? column.render(row) : row[column.key]}
                    </td>
                  ))}
                </tr>
              ))}
        </tbody>
      </table>
    </div>
  )
}
