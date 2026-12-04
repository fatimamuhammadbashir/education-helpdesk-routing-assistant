import type {
  ConfidenceLabel,
  Decision,
  Priority,
  ReviewStatus,
  RouteStatus,
} from './types'

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function pluralise(
  count: number,
  singular: string,
  plural?: string,
): string {
  return `${count} ${count === 1 ? singular : (plural ?? `${singular}s`)}`
}

export function confidencePercent(value: number): string {
  return `${Math.round(value * 100)}%`
}

export function confidenceTone(
  label: ConfidenceLabel,
): 'success' | 'warning' | 'danger' {
  if (label === 'high') return 'success'
  if (label === 'medium') return 'warning'
  return 'danger'
}

export function decisionLabel(value: Decision): string {
  if (value === 'auto_route') return 'Auto-routed'
  if (value === 'needs_review') return 'Needs review'
  return 'Needs follow-up'
}

export function decisionTone(
  value: Decision,
): 'success' | 'warning' | 'danger' {
  if (value === 'auto_route') return 'success'
  if (value === 'needs_review') return 'warning'
  return 'danger'
}

export function priorityTone(
  value: Priority,
): 'danger' | 'warning' | 'neutral' {
  if (value === 'urgent') return 'danger'
  if (value === 'high') return 'warning'
  return 'neutral'
}

export function reviewTone(
  value: ReviewStatus,
): 'warning' | 'success' | 'neutral' {
  if (value === 'pending') return 'warning'
  if (value === 'resolved') return 'success'
  return 'neutral'
}

export function reviewLabel(value: ReviewStatus): string {
  if (value === 'pending') return 'Review pending'
  if (value === 'resolved') return 'Review resolved'
  return 'No review needed'
}

export function routeStatusLabel(value: RouteStatus): string {
  if (value === 'routed') return 'Routed'
  if (value === 'needs_review') return 'Review queue'
  if (value === 'needs_followup') return 'Follow-up'
  if (value === 'reviewed') return 'Human reviewed'
  return 'Overridden'
}

export function humanise(value: string): string {
  return value
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function truncateText(value: string, limit = 160): string {
  return value.length <= limit
    ? value
    : `${value.slice(0, limit - 1).trimEnd()}…`
}

export function eventLabel(value: string): string {
  if (value === 'ticket_processed') return 'Ticket processed'
  if (value === 'ticket_reviewed') return 'Review resolved'
  if (value === 'ticket_overridden') return 'Route overridden'
  return humanise(value)
}

export function eventTone(value: string): 'info' | 'success' | 'accent' {
  if (value === 'ticket_reviewed') return 'success'
  if (value === 'ticket_overridden') return 'accent'
  return 'info'
}

export function matchesTicketQuery(
  item: {
    ticket_id: string
    subject: string
    requester_name: string
    school: string
    department: string
    category_name: string | null
  },
  query: string,
): boolean {
  const needle = query.trim().toLowerCase()
  if (!needle) return true
  return [
    item.ticket_id,
    item.subject,
    item.requester_name,
    item.school,
    item.department,
    item.category_name ?? '',
  ]
    .join(' ')
    .toLowerCase()
    .includes(needle)
}
