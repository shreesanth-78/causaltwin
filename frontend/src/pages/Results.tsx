import { useEffect, useState } from 'react'

import { api } from '../api'
import { Icon } from '../components/icons'
import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { USE_MOCK } from '../config'
import { banners, insights as insightsCopy, live as liveCopy, nodeLabels, resultsPage as copy } from '../content'
import { LABELS } from '../format'
import { TONE_CLASS, confidenceLabel, groundingLabel, metricSource, refutationSummary } from '../insights'
import { useLiveSession } from '../live/context'
import SessionGate from '../live/SessionGate'
import { narrative, scoreboard } from '../mock'
import { EDGES, stabilityTier } from '../mock/graph'
import type { EdgeRefutation, NarrativeResult, Scoreboard } from '../types'

const pct = (p: number) => `${Math.round(p * 100)}%`
const TIER_BAR = { high: 'bg-indigo-500', medium: 'bg-sky-400', low: 'bg-amber-400' }
const TIER_PILL = { high: 'bg-indigo-50 text-indigo-700', medium: 'bg-sky-50 text-sky-700', low: 'bg-amber-50 text-amber-700' }

function MockResults() {
  const metrics: { label: string; value: string; color: string }[] = [
    { label: copy.metrics.f1, value: scoreboard.graphF1.toFixed(2), color: 'text-indigo-600' },
    { label: copy.metrics.precision, value: scoreboard.precision.toFixed(2), color: 'text-slate-900' },
    { label: copy.metrics.recall, value: scoreboard.recall.toFixed(2), color: 'text-slate-900' },
    { label: copy.metrics.predError, value: scoreboard.predError.toFixed(3), color: 'text-slate-900' },
    { label: copy.metrics.causalWin, value: pct(scoreboard.causalWin), color: 'text-emerald-600' },
    { label: copy.metrics.naiveWin, value: pct(scoreboard.naiveWin), color: 'text-orange-500' },
  ]
  return (
    <>
      <div className="grid gap-6 lg:grid-cols-[1fr_1.5fr]">
        <Card className="p-6">
          <CardHeader
            eyebrow={copy.confidenceEyebrow}
            title={copy.confidenceTitle}
            right={<SimBadge />}
          />
          <div className="mt-5 grid grid-cols-2 gap-3">
            {copy.checks.map((c) => (
              <div key={c} className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                <span className="grid h-5 w-5 place-items-center rounded-full bg-emerald-100 text-emerald-600">
                  <Icon name="check" className="h-3 w-3" />
                </span>
                {c}
              </div>
            ))}
          </div>
          <div className="mt-5 flex items-center justify-between text-[11px] text-slate-500">
            <span>{copy.edgeStability}</span>
            <span className="flex items-center gap-2">
              {copy.low}
              <span className="h-1.5 w-28 rounded-full bg-gradient-to-r from-sky-200 to-indigo-600" />
              {copy.high}
            </span>
          </div>
        </Card>
        <Card className="p-6">
          <CardHeader
            eyebrow={copy.scoreEyebrow}
            title={insightsCopy.results.placeholderTitle}
            right={
              <>
                <SimBadge />
                <span className="font-mono text-[10px] uppercase text-slate-500">{copy.incidents(scoreboard.incidents)}</span>
              </>
            }
          />
          <div className="mt-6 grid grid-cols-3 gap-6 md:grid-cols-6">
            {metrics.map((m) => (
              <div key={m.label}>
                <div className="text-[11px] uppercase tracking-widest text-slate-500">{m.label}</div>
                <div className={`mt-1 font-mono text-xl font-semibold tabular-nums ${m.color}`}>{m.value}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
      <Card className="p-6">
        <CardHeader eyebrow={copy.edgesEyebrow} title={copy.edgesTitle} right={<SimBadge />} />
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wider text-slate-400">
            <tr className="border-b border-slate-100">
              <th className="py-2 font-medium">{copy.edgeCols.edge}</th>
              <th className="py-2 font-medium">{copy.edgeCols.lag}</th>
              <th className="w-[34%] py-2 font-medium">{copy.edgeCols.stability}</th>
              <th className="py-2 font-medium">{copy.edgeCols.tier}</th>
              <th className="py-2 font-medium">{copy.edgeCols.refutation}</th>
            </tr>
          </thead>
          <tbody>
            {EDGES.map((e) => {
              const tier = stabilityTier(e.stability)
              return (
                <tr key={`${e.source}-${e.target}`} className="border-b border-slate-50 last:border-0">
                  <td className="py-2 text-slate-800">
                    {nodeLabels[e.source]} <span className="text-slate-400">→</span> {nodeLabels[e.target]}
                  </td>
                  <td className="py-2 font-mono tabular-nums text-slate-600">{e.lagSeconds}s</td>
                  <td className="py-2">
                    <div className="flex items-center gap-3">
                      <div className="h-1.5 flex-1 rounded-full bg-slate-100">
                        <div className={`h-1.5 rounded-full ${TIER_BAR[tier]}`} style={{ width: pct(e.stability) }} />
                      </div>
                      <span className="w-10 text-right font-mono text-xs tabular-nums text-slate-600">{pct(e.stability)}</span>
                    </div>
                  </td>
                  <td className="py-2">
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${TIER_PILL[tier]}`}>{copy.tiers[tier]}</span>
                  </td>
                  <td className="py-2">
                    <span className={`text-xs ${e.refutation === 'passed' ? 'text-emerald-600' : 'text-amber-600'}`}>{copy.refutations[e.refutation]}</span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </Card>
      <Card className="p-6">
        <CardHeader
          eyebrow={copy.narrativeEyebrow}
          title={copy.narrativeTitle}
          right={<SimBadge />}
        />
        <p className="mt-4 max-w-5xl text-[15px] leading-relaxed text-slate-700">{copy.narrative}</p>
        <div className="mt-4 flex flex-wrap gap-2 text-[11px]">
          {[
            copy.chips.rootCause(narrative.chips.rootCause),
            copy.chips.propagation(narrative.chips.propagationSeconds),
            copy.chips.rejected(narrative.chips.rejected),
            copy.chips.stability(pct(narrative.chips.stability)),
          ].map((c) => (
            <span key={c} className="rounded-full border border-indigo-100 bg-indigo-50 px-3 py-1 text-indigo-700">
              {c}
            </span>
          ))}
        </div>
      </Card>
    </>
  )
}

// --- evaluated benchmark (any mode) ----------------------------------------------------

function EvaluatedScoreboard({ board, offline }: { board: Scoreboard | null; offline: boolean }) {
  const r = insightsCopy.results
  return (
    <Card className="p-6">
      <CardHeader eyebrow={r.evaluatedEyebrow} title={r.evaluatedTitle} right={<SimBadge kind="evaluated" />} />
      {offline && <p className="mt-4 text-sm text-slate-500">{r.offline}</p>}
      {board && board.benchmark.missing.length > 0 && <p className="mt-3 text-xs text-amber-700">{r.missing(board.benchmark.missing.join(', '))}</p>}
      {board && (
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
          {board.benchmark.metrics.map((m) => (
            <div key={m.id} className="rounded-xl border border-indigo-100 bg-indigo-50/30 p-3" title={metricSource(m)}>
              <div className="text-[11px] uppercase tracking-wider text-slate-500">{m.label}</div>
              <div className="mt-1 font-mono text-xl font-semibold tabular-nums text-indigo-700">{m.display}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">{m.detail}</div>
              <div className="mt-2 truncate font-mono text-[10px] text-slate-400">{m.source.file.replace('evaluation/', '')}</div>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

function useScoreboard(sid?: string, refreshKey = 0) {
  const [board, setBoard] = useState<Scoreboard | null>(null)
  const [offline, setOffline] = useState(false)
  useEffect(() => {
    let cancelled = false
    api
      .scoreboard(sid)
      .then((b) => {
        if (cancelled) return
        setBoard(b)
        setOffline(false)
      })
      .catch(() => !cancelled && setOffline(true))
    return () => {
      cancelled = true
    }
  }, [sid, refreshKey])
  return { board, offline }
}

// --- live session ----------------------------------------------------------------------

function LiveResults() {
  const { header, graph } = useLiveSession()
  const r = insightsCopy.results
  const [tick, setTick] = useState(0)
  const { board, offline } = useScoreboard(header?.id, tick)
  const [story, setStory] = useState<NarrativeResult | null>(null)
  const [refuted, setRefuted] = useState<Record<string, EdgeRefutation>>({})
  const [running, setRunning] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const sid = header?.id

  useEffect(() => {
    if (!sid) return
    let cancelled = false
    api
      .narrative(sid)
      .then((n) => !cancelled && setStory(n))
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : String(e)))
    return () => {
      cancelled = true
    }
  }, [sid, tick])

  const s = board?.session
  const version = graph?.version ?? 1
  const edges = (graph?.edges ?? []).filter((e) => e.status !== 'removed')
  const run = async (source: string, target: string) => {
    if (!sid) return
    setRunning(`${source}-${target}`)
    setError(null)
    try {
      const res = await api.refute(sid, source, target)
      setRefuted((prev) => ({ ...prev, [`${version}:${source}-${target}`]: res }))
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(null)
    }
  }
  const grounding = story ? groundingLabel(story.grounding) : null

  return (
    <>
      <EvaluatedScoreboard board={board} offline={offline} />
      <Card className="p-6">
        <CardHeader eyebrow={r.sessionEyebrow} title={r.sessionTitle} right={<SimBadge live />} />
        {s && (
          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: r.sessionGraph, value: s.graph_score.f1.toFixed(2), detail: liveCopy.graph.score(version) },
              {
                label: r.sessionCourt,
                value: `${s.judged_runs}/${s.court_runs}`,
                detail: r.sessionVerdicts(s.verdicts.causal?.prevented ?? 0, s.verdicts.causal?.trap ?? 0),
              },
              { label: r.sessionRelearns, value: String(s.relearns), detail: s.fast ? liveCopy.fast : '' },
              { label: liveCopy.telemetry.inject, value: String(s.incidents.injected + s.incidents.background), detail: r.sessionIncidents(s.incidents.injected, s.incidents.background) },
            ].map((m) => (
              <div key={m.label} className="rounded-xl border border-emerald-100 bg-emerald-50/30 p-3">
                <div className="text-[11px] uppercase tracking-wider text-slate-500">{m.label}</div>
                <div className="mt-1 font-mono text-xl font-semibold tabular-nums text-emerald-700">{m.value}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">{m.detail}</div>
              </div>
            ))}
          </div>
        )}
      </Card>
      <Card className="p-6">
        <CardHeader
          eyebrow={r.narrativeEyebrow}
          title={story?.headline ?? copy.narrativeTitle}
          right={
            <>
              {story && <span className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-slate-600">{r.mode(story.mode)}</span>}
              {grounding && <span className={`rounded-full border px-2.5 py-1 text-[11px] font-medium ${TONE_CLASS[grounding.tone]}`}>{grounding.label}</span>}
              <Button variant="secondary" icon="refresh" onClick={() => setTick((t) => t + 1)}>
                {r.refresh}
              </Button>
            </>
          }
        />
        {story?.fallback_reason && story.requested_mode === 'llm' && <p className="mt-3 text-xs text-amber-700">{r.fallback(story.fallback_reason)}</p>}
        {story && (
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            {story.sections.map((sec) => (
              <div key={sec.title} className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">{sec.title}</div>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">{sec.text}</p>
              </div>
            ))}
          </div>
        )}
        {error && <p className="mt-3 text-sm text-rose-600">{error}</p>}
      </Card>
      <Card className="p-6">
        <CardHeader eyebrow={copy.edgesEyebrow} title={r.edgesTitle} right={<SimBadge live />} />
        <p className="mt-1 text-xs text-slate-500">{r.edgesHint}</p>
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wider text-slate-400">
            <tr className="border-b border-slate-100">
              <th className="py-2 font-medium">{copy.edgeCols.edge}</th>
              <th className="py-2 font-medium">{copy.edgeCols.stability}</th>
              <th className="py-2 font-medium">{copy.edgeCols.refutation}</th>
              <th className="py-2" />
            </tr>
          </thead>
          <tbody>
            {edges.map((e) => {
              const key = `${e.source}-${e.target}`
              const res = refuted[`${version}:${key}`] ?? e.refutation ?? null
              const sum = refutationSummary(res)
              return (
                <tr key={key} className="border-b border-slate-50 last:border-0">
                  <td className="py-2 text-slate-800">
                    {LABELS[e.source] ?? e.source} <span className="text-slate-400">→</span> {LABELS[e.target] ?? e.target}
                  </td>
                  <td className="py-2 text-xs tabular-nums text-slate-600">{confidenceLabel(e)}</td>
                  <td className="py-2">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${TONE_CLASS[sum.tone]}`} title={sum.detail}>
                      {sum.label}
                    </span>
                  </td>
                  <td className="py-2 text-right">
                    {e.kind === 'directed' && (
                      <button
                        type="button"
                        disabled={running !== null}
                        onClick={() => void run(e.source, e.target)}
                        className="rounded-md px-2 py-1 text-xs text-indigo-600 hover:bg-indigo-50 disabled:opacity-40"
                      >
                        {running === key ? insightsCopy.refutation.running : insightsCopy.refutation.run}
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </Card>
    </>
  )
}

function MockWithEvaluated() {
  const { board, offline } = useScoreboard()
  return (
    <>
      <EvaluatedScoreboard board={board} offline={offline} />
      <MockResults />
    </>
  )
}

export default function Results() {
  return (
    <>
      <Banner {...banners.results} />
      {USE_MOCK ? (
        <MockWithEvaluated />
      ) : (
        <SessionGate>
          <LiveResults />
        </SessionGate>
      )}
    </>
  )
}
