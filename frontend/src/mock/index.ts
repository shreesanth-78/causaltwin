/**
 * Mock data layer: every figure shown in the dashboard comes from here and is labelled
 * "Simulated demo data" in the UI. Values mirror the dashboard design.
 */

export const INCIDENTS = 147

export const court = {
  incidents: INCIDENTS,
  baselineRisk: 0.71,
  naive: { lever: 'cpu', change: -20, risk: 0.68, successRate: 0.31 },
  causal: { lever: 'db_pool', change: -7, risk: 0.12, successRate: 0.89 },
}

export const scoreboard = {
  incidents: INCIDENTS,
  graphF1: 0.91,
  precision: 0.94,
  recall: 0.89,
  predError: 0.038,
  causalWin: court.causal.successRate,
  naiveWin: court.naive.successRate,
}

export const recommendation = {
  lever: 'db_pool',
  change: court.causal.change,
  riskBefore: court.baselineRisk,
  riskAfter: court.causal.risk,
  ci: [0.09, 0.17] as [number, number],
  stability: 0.94,
  cost: 2.3,
  /** Cost-risk Pareto frontier: x = cost units, y = residual risk. */
  pareto: [
    { cost: 0.8, risk: 0.52 },
    { cost: 1.4, risk: 0.31 },
    { cost: 2.3, risk: 0.12 },
    { cost: 4.1, risk: 0.07 },
  ],
  chosenCost: 2.3,
}

export const narrative = {
  chips: { rootCause: 'DB contention', propagationSeconds: 11.4, rejected: 3, stability: 0.94 },
}

export const telemetry = {
  rateHz: 1.25,
  prefill: 300,
  maxBuffer: 600,
  riskThreshold: 0.7,
  currentRisk: 0.16,
}
