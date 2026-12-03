/** JSON requests to the API with timeouts, retries for reads and readable errors (unit tested). */

import { API_BASE, HOSTED_API } from './config'
import { errors as copy } from './content'

export type ApiErrorKind = 'network' | 'timeout' | 'http'

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status: number | null
  readonly path: string

  constructor(kind: ApiErrorKind, message: string, path: string, status: number | null = null) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
    this.path = path
  }
}

export type RequestOptions = {
  body?: unknown
  /** Abort after this many milliseconds. */
  timeoutMs?: number
  /** Extra attempts after a network error, timeout or 502/503/504 (default: 2 for GET, 0 for POST). */
  retries?: number
  fetchImpl?: typeof fetch
  sleep?: (ms: number) => Promise<void>
}

export const DEFAULT_TIMEOUT_MS = 15_000
const RETRY_STATUS = new Set([502, 503, 504])

export function backoffMs(attempt: number, baseMs = 400): number {
  return baseMs * 2 ** attempt
}

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

async function detailOf(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: unknown }
    if (typeof data.detail === 'string') return data.detail
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg ?? ''}`.trim())
        .join('; ')
    }
  } catch {
    /* fall through to the status text */
  }
  return copy.http(res.status)
}

/** ``/api{path}`` as JSON; throws ``ApiError`` with a message fit for the UI. */
export async function requestJson<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const isGet = opts.body === undefined
  const retries = opts.retries ?? (isGet ? 2 : 0)
  const timeoutMs = opts.timeoutMs ?? DEFAULT_TIMEOUT_MS
  const doFetch = opts.fetchImpl ?? fetch
  const sleep = opts.sleep ?? wait

  for (let attempt = 0; ; attempt++) {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), timeoutMs)
    let failure: ApiError
    try {
      const res = await doFetch(`${API_BASE}/api${path}`, {
        method: isGet ? 'GET' : 'POST',
        headers: isGet ? undefined : { 'Content-Type': 'application/json' },
        body: isGet ? undefined : JSON.stringify(opts.body),
        signal: controller.signal,
      })
      if (res.ok) return (await res.json()) as T
      failure = new ApiError('http', await detailOf(res), path, res.status)
      if (!RETRY_STATUS.has(res.status)) throw failure
    } catch (e) {
      if (e instanceof ApiError) throw e
      failure = controller.signal.aborted
        ? new ApiError('timeout', copy.timeout(Math.round(timeoutMs / 1000)), path)
        : new ApiError('network', HOSTED_API ? copy.networkHosted : copy.network, path)
    } finally {
      clearTimeout(timer)
    }
    if (attempt >= retries) throw failure
    await sleep(backoffMs(attempt))
  }
}

/** True when the server no longer knows the live session (for example after an API restart). */
export function isSessionGone(e: unknown): boolean {
  return e instanceof ApiError && e.status === 404 && /^\/live\/[^/?]+/.test(e.path)
}

export function messageOf(e: unknown): string {
  return e instanceof Error ? e.message : String(e)
}
