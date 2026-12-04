import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from '../api'
import type {
  CategoryCatalog,
  EventsResponse,
  HealthResponse,
  Meta,
  QueueResponse,
  TicketRecord,
  TicketsResponse,
} from '../types'

function messageFor(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'The local Triage Desk service could not complete the request.'
}

interface Resource<T> {
  data: T | null
  loading: boolean
  error: string | null
  reload: () => void
}

function useResource<T>(
  loader: (signal: AbortSignal) => Promise<T>,
  deps: unknown[],
): Resource<T> {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError(null)
    loader(controller.signal)
      .then((payload) => {
        if (!active) return
        setData(payload)
      })
      .catch((cause: unknown) => {
        if (!active || controller.signal.aborted) return
        setError(messageFor(cause))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
      controller.abort()
    }
    // The caller owns the dependency list for this small local API.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, reloadToken])

  const reload = useCallback(() => setReloadToken((value) => value + 1), [])
  return { data, loading, error, reload }
}

export function useHealth(): Resource<HealthResponse> {
  return useResource<HealthResponse>((signal) => api.health(signal), [])
}

export function useMeta(): Resource<Meta> {
  return useResource<Meta>((signal) => api.meta(signal), [])
}

export function useCategories(): Resource<CategoryCatalog> {
  return useResource<CategoryCatalog>((signal) => api.categories(signal), [])
}

export function useTickets(limit = 50): Resource<TicketsResponse> {
  return useResource<TicketsResponse>(
    (signal) => api.tickets(limit, signal),
    [limit],
  )
}

export function useTicket(ticketId: string): Resource<TicketRecord> {
  return useResource<TicketRecord>(
    (signal) => api.ticket(ticketId, signal),
    [ticketId],
  )
}

export function useQueue(): Resource<QueueResponse> {
  return useResource<QueueResponse>((signal) => api.queue(signal), [])
}

export function useEvents(limit = 100): Resource<EventsResponse> {
  return useResource<EventsResponse>(
    (signal) => api.events(limit, signal),
    [limit],
  )
}
