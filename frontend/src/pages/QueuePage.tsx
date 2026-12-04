import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Inbox,
  Route,
  Search,
  ShieldAlert,
  SlidersHorizontal,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { TicketCard } from '../components/TicketCard'
import { useQueue } from '../hooks/useApiResources'
import {
  confidencePercent,
  decisionLabel,
  decisionTone,
  matchesTicketQuery,
} from '../utils'

export default function QueuePage() {
  const queue = useQueue()
  const [query, setQuery] = useState('')
  const [priority, setPriority] = useState<'all' | 'urgent' | 'high'>('all')

  const visible = useMemo(() => {
    const tickets = queue.data?.tickets ?? []
    return tickets.filter((ticket) => {
      if (priority !== 'all' && ticket.priority !== priority) return false
      return matchesTicketQuery(ticket, query)
    })
  }, [priority, query, queue.data])

  const urgent = (queue.data?.tickets ?? []).filter(
    (ticket) => ticket.priority === 'urgent',
  ).length
  const high = (queue.data?.tickets ?? []).filter(
    (ticket) => ticket.priority === 'high',
  ).length

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Human review"
        title="The queue is where uncertainty gets resolved."
        description="Tickets below the auto-route line wait here. Review the evidence, choose the correct category, and record who made the decision."
        action={
          <Link to="/" className="button button-primary">
            <Route size={15} />
            Route a ticket
          </Link>
        }
      />

      {queue.data ? (
        <>
          <section className="stats-strip" aria-label="Review queue facts">
            <div className="stat">
              <span>Waiting for review</span>
              <strong>{queue.data.count}</strong>
              <em>Human decision required</em>
            </div>
            <div className="stat">
              <span>Urgent priority</span>
              <strong>{urgent}</strong>
              <em>Review these first</em>
            </div>
            <div className="stat">
              <span>High priority</span>
              <strong>{high}</strong>
              <em>Elevated attention</em>
            </div>
            <div className="stat">
              <span>Review policy</span>
              <strong>Person</strong>
              <em>No automatic resolution</em>
            </div>
          </section>

          <div className="library-toolbar" role="search">
            <label className="toolbar-search">
              <span className="toolbar-label">Search the queue</span>
              <span className="search-input-wrap">
                <Search size={15} aria-hidden="true" />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Ticket, subject, requester or department"
                />
              </span>
            </label>
            <label className="toolbar-field">
              <span className="toolbar-label">Priority</span>
              <select
                value={priority}
                onChange={(event) =>
                  setPriority(event.target.value as 'all' | 'urgent' | 'high')
                }
              >
                <option value="all">All priorities</option>
                <option value="urgent">Urgent only</option>
                <option value="high">High only</option>
              </select>
            </label>
            <span className="toolbar-count">
              {visible.length} of {queue.data.count}
            </span>
          </div>
        </>
      ) : null}

      {queue.loading ? (
        <LoadingState label="Loading the review queue" rows={4} />
      ) : queue.error ? (
        <ErrorState
          title="The review queue could not be loaded"
          message={queue.error}
          onRetry={queue.reload}
        />
      ) : queue.data && queue.data.count === 0 ? (
        <EmptyState
          icon={<Inbox size={22} />}
          title="The review queue is clear"
          message="No uncertain tickets are waiting. Route a new request, or inspect the audit events for decisions already made."
          action={
            <Link to="/" className="button button-primary">
              Route a ticket
            </Link>
          }
        />
      ) : visible.length === 0 ? (
        <EmptyState
          icon={<SlidersHorizontal size={22} />}
          title="No tickets match those filters"
          message="Try a different search or switch back to all priorities."
          action={
            <button
              type="button"
              className="button button-secondary"
              onClick={() => {
                setQuery('')
                setPriority('all')
              }}
            >
              Clear filters
            </button>
          }
        />
      ) : (
        <div className="draft-grid queue-grid">
          {visible.map((ticket) => (
            <TicketCard key={ticket.ticket_id} item={ticket} />
          ))}
        </div>
      )}

      {queue.data && queue.data.count > 0 ? (
        <section className="rail-card queue-explainer">
          <div className="rail-card-head">
            <div>
              <span className="eyebrow">Why tickets wait</span>
              <h2>Uncertainty is a feature, not a failure</h2>
            </div>
            <ShieldAlert size={19} className="rail-icon" aria-hidden="true" />
          </div>
          <div className="queue-reasons">
            {(queue.data.tickets.slice(0, 3) ?? []).map((ticket) => (
              <div key={ticket.ticket_id}>
                <Pill tone={decisionTone(ticket.decision)}>
                  {decisionLabel(ticket.decision)}
                </Pill>
                <strong>{ticket.subject}</strong>
                <span>
                  {confidencePercent(ticket.confidence)} confidence ·{' '}
                  {ticket.suggested_department ?? ticket.department}
                </span>
              </div>
            ))}
          </div>
          <Link to="/how-it-works" className="text-link">
            How the thresholds work <ArrowRight size={14} />
          </Link>
        </section>
      ) : null}
    </div>
  )
}
