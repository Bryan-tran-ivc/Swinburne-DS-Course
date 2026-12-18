/**
 * Button.jsx - the app's button, with the four looks used in the design.
 *
 *   primary    black, filled   - the main action of a view (one per area)
 *   secondary  white, outlined - other actions
 *   ghost      text only       - low-emphasis actions such as "Cancel"
 *   danger     outlined in red - destructive actions such as "Delete" (red text and an icon,
 *              never filled, because filled red is reserved for High risk)
 *
 * It is a real <button> (or a router <Link> when `to` is given), so keyboard and
 * screen-reader behaviour comes for free. While `loading` the button is disabled and
 * shows a spinner, which prevents double submits.
 */
import { Link } from 'react-router-dom'
import Icon from './Icon.jsx'

/**
 * @param {object} props
 * @param {'primary'|'secondary'|'ghost'|'danger'} [props.variant='secondary']
 * @param {'md'|'sm'} [props.size='md']
 * @param {boolean} [props.loading=false] - show a spinner and disable the button
 * @param {string} [props.icon] - name of an Icon to show before the label
 * @param {string} [props.to] - if set, render a router link styled as a button
 * @param {'button'|'submit'|'reset'} [props.type='button'] - defaults to "button" so it never submits a form by accident
 * @param {boolean} [props.disabled]
 * @param {string} [props.className]
 * @param {import('react').ReactNode} props.children - label
 * @returns {JSX.Element}
 */
export default function Button({
  variant = 'secondary',
  size = 'md',
  loading = false,
  icon,
  to,
  type = 'button',
  disabled = false,
  className = '',
  children,
  ...rest
}) {
  const classes = `btn btn--${variant} btn--${size} ${className}`.trim()
  const content = (
    <>
      {loading ? <span className="spinner spinner--inline" aria-hidden="true" /> : icon ? <Icon name={icon} /> : null}
      <span>{children}</span>
    </>
  )

  if (to) {
    return (
      <Link to={to} className={classes} {...rest}>
        {content}
      </Link>
    )
  }
  return (
    <button type={type} className={classes} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {content}
    </button>
  )
}
