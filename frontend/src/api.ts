import { API_BASE } from './config'
import { requestJson } from './http'
import type {
  EdgeRefutation,
  EventKind,
  Header,
  Lever,
  NarrativeResult,
  RecommendResult,
  Regime,
  RelearnResult,
  Row,
  Scoreboard,
  SessionState,
  WhatIfResult,
} from './types'

/** Time budgets per kind of call; learning and judging take far longer than reads. */
export const TIMEOUTS = {
  read: 15_000,
  action: 30_000,
  /** A cold full session learns the graph and model (about 1 min, more on slow machines). */
  learn: 600_000,
  // Generous because a small free server can take minutes for these.
  simulate: 600_000,
  judge: 600_000,
}

const get = <T>(path: string) => requestJson<T>(path, { timeoutMs: TIMEOUTS.read })
const post = <T>(path: string, body: unknown, timeoutMs = TIMEOUTS.action) =>
  requestJson<T>(path, { body, timeoutMs })

export const api = {
  levers: () => get<Lever[]>('/levers'),
  regimes: () => get<Regime[]>('/regimes'),
  createSession: (fast: boolean, backgroundRate: number, seed?: number) =>
    post<SessionState>('/live/session', { fast, seed, background_rate: backgroundRate }, TIMEOUTS.learn),
  session: (sid: string, tail = 720) => get<SessionState>(`/live/${sid}?tail=${tail}`),
  step: (sid: string, n: number) => post<Header & { rows: Row[] }>(`/live/${sid}/step`, { n }),
  inject: (sid: string, kind: EventKind, magnitude: number, duration: number) =>
    post<Header>(`/live/${sid}/inject`, { kind, magnitude, duration }),
  regime: (sid: string, shift: string | null) => post<Header>(`/live/${sid}/regime`, { shift }),
  relearn: (sid: string, force: boolean) => post<RelearnResult>(`/live/${sid}/relearn`, { force }, TIMEOUTS.learn),
  whatif: (
    sid: string,
    body: {
      interventions: { variable: string; value: number }[]
      horizon: number
      uncertainty: boolean
      compare_truth: boolean
      n_runs?: number
      truth_runs?: number
    },
  ) => post<WhatIfResult>(`/live/${sid}/whatif`, body, TIMEOUTS.simulate),
  recommend: (
    sid: string,
    body: { horizon: number; judge: boolean; target?: number; n_runs?: number; judge_runs?: number },
  ) =>
    post<RecommendResult>(`/live/${sid}/recommend`, body, TIMEOUTS.judge),
  narrative: (sid: string) => requestJson<NarrativeResult>(`/live/${sid}/narrative`, { timeoutMs: TIMEOUTS.action }),
  refute: (sid: string, source: string, target: string) =>
    post<EdgeRefutation>(`/live/${sid}/refute`, { source, target }, TIMEOUTS.judge),
  scoreboard: (sid?: string) => get<Scoreboard>(sid ? `/scoreboard?sid=${sid}` : '/scoreboard'),
  streamUrl: (sid: string, steps: number, intervalMs: number) =>
    `${API_BASE}/api/live/${sid}/stream?steps=${steps}&interval_ms=${intervalMs}&max_ticks=100000`,
}
