import type {
  EdgeRefutation,
  EventKind,
  Header,
  NarrativeResult,
  Lever,
  RecommendResult,
  Regime,
  RelearnResult,
  Scoreboard,
  Row,
  SessionState,
  WhatIfResult,
} from './types'

async function request<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const data = (await res.json()) as { detail?: unknown }
      if (data.detail) detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      /* keep the status text */
    }
    throw new Error(detail)
  }
  return (await res.json()) as T
}

export const api = {
  levers: () => request<Lever[]>('/levers'),
  regimes: () => request<Regime[]>('/regimes'),
  createSession: (fast: boolean, backgroundRate: number, seed?: number) =>
    request<SessionState>('/live/session', { fast, seed, background_rate: backgroundRate }),
  session: (sid: string, tail = 720) => request<SessionState>(`/live/${sid}?tail=${tail}`),
  step: (sid: string, n: number) => request<Header & { rows: Row[] }>(`/live/${sid}/step`, { n }),
  inject: (sid: string, kind: EventKind, magnitude: number, duration: number) =>
    request<Header>(`/live/${sid}/inject`, { kind, magnitude, duration }),
  regime: (sid: string, shift: string | null) => request<Header>(`/live/${sid}/regime`, { shift }),
  relearn: (sid: string, force: boolean) => request<RelearnResult>(`/live/${sid}/relearn`, { force }),
  whatif: (
    sid: string,
    body: {
      interventions: { variable: string; value: number }[]
      horizon: number
      uncertainty: boolean
      compare_truth: boolean
      n_runs?: number
    },
  ) => request<WhatIfResult>(`/live/${sid}/whatif`, body),
  recommend: (sid: string, body: { horizon: number; judge: boolean; target?: number }) =>
    request<RecommendResult>(`/live/${sid}/recommend`, body),
  narrative: (sid: string) => request<NarrativeResult>(`/live/${sid}/narrative`),
  refute: (sid: string, source: string, target: string) =>
    request<EdgeRefutation>(`/live/${sid}/refute`, { source, target }),
  scoreboard: (sid?: string) => request<Scoreboard>(sid ? `/scoreboard?sid=${sid}` : '/scoreboard'),
  streamUrl: (sid: string, steps: number, intervalMs: number) =>
    `/api/live/${sid}/stream?steps=${steps}&interval_ms=${intervalMs}&max_ticks=100000`,
}
