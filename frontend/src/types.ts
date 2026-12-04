export interface ApiErrorShape {
  error: {
    type: string
    message: string
    field?: string
    details?: unknown
  }
}

export type Decision = 'auto_route' | 'needs_review' | 'needs_followup'
export type Priority = 'urgent' | 'high' | 'normal'
export type ConfidenceLabel = 'high' | 'medium' | 'low'
export type RouteStatus =
  | 'routed'
  | 'needs_review'
  | 'needs_followup'
  | 'reviewed'
  | 'overridden'
export type ReviewStatus = 'pending' | 'not_required' | 'resolved'
export type RequesterRole =
  | 'student'
  | 'parent'
  | 'guardian'
  | 'teacher'
  | 'staff'
  | 'administrator'
  | 'other'
export type Channel = 'email' | 'phone' | 'walk_in' | 'portal' | 'other'
export type Urgency = 'low' | 'normal' | 'high' | 'urgent'

export interface Counts {
  tickets: number
  pending_review: number
  auto_route: number
  needs_review: number
  needs_followup: number
  events: number
}

export interface HealthResponse {
  status: string
  service: string
  name: string
  version: string
  counts: Counts
}

export interface SampleTicket {
  group: 'clear' | 'uncertain'
  ticket_id: string
  subject: string
  body: string
  requester_name: string
  requester_role: string
  school: string
  urgency: string
  channel: string
  submitted_at: string | null
}

export interface Meta {
  service: string
  name: string
  version: string
  input: {
    min_body_characters: number
    max_body_characters: number
    max_subject_characters: number
    max_file_characters: number
    max_tickets_per_file: number
    max_batch_items: number
    max_requester_characters: number
    max_school_characters: number
    allowed_extensions: string[]
    requester_roles: string[]
    channels: string[]
    urgencies: string[]
  }
  classification: {
    phrase_weight: number
    keyword_weight: number
    negative_weight: number
    evidence_scale: number
    separation_weight: number
    evidence_weight: number
    auto_route_threshold: number
    review_threshold: number
    minimum_margin: number
    max_followups: number
    formula: string
  }
  routing: {
    review_department: string
    fallback_department: string
  }
  categories: {
    count: number
    ids: string[]
  }
  samples: SampleTicket[]
  counts: Counts
}

export interface Category {
  id: string
  name: string
  department: string
  prompt: string
  phrases: string[]
  keywords: string[]
  negative_phrases: string[]
  follow_up_questions: string[]
}

export interface CategoryCatalog {
  version: string
  count: number
  fallback: {
    department: string
    prompt: string
    questions: string[]
  }
  categories: Category[]
}

export interface MatchedSignal {
  kind: 'phrase' | 'keyword' | 'negative'
  text: string
  weight: number
}

export interface CategoryScore {
  category_id: string
  category_name: string
  department: string
  prompt: string
  score: number
  matched_signals: MatchedSignal[]
  share: number
}

export interface SuggestedCategory {
  category_id: string
  category_name: string
  department: string
  score: number
  share: number
}

export interface Classification {
  decision: Decision
  confidence: number
  confidence_label: ConfidenceLabel
  margin: number
  separation: number
  evidence: number
  review_required: boolean
  suggested_category: SuggestedCategory | null
  alternative_categories: SuggestedCategory[]
  scores: CategoryScore[]
  thresholds: {
    auto_route: number
    review: number
    minimum_margin: number
  }
  formula: string
  explanation: string
}

export interface Ticket {
  ticket_id: string
  subject: string
  body: string
  requester_name: string
  requester_role: string
  school: string
  urgency: string
  channel: string
  submitted_at: string | null
  source_file?: string
}

export interface Route {
  category_id: string | null
  category_name: string | null
  department: string
  status: RouteStatus
  source: string
  suggested_category_id: string | null
  suggested_department: string | null
  review_required: boolean
  priority: Priority
  route_reason: string
}

export interface ReviewState {
  required: boolean
  status: ReviewStatus
  reviewer: string | null
  note: string
  resolved_at: string | null
}

export interface OverrideRecord {
  previous_category_id: string | null
  previous_department: string | null
  previous_status: string | null
  new_category_id: string
  new_department: string
  reviewer: string
  reason: string
  overridden_at: string
}

export interface HistoryEntry {
  timestamp_utc: string
  action: string
  actor: string
  decision?: string
  category_id?: string | null
  department?: string | null
  confidence?: number
  previous_department?: string | null
  note?: string
  reason?: string
}

export interface TicketRecord {
  schema_version: string
  ticket: Ticket
  classification: Classification
  route: Route
  follow_up_questions: string[]
  review: ReviewState
  override: OverrideRecord | null
  history: HistoryEntry[]
  processed_at: string
}

export interface TicketSummary {
  ticket_id: string
  subject: string
  body_preview: string
  requester_name: string
  school: string
  urgency: string
  channel: string
  submitted_at: string | null
  processed_at: string
  decision: Decision
  confidence: number
  confidence_label: ConfidenceLabel
  margin: number
  review_required: boolean
  category_id: string | null
  category_name: string | null
  department: string
  route_status: RouteStatus
  route_source: string
  suggested_category_id: string | null
  suggested_category_name: string | null
  suggested_department: string | null
  priority: Priority
  review_status: ReviewStatus
  followup_count: number
  overridden: boolean
}

export interface TicketsResponse {
  count: number
  total: number
  limit: number
  tickets: TicketSummary[]
}

export interface QueueResponse {
  count: number
  tickets: TicketSummary[]
}

export interface CreateTicketsResponse {
  count: number
  summary: {
    total: number
    auto_route: number
    needs_review: number
    needs_followup: number
  }
  tickets: TicketRecord[]
}

export interface TicketInput {
  ticket_id?: string
  subject: string
  body: string
  requester_name?: string
  requester_role?: string
  school?: string
  urgency?: string
  channel?: string
  submitted_at?: string
}

export interface ReviewPayload {
  category_id: string
  reviewer: string
  note?: string
}

export interface OverridePayload {
  category_id: string
  reviewer: string
  reason: string
}

export interface EventRecord {
  timestamp_utc: string
  event: string
  ticket_id: string
  decision?: Decision
  category_id?: string | null
  department?: string | null
  confidence?: number
  review_required?: boolean
  followup_count?: number
  priority?: Priority
  reviewer?: string
  previous_department?: string | null
  new_department?: string
  reason_provided?: boolean
}

export interface EventsResponse {
  count: number
  events: EventRecord[]
}
