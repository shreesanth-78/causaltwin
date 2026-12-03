import { describe, expect, it } from 'vitest'

import { confidenceLabel, edgeOnPaths, groundingLabel, metricSource, refutationSummary } from './insights'
import type { EdgeRefutation } from './types'

const base: EdgeRefutation = {
  source: 'config_push',
  target: 'cache_hit_rate',
  lag: 0,
  estimate: -0.8,
  common_causes: [],
  n_rows: 2880,
  verdict: 'robust',
  reason: '',
  tests: [
    { name: 'placebo_treatment', new_effect: 0, p_value: 0.4, passed: true, note: '' },
    { name: 'random_common_cause', new_effect: -0.8, p_value: 0.5, passed: true, note: '' },
    { name: 'data_subset', new_effect: -0.79, p_value: 0.45, passed: true, note: '' },
  ],
  source_of_result: 'live',
  graph_version: 1,
}

describe('refutationSummary', () => {
  it('reports robust edges with the refuters that passed and where they ran', () => {
    const s = refutationSummary(base)
    expect(s.tone).toBe('good')
    expect(s.label).toBe('Robust')
    expect(s.detail).toBe('3/3 refuters passed · refuted on this session')
  })

  it('names the failed refuters of a fragile edge', () => {
    const fragile = { ...base, verdict: 'fragile' as const, tests: base.tests.map((t, i) => ({ ...t, passed: i !== 0 })) }
    expect(refutationSummary(fragile).detail).toContain('failed: placebo treatment')
    expect(refutationSummary(fragile).tone).toBe('bad')
  })

  it('handles edges with no result and report-sourced results', () => {
    expect(refutationSummary(null).tone).toBe('neutral')
    const report = { ...base, verdict: 'inconclusive' as const, reason: 'treatment is constant', source_of_result: 'confidence_report' as const }
    expect(refutationSummary(report).detail).toBe('treatment is constant · from the confidence report')
  })
})

describe('labels', () => {
  it('describes confidence with its basis', () => {
    expect(confidenceLabel({ confidence: 'high', confidence_basis: 'bootstrap', stability: 0.94, support: 1 })).toBe('High · 94% bootstrap stability')
    expect(confidenceLabel({ confidence: undefined, confidence_basis: undefined, stability: undefined, support: 0.5 })).toBe('Low · 50% window support')
  })

  it('finds an edge only as a consecutive hop on a path', () => {
    const paths = [['config_push', 'cache_hit_rate', 'error_rate', 'outage']]
    expect(edgeOnPaths('cache_hit_rate', 'error_rate', paths)).toBe(true)
    expect(edgeOnPaths('config_push', 'error_rate', paths)).toBe(false)
  })

  it('summarises grounding and metric sources', () => {
    expect(groundingLabel({ grounded: true, numbers_checked: 22, unsupported_numbers: [], unsupported_terms: [] }).label).toContain('22 numbers')
    const bad = groundingLabel({ grounded: false, numbers_checked: 3, unsupported_numbers: ['47%'], unsupported_terms: ['memory'] })
    expect(bad).toEqual({ label: 'Not grounded: 47%, memory', tone: 'bad' })
    expect(
      metricSource({ id: 'graph_f1', label: 'Graph F1', value: 0.7, display: '0.70', detail: '', source: { file: 'evaluation/model_report.json', field: 'discovery.f1' } }),
    ).toBe('evaluation/model_report.json · discovery.f1')
  })
})
