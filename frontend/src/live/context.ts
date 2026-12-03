import { createContext, useContext } from 'react'

import type { Lever, RecommendResult, Regime } from '../types'
import type { Live } from '../useLive'

export type LiveSession = Live & {
  levers: Lever[]
  regimes: Regime[]
  /** Last Intervention Court result, kept across page changes. */
  court: RecommendResult | null
  setCourt: (r: RecommendResult | null) => void
}

export const LiveContext = createContext<LiveSession | null>(null)

/** The shared live session (only available when VITE_USE_MOCK is not 'true'). */
export function useLiveSession(): LiveSession {
  const ctx = useContext(LiveContext)
  if (!ctx) throw new Error('useLiveSession needs <LiveProvider>')
  return ctx
}
