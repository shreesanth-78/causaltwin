import { describe, expect, it, vi } from 'vitest'

import { ApiError, backoffMs, isSessionGone, requestJson } from './http'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const noSleep = () => Promise.resolve()

describe('requestJson', () => {
  it('returns the parsed body and sends POST bodies as JSON', async () => {
    const fetchImpl = vi.fn(async () => json(200, { ok: 1 }))
    await expect(requestJson('/x', { body: { a: 1 }, fetchImpl })).resolves.toEqual({ ok: 1 })
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('/api/x')
    expect(init.method).toBe('POST')
    expect(init.body).toBe('{"a":1}')
  })

  it('turns a hung request into a timeout error', async () => {
    const fetchImpl = vi.fn(
      (_: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_, reject) => init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))),
    )
    const err = await requestJson<never>('/slow', { timeoutMs: 20, retries: 0, fetchImpl }).catch((e: ApiError) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.kind).toBe('timeout')
    expect(err.message).toContain('did not answer')
  })

  it('retries reads after a network error and then succeeds', async () => {
    const fetchImpl = vi
      .fn()
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(json(200, { ok: true }))
    const sleep = vi.fn(noSleep)
    await expect(requestJson('/levers', { fetchImpl, sleep })).resolves.toEqual({ ok: true })
    expect(fetchImpl).toHaveBeenCalledTimes(2)
    expect(sleep).toHaveBeenCalledWith(backoffMs(0))
  })

  it('reports an unreachable API in plain words after the retries', async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError('Failed to fetch')
    })
    const err = await requestJson<never>('/levers', { fetchImpl, sleep: noSleep }).catch((e: ApiError) => e)
    expect(fetchImpl).toHaveBeenCalledTimes(3)
    expect(err.kind).toBe('network')
    expect(err.message).toContain('Cannot reach the API')
  })

  it('retries a 503 for reads but never re-sends a POST', async () => {
    const get = vi.fn().mockResolvedValueOnce(json(503, { detail: 'busy' })).mockResolvedValueOnce(json(200, [1]))
    await expect(requestJson('/regimes', { fetchImpl: get, sleep: noSleep })).resolves.toEqual([1])
    const post = vi.fn(async () => json(503, { detail: 'busy' }))
    const err = await requestJson<never>('/live/s/step', { body: { n: 1 }, fetchImpl: post, sleep: noSleep }).catch((e: ApiError) => e)
    expect(post).toHaveBeenCalledTimes(1)
    expect(err.status).toBe(503)
  })

  it('does not retry client errors and shows the server detail', async () => {
    const fetchImpl = vi.fn(async () => json(422, { detail: "'outage' is the outcome being predicted and cannot be set" }))
    const err = await requestJson<never>('/live/s/whatif', { body: {}, fetchImpl, sleep: noSleep }).catch((e: ApiError) => e)
    expect(fetchImpl).toHaveBeenCalledTimes(1)
    expect(err.message).toContain('cannot be set')
  })

  it('flattens validation error lists', async () => {
    const fetchImpl = vi.fn(async () =>
      json(422, { detail: [{ loc: ['body', 'seed'], msg: 'Input should be greater than or equal to 0' }] }),
    )
    const err = await requestJson<never>('/live/session', { body: { seed: -1 }, fetchImpl }).catch((e: ApiError) => e)
    expect(err.message).toBe('seed: Input should be greater than or equal to 0')
  })
})

describe('isSessionGone', () => {
  it('recognises a 404 on a live session route only', () => {
    expect(isSessionGone(new ApiError('http', 'Unknown session', '/live/live_abc/step', 404))).toBe(true)
    expect(isSessionGone(new ApiError('http', 'Unknown session', '/live/live_abc?tail=0', 404))).toBe(true)
    expect(isSessionGone(new ApiError('http', 'missing', '/discovery/x', 404))).toBe(false)
    expect(isSessionGone(new ApiError('http', 'bad', '/live/live_abc/step', 422))).toBe(false)
    expect(isSessionGone(new Error('x'))).toBe(false)
  })
})
