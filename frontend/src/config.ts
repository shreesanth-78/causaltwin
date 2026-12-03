/** Build-time switches, status configuration and project placeholders. Copy lives in content.ts. */

import type { PageId } from './content'

/** True when the dashboard runs on the mock data layer (set VITE_USE_MOCK=true). */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

/**
 * Where the API lives. Empty (the default) means the same origin: Vite proxies /api in
 * development and nginx does in Docker. A hosted build sets VITE_API_BASE to the API's own
 * origin (for example https://causaltwin-api.onrender.com), which the API allows via CORS.
 */
export const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/+$/, '')
/** True when the dashboard talks to a separately hosted API (it may need to wake up). */
export const HOSTED_API = API_BASE !== ''

/**
 * Simulation runs per request. A hosted API on a small free instance gets fewer runs so the
 * court and what-ifs finish in a minute or two; locally the API's defaults (20 / 10) apply.
 */
export const RUNS: { n_runs?: number; judge_runs?: number; truth_runs?: number } = HOSTED_API
  ? { n_runs: 10, judge_runs: 6, truth_runs: 6 }
  : {}

/** Backend health endpoint. */
export const HEALTH_URL = `${API_BASE}/api/health`
export const HEALTH_POLL_MS = 15000

export type PhaseStatus = 'done' | 'in-progress' | 'planned'

/**
 * Build phases, mirroring docs/PROGRESS.md. Update a status here when a phase finishes;
 * the Roadmap page renders straight from this array.
 */
export const PHASES: { id: number; name: string; status: PhaseStatus }[] = [
  { id: 0, name: 'Setup', status: 'done' },
  { id: 1, name: 'Simulator and ground truth', status: 'done' },
  { id: 2, name: 'Causal discovery', status: 'done' },
  { id: 3, name: 'Structural model and what-if', status: 'done' },
  { id: 4, name: 'Recommendation and Correlation Trap', status: 'done' },
  { id: 5, name: 'Confidence and drift', status: 'done' },
  { id: 6, name: 'API and dashboard', status: 'done' },
  { id: 7, name: 'Explanation and scoreboard', status: 'done' },
  { id: 8, name: 'Hardening and deploy', status: 'done' },
  { id: 9, name: 'Demo and submission', status: 'in-progress' },
]

export type RequirementStatus = 'simulated' | 'live' | 'planned'

/**
 * Requirement coverage: status and the page that shows each item (labels in content.ts).
 * 'live' = served by the backend in live mode (the same pages show labelled mock data in mock mode).
 */
export const REQUIREMENTS: {
  official: { id: string; page: PageId; status: RequirementStatus }[]
  outputs: { id: string; page: PageId; status: RequirementStatus }[]
} = {
  official: [
    { id: 'ingest', page: 'telemetry', status: 'live' },
    { id: 'discover', page: 'graph', status: 'live' },
    { id: 'separate', page: 'recommendation', status: 'live' },
    { id: 'simulate', page: 'what-if', status: 'live' },
    { id: 'predict', page: 'what-if', status: 'live' },
    { id: 'recommend', page: 'recommendation', status: 'live' },
  ],
  outputs: [
    { id: 'engine', page: 'results', status: 'live' },
    { id: 'graph', page: 'graph', status: 'live' },
    { id: 'whatif', page: 'what-if', status: 'live' },
    { id: 'recommendation', page: 'recommendation', status: 'live' },
    { id: 'confidence', page: 'results', status: 'live' },
    { id: 'dataset', page: 'telemetry', status: 'live' },
  ],
}

/** Project links and credits: placeholders until filled in. */
export const PROJECT = {
  builder: '[Builder name]',
  githubUrl: '',
  videoUrl: '',
}
