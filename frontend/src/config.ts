/** Build-time switches, status configuration and project placeholders. Copy lives in content.ts. */

import type { PageId } from './content'

/** True when the dashboard runs on the mock data layer (set VITE_USE_MOCK=true). */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

/** Backend health endpoint (proxied to FastAPI by Vite in development). */
export const HEALTH_URL = '/api/health'
export const HEALTH_POLL_MS = 15000

export type PhaseStatus = 'done' | 'in-progress' | 'planned'

/**
 * Build phases, mirroring docs/PROGRESS.md. Update a status here when a phase finishes;
 * the Roadmap page renders straight from this array.
 */
export const PHASES: { id: number; name: string; status: PhaseStatus }[] = [
  { id: 0, name: 'Setup', status: 'planned' },
  { id: 1, name: 'Simulator and ground truth', status: 'planned' },
  { id: 2, name: 'Causal discovery', status: 'planned' },
  { id: 3, name: 'Structural model and what-if', status: 'planned' },
  { id: 4, name: 'Recommendation and Correlation Trap', status: 'planned' },
  { id: 5, name: 'Confidence and drift', status: 'planned' },
  { id: 6, name: 'API and dashboard', status: 'in-progress' },
  { id: 7, name: 'Explanation and scoreboard', status: 'planned' },
  { id: 8, name: 'Hardening and deploy', status: 'planned' },
  { id: 9, name: 'Demo and submission', status: 'planned' },
]

export type RequirementStatus = 'simulated' | 'live' | 'planned'

/** Requirement coverage: status and the page that shows each item (labels in content.ts). */
export const REQUIREMENTS: {
  official: { id: string; page: PageId; status: RequirementStatus }[]
  outputs: { id: string; page: PageId; status: RequirementStatus }[]
} = {
  official: [
    { id: 'ingest', page: 'telemetry', status: 'simulated' },
    { id: 'discover', page: 'graph', status: 'simulated' },
    { id: 'separate', page: 'problem', status: 'simulated' },
    { id: 'simulate', page: 'what-if', status: 'simulated' },
    { id: 'predict', page: 'what-if', status: 'simulated' },
    { id: 'recommend', page: 'recommendation', status: 'simulated' },
  ],
  outputs: [
    { id: 'engine', page: 'how', status: 'simulated' },
    { id: 'graph', page: 'graph', status: 'simulated' },
    { id: 'whatif', page: 'what-if', status: 'simulated' },
    { id: 'recommendation', page: 'recommendation', status: 'simulated' },
    { id: 'confidence', page: 'results', status: 'simulated' },
    { id: 'dataset', page: 'telemetry', status: 'simulated' },
  ],
}

/** Project links and credits: placeholders until filled in. */
export const PROJECT = {
  builder: '[Builder name]',
  githubUrl: '',
  videoUrl: '',
}
