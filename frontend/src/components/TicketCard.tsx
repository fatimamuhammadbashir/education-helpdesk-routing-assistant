import { Link } from 'react-router-dom'
import { ArrowUpRight, Building2, Clock3, UserRound } from 'lucide-react'
import type { TicketSummary } from '../types'
import {
  confidencePercent,
  confidenceTone,
  decisionLabel,
  decisionTone,
  formatTimestamp,
  priorityTone,
  reviewLabel,
  reviewTone,
} from '../utils'
import { Pill } from './Pill'

export function TicketCard({ item }: { item: TicketSummary }) {
  return (
    <Link to={`/tickets/${item.ticket_id}`} className="draft-card ticket-card">
      <div className="draft-card-top">
        <Pill tone={decisionTone(item.decision)}>
          {decisionLabel(item.decision)}
        </Pill>
        <Pill tone={priorityTone(item.priority)}>{item.priority}</Pill>
        <Pill tone={reviewTone(item.review_status)}>
          {reviewLabel(item.review_status)}
        </Pill>
        <ArrowUpRight size={16} aria-hidden="true" className="draft-arrow" />
      </div>

      <h2>{item.subject}</h2>
      <p className="draft-source ticket-preview">{item.body_preview}</p>

      <div className="ticket-meta-row">
        <span>
          <Building2 size={13} aria-hidden="true" />
          {item.department}
        </span>
        <span>
          <UserRound size={13} aria-hidden="true" />
          {item.requester_name || 'Requester not recorded'}
        </span>
        <span>
          <Clock3 size={13} aria-hidden="true" />
          {formatTimestamp(item.processed_at)}
        </span>
      </div>

      <div className="draft-meta">
        <span className="ticket-id">{item.ticket_id}</span>
        <span className="draft-pass">
          Confidence {confidencePercent(item.confidence)} ·{' '}
          {item.confidence_label}
        </span>
        <Pill tone={confidenceTone(item.confidence_label)}>
          {item.decision === 'auto_route' ? 'Direct route' : 'Human gate'}
        </Pill>
      </div>
    </Link>
  )
}
