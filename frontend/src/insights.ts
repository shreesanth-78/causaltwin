/** Pure helpers that turn backend explanation data into display labels (unit tested). */

import { insights as copy } from './content'
import type { EdgeRefutation, GraphEdge, Grounding, ScoreMetric } from './types'

export type Tone = 'good' | 'warn' | 'bad' | 'neutral'

export function refutationSummary(r: EdgeRefutation | null | undefined): { label: string; detail: string; tone: Tone } {
  if (!r) return { label: copy.refutation.none, detail: copy.refutation.noneDetail, tone: 'neutral' }
  const ran = r.tests.filter((t) => t.passed !== null)
  const passed = ran.filter((t) => t.passed).length
  const where = r.source_of_result === 'live' ? copy.refutation.live : copy.refutation.report
  if (r.verdict === 'robust') return { label: copy.refutation.robust, detail: copy.refutation.passed(passed, ran.length, where), tone: 'good' }
  if (r.verdict === 'fragile') {
    const failed = ran.filter((t) => !t.passed).map((t) => t.name.replace(/_/g, ' '))
    return { label: copy.refutation.fragile, detail: copy.refutation.failed(failed.join(', '), where), tone: 'bad' }
  }
  return { label: copy.refutation.inconclusive, detail: `${r.reason} · ${where}`, tone: 'warn' }
}

export function confidenceLabel(e: Pick<GraphEdge, 'confidence' | 'confidence_basis' | 'stability' | 'support'>): string {
  const value = Math.round((e.stability ?? e.support) * 100)
  const tier = copy.tiers[e.confidence ?? 'low']
  const basis = e.confidence_basis === 'bootstrap' ? copy.basis.bootstrap : copy.basis.window
  return `${tier} · ${value}% ${basis}`
}

/** Whether ``source -> target`` is a hop on one of the narrative's causal paths. */
export function edgeOnPaths(source: string, target: string, paths: string[][]): boolean {
  return paths.some((p) => p.some((node, i) => node === source && p[i + 1] === target))
}

export function groundingLabel(g: Grounding): { label: string; tone: Tone } {
  if (g.grounded) return { label: copy.grounding.ok(g.numbers_checked), tone: 'good' }
  return { label: copy.grounding.bad([...g.unsupported_numbers, ...g.unsupported_terms].join(', ')), tone: 'bad' }
}

export function metricSource(m: ScoreMetric): string {
  return `${m.source.file} · ${m.source.field}`
}

export const TONE_CLASS: Record<Tone, string> = {
  good: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  warn: 'bg-amber-50 text-amber-700 border-amber-200',
  bad: 'bg-rose-50 text-rose-700 border-rose-200',
  neutral: 'bg-slate-50 text-slate-600 border-slate-200',
}
