import { useEffect, useState } from 'react'

import { HEALTH_POLL_MS, HEALTH_URL } from './config'

export type ApiHealth = 'checking' | 'ok' | 'down'

/** Polls the backend health endpoint; 'ok' only on a successful response. */
export function useApiHealth(): ApiHealth {
  const [health, setHealth] = useState<ApiHealth>('checking')
  useEffect(() => {
    let cancelled = false
    const check = async () => {
      try {
        const res = await fetch(HEALTH_URL, { cache: 'no-store' })
        if (!cancelled) setHealth(res.ok ? 'ok' : 'down')
      } catch {
        if (!cancelled) setHealth('down')
      }
    }
    void check()
    const id = window.setInterval(check, HEALTH_POLL_MS)
    return () => {
      cancelled = true
      window.clearInterval(id)
    }
  }, [])
  return health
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
