import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  CheckCircle2,
  GitBranch,
  Route,
  ScrollText,
  ShieldCheck,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { useEvents } from '../hooks/useApiResources'
import {
  confidencePercent,
  eventLabel,
  eventTone,
  formatTimestamp,
  humanise,
  pluralise,
  priorityTone,
} from '../utils'

type EventFilter = 'all' | 'ticket_processed' | 'ticket_reviewed' | 'ticket_overridden'

const filters: Array<[EventFilter, string]> = [
  ['all', 'All events'],
  ['ticket_processed', 'Processed'],
  ['ticket_reviewed', 'Reviewed'],
  ['ticket_overridden', 'Overridden'],
]

function eventIcon(event: string) {
  if (event === 'ticket_reviewed') return <CheckCircle2 size={16} aria-hidden="true" />
  if (event === 'ticket_overridden') return <GitBranch size={16} aria-hidden="true" />
  return <Route size={16} aria-hidden="true" />
}

export default function EventsPage() {
  const events = useEvents()
  const [event, setEvent] = useState<EventFilter>('all')
  const [query, setQuery] = useState('')

  const counts = useMemo<Record<EventFilter, number>>(() => {
    const records = events.data?.events ?? []
    return {
      all: records.length,
      ticket_processed: records.filter((item) => item.event === 'ticket_processed')
        .length,
      ticket_reviewed: records.filter((item) => item.event === 'ticket_reviewed')
        .length,
      ticket_overridden: records.filter(
        (item) => item.event === 'ticket_overridden',
      ).length,
    }
  }, [events.data])

  const visible = useMemo(() => {
    const records = events.data?.events ?? []
    const needle = query.trim().toLowerCase()
    return [...records]
      .filter((item) => event === 'all' || item.event === event)
      .filter((item) => {
        if (!needle) return true
        return [
          item.ticket_id,
          item.department ?? '',
          item.new_department ?? '',
          item.reviewer ?? '',
          item.event,
        ]
          .join(' ')
          .toLowerCase()
          .includes(needle)
      })
      .reverse()
  }, [event, events.data, query])

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Audit trail"
        title="Every decision leaves a trace."
        description="Processing, review and override events are recorded as structured rows. The log stores ticket identifiers and routing outcomes, never the request text."
        action={
          <Link to="/queue" className="button button-secondary">
            <ShieldCheck size={15} />
            Review queue
          </Link>
        }
      />

      {events.data ? (
        <>
          <section className="stats-strip" aria-label="Audit event counts">
            <div className="stat">
              <span>Total events</span>
              <strong>{counts.all}</strong>
              <em>Newest first</em>
            </div>
            <div className="stat">
              <span>Processed</span>
              <strong>{counts.ticket_processed}</strong>
              <em>Initial classifier runs</em>
            </div>
            <div className="stat">
              <span>Reviewed</span>
              <strong>{counts.ticket_reviewed}</strong>
              <em>Human resolutions</em>
            </div>
            <div className="stat">
              <span>Overridden</span>
              <strong>{counts.ticket_overridden}</strong>
              <em>Reasoned exceptions</em>
            </div>
          </section>

          <div className="library-toolbar">
            <label className="toolbar-search">
              <span className="toolbar-label">Search events</span>
              <input
                type="search"
                value={query}
                onChange={(changeEvent) => setQuery(changeEvent.target.value)}
                placeholder="Ticket, department, reviewer"
              />
            </label>
            <div className="segmented event-filters" role="group" aria-label="Filter events">
              {filters.map(([value, label]: [EventFilter, string]) => (
                <button
                  key={value}
                  type="button"
                  className={`segment ${event === value ? 'active' : ''}`}
                  aria-pressed={event === value}
                  onClick={() => setEvent(value)}
                >
                  {label}
                  <span className="segment-count">{counts[value]}</span>
                </button>
              ))}
            </div>
            <span className="toolbar-count">
              {visible.length} of {events.data.count}
            </span>
          </div>
        </>
      ) : null}

      {events.loading ? (
        <LoadingState label="Reading the audit trail" rows={4} />
      ) : events.error ? (
        <ErrorState
          title="The audit trail could not be loaded"
          message={events.error}
          onRetry={events.reload}
        />
      ) : events.data && events.data.count === 0 ? (
        <EmptyState
          icon={<ScrollText size={22} />}
          title="No audit events yet"
          message="Route the first ticket and its processing event will appear here."
          action={
            <Link to="/" className="button button-primary">
              Route a ticket
            </Link>
          }
        />
      ) : visible.length === 0 ? (
        <EmptyState
          title="No events match those filters"
          message="Try another event type or clear the search."
          action={
            <button
              type="button"
              className="button button-secondary"
              onClick={() => {
                setEvent('all')
                setQuery('')
              }}
            >
              Clear filters
            </button>
          }
        />
      ) : (
        <ol className="event-list">
          {visible.map((item, index) => (
            <li
              key={`${item.timestamp_utc}-${item.ticket_id}-${index}`}
              className="event-card"
            >
              <span className={`event-icon event-${eventTone(item.event)}`}>
                {eventIcon(item.event)}
              </span>
              <div className="event-body">
                <div className="event-head">
                  <Pill tone={eventTone(item.event)}>{eventLabel(item.event)}</Pill>
                  <span className="event-time">
                    {formatTimestamp(item.timestamp_utc)}
                  </span>
                </div>
                <div className="event-ticket-line">
                  <Link
                    to={`/tickets/${encodeURIComponent(item.ticket_id)}`}
                    className="text-link mono"
                  >
                    {item.ticket_id} <ArrowUpRight size={13} />
                  </Link>
                  {item.decision ? (
                    <span>{humanise(item.decision)}</span>
                  ) : null}
                  {item.department ? <span>{item.department}</span> : null}
                  {item.priority ? (
                    <Pill tone={priorityTone(item.priority)}>
                      {humanise(item.priority)}
                    </Pill>
                  ) : null}
                </div>
                <div className="event-facts">
                  {item.confidence != null ? (
                    <span>Confidence {confidencePercent(item.confidence)}</span>
                  ) : null}
                  {item.review_required != null ? (
                    <span>
                      Review {item.review_required ? 'required' : 'not required'}
                    </span>
                  ) : null}
                  {item.followup_count != null ? (
                    <span>{pluralise(item.followup_count, 'follow-up')}</span>
                  ) : null}
                  {item.reviewer ? <span>By {item.reviewer}</span> : null}
                  {item.previous_department ? (
                    <span>From {item.previous_department}</span>
                  ) : null}
                  {item.new_department ? (
                    <span>To {item.new_department}</span>
                  ) : null}
                  {item.reason_provided != null ? (
                    <span>
                      Reason {item.reason_provided ? 'recorded' : 'not recorded'}
                    </span>
                  ) : null}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
