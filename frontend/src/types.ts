export type Row = {
  minute: number
  traffic_spike: number
  deploy: number
  config_push: number
  traffic_rps: number
  cpu_util: number
  memory_util: number
  gc_pause_ms: number
  cache_hit_rate: number
  db_connections: number
  db_latency_ms: number
  api_latency_ms: number
  error_rate: number
  outage: number
}

export type EventKind = 'deploy' | 'config_push' | 'traffic_spike'

export type SimEvent = {
  kind: EventKind
  start: number
  end: number
  magnitude: number
  label: string
}

export type RegimeChange = { time: number; name: string | null }

export type DriftStatus = {
  status: string
  time: number
  change_point: number | null
  changed_nodes: string[]
} | null

export type GraphNode = { id: string; role: 'event' | 'metric' | 'outcome' }

export type GraphEdge = {
  source: string
  target: string
  lags: number[]
  support: number
  kind: 'directed' | 'undirected'
  status: 'kept' | 'added' | 'removed' | 'retained'
}

export type GraphView = { version: number; nodes: GraphNode[]; edges: GraphEdge[] }

export type Header = {
  id: string
  time: number
  regime: string | null
  regimes: RegimeChange[]
  active_events: SimEvent[]
  events: SimEvent[]
  graph_version: number
  drift: DriftStatus
  background_rate: number
}

export type SessionState = Header & { rows: Row[]; graph: GraphView; fast: boolean }

export type Lever = {
  variable: string
  kind: 'event' | 'continuous'
  action: string
  base_cost: number
  lower: number
  upper: number
}

export type Regime = { name: string; adds: [string, string, number][]; removes: [string, string, number][] }

export type Trajectories = Record<
  string,
  {
    learned_observed: number[]
    learned_intervened: number[]
    truth_observed?: number[]
    truth_intervened?: number[]
  }
>

export type Probability = { observed: number; intervened: number; effect: number }

export type Interval = {
  level: number
  effect: number
  effect_interval: [number, number]
  p_do: number
  p_do_interval: [number, number]
  significant: boolean
  member_effects: number[]
}

export type WhatIfResult = Header & {
  window: [number, number]
  learned: Probability
  truth?: Probability
  interval?: Interval
  trajectories: Trajectories
}

export type Candidate = {
  settings: { variable: string; value: number }[]
  actions: string[]
  magnitude: number
  cost: number
  risk: number
}

export type Recommendation = {
  method: 'causal' | 'naive'
  window: [number, number]
  target: number
  risk_before: number
  risk_after: number
  meets_target: boolean
  recommendation: Candidate | null
  alternatives: Candidate[]
  details: Record<string, unknown>
}

export type Verdict = {
  method: 'causal' | 'naive'
  true_risk_before: number
  true_risk_after: number
  verdict: 'prevented' | 'mitigated' | 'trap' | 'ineffective' | 'no_incident'
}

export type RecommendResult = Header & {
  window: [number, number]
  causal: Recommendation
  naive: Recommendation | null
  verdicts: Verdict[] | null
}

export type RelearnResult = Header & {
  status: string
  change_point: number | null
  detected_at: number | null
  changed_nodes: string[]
  edges_added: [string, string][]
  edges_removed: [string, string][]
  edges_retained: [string, string][]
  unobserved: string[]
  graph: GraphView
}
