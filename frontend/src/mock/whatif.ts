/**
 * Mock intervention model (simulated demo data). Outage risk is a logistic function of
 * percentage changes to the levers, calibrated to the design's figures:
 * baseline 71 % (90 % CI 67-77 %), CPU -20 % -> 68 %, DB pool -7 % -> 12 % (CI 9-17 %).
 */

import { court } from './index'

export type LeverId = 'traffic' | 'cpu' | 'cache' | 'db_pool' | 'retry'
export type Settings = Record<LeverId, number>

export const LEVER_IDS: LeverId[] = ['traffic', 'cpu', 'cache', 'db_pool', 'retry']
export const EXOGENOUS: LeverId[] = ['traffic']
export const RANGE = { min: -30, max: 30, step: 1 }
export const HORIZON_MIN = 30

const logit = (p: number) => Math.log(p / (1 - p))
const sigmoid = (x: number) => 1 / (1 + Math.exp(-x))

const BASE = logit(court.baselineRisk)
const DB_SHIFT = logit(court.causal.risk) - BASE
/** Change in log-odds of outage per +1 % on each lever. */
const SLOPE: Settings = {
  traffic: 0.03,
  cpu: (logit(court.naive.risk) - BASE) / court.naive.change,
  cache: -0.06,
  db_pool: DB_SHIFT / court.causal.change,
  retry: 0.05,
}
/** CI half-widths in log-odds at baseline and at the recommended fix. */
const CI_BASE = { lo: BASE - logit(0.67), hi: logit(0.77) - BASE }
const CI_FIX = { lo: logit(court.causal.risk) - logit(0.09), hi: logit(0.17) - logit(court.causal.risk) }

export const ZERO: Settings = { traffic: 0, cpu: 0, cache: 0, db_pool: 0, retry: 0 }

export const PRESETS: { id: 'cpu' | 'db'; settings: Settings }[] = [
  { id: 'cpu', settings: { ...ZERO, cpu: court.naive.change } },
  { id: 'db', settings: { ...ZERO, db_pool: court.causal.change } },
]

function shift(s: Settings): number {
  return LEVER_IDS.reduce((acc, k) => acc + SLOPE[k] * s[k], 0)
}

export function predict(s: Settings): { risk: number; ci: [number, number] } {
  const d = shift(s)
  const x = BASE + d
  const w = Math.min(1, Math.abs(d) / Math.abs(DB_SHIFT))
  const lo = CI_BASE.lo + w * (CI_FIX.lo - CI_BASE.lo)
  const hi = CI_BASE.hi + w * (CI_FIX.hi - CI_BASE.hi)
  return { risk: sigmoid(x), ci: [sigmoid(x - lo), sigmoid(x + hi)] }
}

export const BASELINE = predict(ZERO)

/** Risk over the horizon: baseline, intervened (applied at minute 2) and its CI band. */
export function trajectory(s: Settings) {
  const after = predict(s)
  const out = []
  for (let m = 0; m <= HORIZON_MIN; m++) {
    const wiggle = 0.012 * Math.sin(m / 2.3)
    const k = m < 2 ? 0 : 1 - Math.exp(-(m - 2) / 3.5)
    const mix = (a: number, b: number) => a + (b - a) * k
    const base = BASELINE.risk + wiggle
    out.push({
      minute: m,
      baseline: base,
      intervened: mix(BASELINE.risk, after.risk) + wiggle * (1 - k),
      band: [mix(BASELINE.ci[0], after.ci[0]), mix(BASELINE.ci[1], after.ci[1])] as [number, number],
    })
  }
  return out
}
