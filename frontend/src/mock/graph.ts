/** Mock learned causal graph (simulated demo data). */

export type NodeRole = 'event' | 'metric' | 'outcome'
export type Truth = 'correct' | 'spurious' | 'unstable'

export type MockNode = { id: string; role: NodeRole; confounder?: boolean }
export type MockEdge = {
  source: string
  target: string
  lagSeconds: number
  stability: number
  truth: Truth
  refutation: 'passed' | 'inconclusive'
}

export const NODES: MockNode[] = [
  { id: 'traffic', role: 'event', confounder: true },
  { id: 'deploy', role: 'event' },
  { id: 'cpu', role: 'metric' },
  { id: 'cache', role: 'metric' },
  { id: 'db_pool', role: 'metric' },
  { id: 'queue', role: 'metric' },
  { id: 'p99', role: 'metric' },
  { id: 'retry', role: 'metric' },
  { id: 'outage', role: 'outcome' },
]

export const EDGES: MockEdge[] = [
  { source: 'traffic', target: 'cpu', lagSeconds: 2, stability: 0.97, truth: 'correct', refutation: 'passed' },
  { source: 'traffic', target: 'cache', lagSeconds: 3, stability: 0.88, truth: 'correct', refutation: 'passed' },
  { source: 'deploy', target: 'cache', lagSeconds: 4, stability: 0.58, truth: 'unstable', refutation: 'inconclusive' },
  { source: 'cache', target: 'db_pool', lagSeconds: 1, stability: 0.91, truth: 'correct', refutation: 'passed' },
  { source: 'db_pool', target: 'queue', lagSeconds: 2, stability: 0.94, truth: 'correct', refutation: 'passed' },
  { source: 'queue', target: 'p99', lagSeconds: 1, stability: 0.86, truth: 'correct', refutation: 'passed' },
  { source: 'p99', target: 'retry', lagSeconds: 1, stability: 0.78, truth: 'correct', refutation: 'passed' },
  { source: 'retry', target: 'outage', lagSeconds: 2, stability: 0.89, truth: 'correct', refutation: 'passed' },
]

/** Stability tiers used for edge styling. */
export const STABILITY = { high: 0.85, medium: 0.6 }

export function stabilityTier(s: number): 'high' | 'medium' | 'low' {
  return s >= STABILITY.high ? 'high' : s >= STABILITY.medium ? 'medium' : 'low'
}
