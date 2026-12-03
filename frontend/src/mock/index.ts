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

/** Incident timeline for the court charts (minutes). */
export const courtTimeline = { minutes: 60, incident: [10, 50] as [number, number], fixAt: 18 }

/** Outage probability over the incident for one fix: before, then after it is applied. */
export function courtCurve(after: number): { minute: number; p: number }[] {
  const { minutes, incident, fixAt } = courtTimeline
  const calm = 0.06
  const out = []
  for (let m = 0; m <= minutes; m++) {
    let p: number
    if (m < incident[0]) p = calm
    else if (m < fixAt) p = calm + (court.baselineRisk - calm) * Math.min(1, (m - incident[0]) / 6)
    else if (m <= incident[1]) p = after + (court.baselineRisk - after) * Math.exp(-(m - fixAt) / 2.5)
    else p = calm + (after - calm) * Math.exp(-(m - incident[1]) / 3)
    const wiggle = m >= incident[0] && m <= incident[1] ? 0.015 * Math.sin(m * 1.7) : 0.005 * Math.sin(m)
    out.push({ minute: m, p: Math.max(0, Math.min(1, p + wiggle)) })
  }
  return out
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
