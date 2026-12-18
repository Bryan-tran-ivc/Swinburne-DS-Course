/**
 * Panel.jsx - the white card that groups related content on the light grey page.
 *
 * It renders a <section> labelled by its title, so screen-reader users can jump
 * between panels by landmark. Use `actions` for buttons that belong to the panel
 * header (for example "Download PNG").
 */
import { useId } from 'react'

/**
 * A titled white panel.
 * @param {object} props
 * @param {string} [props.title] - heading text; leave out for an untitled panel
 * @param {string} [props.subtitle] - small grey line under the title
 * @param {import('react').ReactNode} [props.actions] - controls shown on the right of the header
 * @param {1|2|3} [props.headingLevel=2] - which heading element to use (h2 by default)
 * @param {string} [props.className] - extra CSS classes
 * @param {import('react').ReactNode} props.children - panel body
 * @returns {JSX.Element}
 */
export default function Panel({ title, subtitle, actions, headingLevel = 2, className = '', children }) {
  const titleId = useId()
  const Heading = `h${headingLevel}`
  return (
    <section className={`panel ${className}`.trim()} aria-labelledby={title ? titleId : undefined}>
      {(title || actions) && (
        <header className="panel__header">
          <div className="panel__heading">
            {title && (
              <Heading id={titleId} className="panel__title">
                {title}
              </Heading>
            )}
            {subtitle && <p className="panel__subtitle">{subtitle}</p>}
          </div>
          {actions && <div className="panel__actions">{actions}</div>}
        </header>
      )}
      <div className="panel__body">{children}</div>
    </section>
  )
}
