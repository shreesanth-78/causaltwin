import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

import { api } from '../api'
import type { Lever, RecommendResult, Regime } from '../types'
import { useLive } from '../useLive'
import { LiveContext } from './context'

/** One backend session shared by every page; catalogs reload whenever a session starts. */
export default function LiveProvider({ children }: { children: ReactNode }) {
  const live = useLive()
  const [levers, setLevers] = useState<Lever[]>([])
  const [regimes, setRegimes] = useState<Regime[]>([])
  const [courtState, setCourtState] = useState<{ sid: string; result: RecommendResult } | null>(null)
  const sid = live.header?.id
  // A court result belongs to the session it ran on; a new session starts empty.
  const court = courtState && courtState.sid === sid ? courtState.result : null
  const setCourt = (result: RecommendResult | null) => setCourtState(result && sid ? { sid, result } : null)

  useEffect(() => {
    let cancelled = false
    api
      .levers()
      .then((l) => !cancelled && setLevers(l))
      .catch(() => undefined)
    api
      .regimes()
      .then((r) => !cancelled && setRegimes(r))
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [sid])

  return <LiveContext.Provider value={{ ...live, levers, regimes, court, setCourt }}>{children}</LiveContext.Provider>
}
