import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CheckCircle2,
  GitBranch,
  ListChecks,
  RotateCcw,
} from 'lucide-react'
import type { CreateTicketsResponse, TicketRecord } from '../types'
import {
  confidencePercent,
  confidenceTone,
  decisionLabel,
  decisionTone,
  humanise,
  pluralise,
  reviewLabel,
  reviewTone,
} from '../utils'
import { Pill } from './Pill'

function ResultCard({ record }: { record: TicketRecord }) {
  return (
    <article className="created-ticket">
      <div className="created-ticket-top">
        <Pill tone={decisionTone(record.classification.decision)}>
          {decisionLabel(record.classification.decision)}
        </Pill>
        <Pill tone={reviewTone(record.review.status)}>
          {reviewLabel(record.review.status)}
        </Pill>
        <span className="ticket-id">{record.ticket.ticket_id}</span>
      </div>
      <h3>{record.ticket.subject}</h3>
      <p className="muted-note">{record.classification.explanation}</p>
      <dl className="result-facts">
        <div>
          <dt>Department</dt>
          <dd>{record.route.department}</dd>
        </div>
        <div>
          <dt>Confidence</dt>
          <dd>
            {confidencePercent(record.classification.confidence)} ·{' '}
            {record.classification.confidence_label}
          </dd>
        </div>
        <div>
          <dt>Priority</dt>
          <dd>{humanise(record.route.priority)}</dd>
        </div>
        <div>
          <dt>Follow-ups</dt>
          <dd>{pluralise(record.follow_up_questions.length, 'question')}</dd>
        </div>
      </dl>
      <div className="created-ticket-foot">
        <span
          className={`draft-pass confidence-${confidenceTone(
            record.classification.confidence_label,
          )}`}
        >
          <CheckCircle2 size={13} aria-hidden="true" />
          {record.classification.confidence_label} confidence
        </span>
        <Link
          to={`/tickets/${record.ticket.ticket_id}`}
          className="text-link"
        >
          Open ticket
          <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </div>
    </article>
  )
}

export function CreateResult({
  result,
  onReset,
}: {
  result: CreateTicketsResponse
  onReset: () => void
}) {
  const summary = result.summary
  return (
    <section className="card result-card" aria-labelledby="created-title">
      <div className="quality-banner quality-pass">
        <span className="quality-icon" aria-hidden="true">
          <GitBranch size={20} />
        </span>
        <div className="quality-copy">
          <span className="eyebrow">Run complete</span>
          <h2 id="created-title">
            {pluralise(result.count, 'ticket')} processed
          </h2>
          <p>
            Every ticket was saved and an audit event was written. Uncertain
            tickets remain in the review queue until a person resolves them.
          </p>
        </div>
        <button
          type="button"
          className="button button-secondary"
          onClick={onReset}
        >
          <RotateCcw size={15} />
          Start another
        </button>
      </div>

      <div className="route-counts">
        <div>
          <span>Auto-routed</span>
          <strong>{summary.auto_route}</strong>
        </div>
        <div>
          <span>Needs review</span>
          <strong>{summary.needs_review}</strong>
        </div>
        <div>
          <span>Needs follow-up</span>
          <strong>{summary.needs_followup}</strong>
        </div>
        <div>
          <span>Total</span>
          <strong>{summary.total}</strong>
        </div>
      </div>

      <div className="created-ticket-list">
        {result.tickets.map((record) => (
          <ResultCard key={record.ticket.ticket_id} record={record} />
        ))}
      </div>

      <div className="created-footer">
        <span className="muted-note">
          <ListChecks size={14} aria-hidden="true" /> Full scores and matched
          signals are available on each ticket page.
        </span>
        <Link to="/queue" className="text-link">
          Open the review queue
          <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </div>
    </section>
  )
}
