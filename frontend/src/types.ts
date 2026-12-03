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

export type RefutationTest = {
  name: string
  new_effect: number | null
  p_value: number | null
  passed: boolean | null
  note: string
}

export type EdgeRefutation = {
  source: string
  target: string
  lag: number
  estimate: number | null
  common_causes: string[]
  n_rows: number
  verdict: 'robust' | 'fragile' | 'inconclusive'
  reason: string
  tests: RefutationTest[]
  /** 'live': refuted on this session's data; 'confidence_report': from the evaluation. */
  source_of_result: 'live' | 'confidence_report'
  graph_version?: number
}

export type GraphEdge = {
  source: string
  target: string
  lags: number[]
  support: number
  kind: 'directed' | 'undirected'
  status: 'kept' | 'added' | 'removed' | 'retained'
  confidence?: 'high' | 'medium' | 'low'
  /** 'bootstrap': from the evaluation's resampling; 'window_support': share of windows. */
  confidence_basis?: 'bootstrap' | 'window_support'
  stability?: number
  direction_agreement?: number | null
  refutation?: EdgeRefutation | null
  in_truth?: boolean
}

export type GraphScore = { f1: number; precision: number; recall: number; shd: number; regime: string | null }

export type GraphView = { version: number; nodes: GraphNode[]; edges: GraphEdge[]; score?: GraphScore }

export type NarrativeSection = { title: string; text: string }

export type Grounding = {
  grounded: boolean
  numbers_checked: number
  unsupported_numbers: string[]
  unsupported_terms: string[]
}

export type NarrativeResult = {
  time: number
  mode: 'mock' | 'llm'
  requested_mode: 'mock' | 'llm'
  fallback_reason: string | null
  headline: string
  severity: 'ok' | 'warning' | 'critical'
  sections: NarrativeSection[]
  grounding: Grounding
  facts: { paths: string[][]; clock: string } & Record<string, unknown>
}

export type ScoreMetric = {
  id: string
  label: string
  value: number
  display: string
  detail: string
  source: { file: string; field: string }
}

export type SessionScore = {
  id: string
  time: number
  fast: boolean
  graph_score: GraphScore
  initial_graph_score: GraphScore | null
  relearns: number
  court_runs: number
  judged_runs: number
  verdicts: Record<string, Record<string, number>>
  incidents: { injected: number; background: number }
  outage_minutes: number
  streamed_minutes: number
}

export type Scoreboard = {
  benchmark: { metrics: ScoreMetric[]; missing: string[] } & Record<string, unknown>
  session: SessionScore | null
}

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
