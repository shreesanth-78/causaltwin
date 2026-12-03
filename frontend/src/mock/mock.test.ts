import { describe, expect, it } from 'vitest'

import { court, courtCurve } from './index'
import { createTelemetryStream } from './telemetry'
import { BASELINE, PRESETS, ZERO, predict, trajectory } from './whatif'

const pct = (p: number) => Math.round(p * 100)

describe('mock what-if model', () => {
  it('reproduces the design figures for the two presets', () => {
    expect(pct(BASELINE.risk)).toBe(71)
    expect(BASELINE.ci.map(pct)).toEqual([67, 77])
    const cpu = predict(PRESETS.find((p) => p.id === 'cpu')!.settings)
    const db = predict(PRESETS.find((p) => p.id === 'db')!.settings)
    expect(pct(cpu.risk)).toBe(68)
    expect(pct(db.risk)).toBe(12)
    expect(db.ci.map(pct)).toEqual([9, 17])
  })

  it('starts the trajectory at the baseline and keeps the band around the line', () => {
    const t = trajectory({ ...ZERO, db_pool: -7 })
    expect(pct(t[0].intervened)).toBe(71)
    for (const p of t) {
      expect(p.band[0]).toBeLessThanOrEqual(p.intervened + 1e-9)
      expect(p.band[1]).toBeGreaterThanOrEqual(p.intervened - 1e-9)
    }
  })
})

describe('mock court and telemetry', () => {
  it('keeps the naive curve high and drops the causal one after the fix', () => {
    const naive = courtCurve(court.naive.risk)
    const causal = courtCurve(court.causal.risk)
    expect(naive[40].p).toBeGreaterThan(0.6)
    expect(causal[40].p).toBeLessThan(0.15)
  })

  it('streams deterministically with events on schedule', () => {
    const a = createTelemetryStream(7)
    const b = createTelemetryStream(7)
    const pa = Array.from({ length: 300 }, () => a.next())
    const pb = Array.from({ length: 300 }, () => b.next())
    expect(pa).toEqual(pb)
    expect(a.events.length).toBeGreaterThanOrEqual(2)
    expect(pa.every((p) => p.risk >= 0 && p.risk <= 100)).toBe(true)
  })
})
