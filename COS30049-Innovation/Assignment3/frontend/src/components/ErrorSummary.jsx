/**
 * ErrorSummary.jsx - the box at the top of a form that lists every problem and links
 * each one to its field.
 *
 * Why: with a long form, an error next to a field far down the page is easy to miss,
 * and screen-reader users need to hear that submission failed. The summary receives
 * keyboard focus when it appears, so its content is read out, and each link moves
 * focus to the field with the problem.
 */
import { useEffect, useRef } from 'react'
import Icon from './Icon.jsx'

/**
 * Move focus to a form control by its id. Used by the summary links.
 * @param {string} id
 */
function focusField(id) {
  const element = document.getElementById(id)
  if (element) {
    element.scrollIntoView({ block: 'center' })
    element.focus()
  }
}

/**
 * @param {object} props
 * @param {Array<{field?: string|null, id?: string, label?: string, message: string}>} props.errors
 *        problems to list; `id` is the DOM id of the field to link to (omit for a general message)
 * @param {string} [props.title] - heading; defaults to "N problems need attention"
 * @param {number} [props.focusToken=0] - increase this on every failed submit to pull focus to
 *        the summary (0 = never focus, for a static example); it re-focuses even if the list is unchanged
 * @returns {JSX.Element|null} nothing when there are no errors
 */
export default function ErrorSummary({ errors, title, focusToken = 0 }) {
  const ref = useRef(null)
  const count = errors.length

  useEffect(() => {
    // focusToken 0 means "not a failed submit yet" (e.g. a static example), so do not steal focus.
    if (count > 0 && focusToken > 0 && ref.current) ref.current.focus()
  }, [count, focusToken])

  if (count === 0) return null
  const heading = title || (count === 1 ? '1 problem needs attention' : `${count} problems need attention`)

  return (
    <div className="error-summary" role="alert" tabIndex={-1} ref={ref}>
      <h2 className="error-summary__title">
        <Icon name="error" size={20} />
        <span>{heading}</span>
      </h2>
      <ul className="error-summary__list">
        {errors.map((item, index) => (
          <li key={`${item.field || 'general'}-${index}`}>
            {item.id ? (
              <a
                href={`#${item.id}`}
                onClick={(event) => {
                  event.preventDefault()
                  focusField(item.id)
                }}
              >
                {item.message}
              </a>
            ) : (
              item.message
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
