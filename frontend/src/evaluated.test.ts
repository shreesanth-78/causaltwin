/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

import { PHASES, REQUIREMENTS } from './config'
import { PLACEHOLDER, headlineFrom } from './evaluated'
import type { Scoreboard } from './types'

const board: Scoreboard = {
  benchmark: {
    metrics: [
      { id: 'graph_f1', label: 'Graph F1', value: 0.7, display: '0.70', detail: '', source: { file: 'evaluation/model_report.json', field: 'discovery.f1' } },
    ],
    missing: [],
    court: {
      total_incidents: 40,
      evaluated_incidents: 36,
      no_incident_count: 4,
      causal: { prevention_rate: 1.0 },
      naive: { prevention_rate: 0.6111, trap_rate: 0.3889 },
    },
  },
  session: null,
}

describe('headlineFrom', () => {
  it('takes the headline figures from the evaluation reports', () => {
    expect(headlineFrom(board)).toEqual({
      source: 'evaluated',
      totalIncidents: 40,
      evaluatedIncidents: 36,
      noIncident: 4,
      causalPrevention: 1.0,
      naivePrevention: 0.6111,
      naiveTrap: 0.3889,
      graphF1: 0.7,
    })
  })

  it('falls back to the labelled placeholders when the API or a report is missing', () => {
    expect(headlineFrom(null)).toBe(PLACEHOLDER)
    expect(headlineFrom({ ...board, benchmark: { ...board.benchmark, court: null } })).toBe(PLACEHOLDER)
    expect(headlineFrom({ ...board, benchmark: { ...board.benchmark, metrics: [] } })).toBe(PLACEHOLDER)
    expect(PLACEHOLDER.source).toBe('placeholder')
  })
})

describe('status config', () => {
  it('marks a roadmap phase done exactly when docs/PROGRESS.md marks it complete', () => {
    const progress = readFileSync(resolve(__dirname, '../../docs/PROGRESS.md'), 'utf-8')
    const rows = [...progress.matchAll(/^\| (\d) \| [^|]+\| ([^|]+)\|/gm)].map((m) => ({ id: Number(m[1]), complete: m[2].includes('Complete') }))
    expect(rows).toHaveLength(PHASES.length)
    for (const row of rows) {
      const phase = PHASES.find((p) => p.id === row.id)!
      expect(phase.status === 'done', `phase ${row.id}`).toBe(row.complete)
    }
  })

  it('links every requirement to a page and gives it a status', () => {
    const all = [...REQUIREMENTS.official, ...REQUIREMENTS.outputs]
    expect(all).toHaveLength(12)
    expect(all.every((r) => r.page && ['simulated', 'live', 'planned'].includes(r.status))).toBe(true)
  })
})
