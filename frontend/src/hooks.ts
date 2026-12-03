import { useEffect, useState } from 'react'

import { HEALTH_POLL_MS, HEALTH_URL } from './config'

export type ApiHealth = 'checking' | 'ok' | 'down'

export type ModelState = { state: 'idle' | 'learning' | 'ready' | 'failed'; source: string | null; seconds: number | null; error: string | null }
export type HealthModels = { full: ModelState; fast: ModelState } | null

const HEALTH_TIMEOUT_MS = 5000

/** Polls the backend health endpoint (every ``pollMs``); 'ok' only on a successful response. */
export function useApiHealth(pollMs = HEALTH_POLL_MS): { status: ApiHealth; models: HealthModels } {
  const [status, setStatus] = useState<ApiHealth>('checking')
  const [models, setModels] = useState<HealthModels>(null)
  useEffect(() => {
    let cancelled = false
    const check = async () => {
      try {
        const res = await fetch(HEALTH_URL, { cache: 'no-store', signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) })
        if (cancelled) return
        setStatus(res.ok ? 'ok' : 'down')
        if (res.ok) {
          const body = (await res.json()) as { models?: HealthModels }
          if (!cancelled) setModels(body.models ?? null)
        }
      } catch {
        if (!cancelled) {
          setStatus('down')
          setModels(null)
        }
      }
    }
    void check()
    const id = window.setInterval(check, pollMs)
    return () => {
      cancelled = true
      window.clearInterval(id)
    }
  }, [pollMs])
  return { status, models }
}

const REDUCED = '(prefers-reduced-motion: reduce)'

export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() => window.matchMedia(REDUCED).matches)
  useEffect(() => {
    const mq = window.matchMedia(REDUCED)
    const onChange = () => setReduced(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return reduced
}
