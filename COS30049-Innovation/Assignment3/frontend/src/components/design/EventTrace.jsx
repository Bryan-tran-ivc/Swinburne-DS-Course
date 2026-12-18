import { useId, useState } from 'react'
import './instruments.css'

/** An ordered event history with a selectable detail panel. Each event needs a stable id. */
export default function EventTrace({ events, label = 'Event history' }) {
  const [selectedId, setSelectedId] = useState(null)
  const detailId = useId()
  const active = events.find(event => event.id === selectedId) || events[events.length - 1]
  if (!active) return <p className="muted">No events recorded.</p>
  return (
    <div className="event-trace">
      <ol aria-label={label}>
        {events.map(event => (
          <li key={event.id}>
            <button type="button" aria-pressed={active.id === event.id} aria-controls={detailId}
              onClick={() => setSelectedId(event.id)}>
              <span className="event-trace__pin" aria-hidden="true" />
              <small>{event.time}</small><strong>{event.title}</strong>
            </button>
          </li>
        ))}
      </ol>
      <div className="event-trace__detail" id={detailId} aria-live="polite">
        <p key={active.id}>{active.detail}</p>
      </div>
    </div>
  )
}
