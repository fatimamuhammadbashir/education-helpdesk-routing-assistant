import type {
  ApiErrorShape,
  CategoryCatalog,
  CreateTicketsResponse,
  EventsResponse,
  HealthResponse,
  Meta,
  OverridePayload,
  QueueResponse,
  ReviewPayload,
  TicketInput,
  TicketRecord,
  TicketsResponse,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''

export class ApiError extends Error {
  type: string
  status: number
  field?: string

  constructor(payload: ApiErrorShape['error'], status = 0) {
    super(payload.message)
    this.name = 'ApiError'
    this.type = payload.type
    this.status = status
    this.field = payload.field
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        'X-Original-Path': path,
        ...(init?.headers ?? {}),
      },
    })
  } catch {
    throw new ApiError(
      {
        type: 'network_error',
        message:
          'Could not reach the local Triage Desk service. Start it with "python helpdesk.py serve-ui" and try again.',
      },
      0,
    )
  }

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    const errorPayload = (payload as ApiErrorShape | null)?.error
    throw new ApiError(
      errorPayload ?? {
        type: 'request_failed',
        message: `The local service returned status ${response.status}.`,
      },
      response.status,
    )
  }

  return payload as T
}

function jsonBody(payload: unknown): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }
}

export const api = {
  health: (signal?: AbortSignal) =>
    request<HealthResponse>('/api/health', { signal }),

  meta: (signal?: AbortSignal) => request<Meta>('/api/meta', { signal }),

  categories: (signal?: AbortSignal) =>
    request<CategoryCatalog>('/api/categories', { signal }),

  tickets: (limit = 50, signal?: AbortSignal) =>
    request<TicketsResponse>(`/api/tickets?limit=${limit}`, { signal }),

  ticket: (ticketId: string, signal?: AbortSignal) =>
    request<TicketRecord>(`/api/tickets/${encodeURIComponent(ticketId)}`, {
      signal,
    }),

  create: (payload: TicketInput | TicketInput[], signal?: AbortSignal) =>
    request<CreateTicketsResponse>('/api/tickets', {
      ...jsonBody(payload),
      signal,
    }),

  queue: (signal?: AbortSignal) =>
    request<QueueResponse>('/api/queue', { signal }),

  review: (
    ticketId: string,
    payload: ReviewPayload,
    signal?: AbortSignal,
  ) =>
    request<TicketRecord>(
      `/api/tickets/${encodeURIComponent(ticketId)}/review`,
      { ...jsonBody(payload), signal },
    ),

  override: (
    ticketId: string,
    payload: OverridePayload,
    signal?: AbortSignal,
  ) =>
    request<TicketRecord>(
      `/api/tickets/${encodeURIComponent(ticketId)}/override`,
      { ...jsonBody(payload), signal },
    ),

  events: (limit = 50, signal?: AbortSignal) =>
    request<EventsResponse>(`/api/events?limit=${limit}`, { signal }),
}
