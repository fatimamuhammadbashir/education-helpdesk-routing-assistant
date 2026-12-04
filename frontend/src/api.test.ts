import { describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './api'

function response(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  } as Response
}

describe('Triage Desk API client', () => {
  it('sends the original API path with health requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({
        status: 'ok',
        service: 'education-helpdesk-routing',
        name: 'Triage Desk',
        version: '1.0.0',
        counts: {},
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await api.health()

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/health',
      expect.objectContaining({
        headers: expect.objectContaining({
          Accept: 'application/json',
          'X-Original-Path': '/api/health',
        }),
      }),
    )
  })

  it('posts a ticket and preserves the API path header', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({ count: 1, summary: {}, tickets: [] }, 201),
    )
    vi.stubGlobal('fetch', fetchMock)

    await api.create({ subject: 'Wi-Fi issue', body: 'The Chromebook cannot connect.' })

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/tickets')
    expect(init.method).toBe('POST')
    expect(init.headers).toMatchObject({
      'Content-Type': 'application/json',
      'X-Original-Path': '/api/tickets',
    })
    expect(JSON.parse(String(init.body))).toMatchObject({
      subject: 'Wi-Fi issue',
    })
  })

  it('surfaces a structured validation error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        response(
          {
            error: {
              type: 'validation_error',
              message: 'Body is too short.',
              field: 'body',
            },
          },
          400,
        ),
      ),
    )

    await expect(
      api.create({ subject: 'Short', body: 'No.' }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      type: 'validation_error',
      status: 400,
      field: 'body',
    } satisfies Partial<ApiError>)
  })
})
