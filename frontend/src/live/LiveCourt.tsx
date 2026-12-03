import { useState } from 'react'
import { CartesianGrid, ReferenceDot, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'

import { api } from '../api'
import { HOSTED_API, RUNS } from '../config'
import { Icon } from '../components/icons'
import { Button, Card, CardHeader, Eyebrow, SimBadge } from '../components/ui'
import { live as copy, recommendationPage } from '../content'
import { num, pct } from '../format'
import { navigate } from '../router'
import type { Recommendation, Verdict } from '../types'
import { useLiveSession } from './context'

const VERDICT_STYLE: Record<Verdict['verdict'], string> = {
  prevented: 'bg-emerald-100 text-emerald-700',
  mitigated: 'bg-sky-100 text-sky-700',
  trap: 'bg-rose-100 text-rose-700',
  ineffective: 'bg-amber-100 text-amber-700',
  no_incident: 'bg-slate-100 text-slate-600',
}

function Side({ rec, verdict, tone }: { rec: Recommendation | null; verdict?: Verdict; tone: 'naive' | 'causal' }) {
  const naive = tone === 'naive'
  const best = rec?.recommendation
  return (
    <div className={`rounded-xl border p-4 ${naive ? 'border-orange-200 bg-orange-50/60' : 'border-emerald-200 bg-emerald-50/60'}`}>
      <div className="flex items-center justify-between">
        <Eyebrow className={naive ? 'text-orange-500' : 'text-emerald-600'}>{naive ? copy.court.naiveTag : copy.court.causalTag}</Eyebrow>
        {verdict && <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${VERDICT_STYLE[verdict.verdict]}`}>{copy.court.verdict[verdict.verdict]}</span>}
      </div>
      <div className="mt-2 text-lg font-semibold text-slate-900">{best ? best.actions.join(' + ') : copy.court.none}</div>
      {best && (
        <div className="font-mono text-xs text-slate-500">
          {best.settings.map((s) => `do(${s.variable} = ${num(s.value, s.variable === 'cache_hit_rate' ? 3 : 1)})`).join(', ')}
        </div>
      )}
      {rec && (
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs tabular-nums text-slate-600">
          <span>{copy.court.predicted(pct(rec.risk_before, 0), pct(rec.risk_after, 0))}</span>
          {verdict && <span className="font-semibold text-slate-800">{copy.court.trueRisk(pct(verdict.true_risk_before, 0), pct(verdict.true_risk_after, 0))}</span>}
          {best && <span>{recommendationPage.cost}: {num(best.cost)}</span>}
        </div>
      )}
    </div>
  )
}

/** Runs the causal and naive recommenders on the session and judges both in simulator forks. */
export default function LiveCourt() {
  const { header } = useLiveSession()
  // Kept in the shared session so the verdicts survive page changes.
  const { court: result, setCourt: setResult } = useLiveSession()
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async () => {
    if (!header) return
    setRunning(true)
    setError(null)
    try {
      setResult(await api.recommend(header.id, { horizon: 60, judge: true, n_runs: RUNS.n_runs, judge_runs: RUNS.judge_runs }))
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  const verdict = (m: 'causal' | 'naive') => result?.verdicts?.find((v) => v.method === m)
  const causal = result?.causal
  const best = causal?.recommendation
  const points = (causal?.alternatives ?? []).map((c) => ({ cost: c.cost, risk: c.risk }))
  const apply = best?.settings[0]

  return (
    <>
      <Card className="p-6">
        <CardHeader
          eyebrow={copy.court.eyebrow}
          title={copy.court.title}
          right={
            <>
              <SimBadge live />
              <Button icon="scale" disabled={running} onClick={() => void run()}>
                {running ? copy.court.running : copy.court.run}
              </Button>
            </>
          }
        />
        {running && HOSTED_API && <p className="mt-3 text-xs text-amber-700">{copy.court.slowHint}</p>}
        {error && <p className="mt-3 text-sm text-rose-600">{error}</p>}
        {result ? (
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <Side rec={result.naive} verdict={verdict('naive')} tone="naive" />
            <Side rec={result.causal} verdict={verdict('causal')} tone="causal" />
          </div>
        ) : (
          <p className="mt-4 rounded-xl border border-dashed border-slate-200 p-5 text-sm text-slate-500">{copy.court.hint}</p>
        )}
      </Card>
      {causal && best && (
        <Card className="p-6">
          <CardHeader eyebrow={recommendationPage.eyebrow} title={copy.court.alternatives} />
          <div className="mt-4 h-[260px]">
            <ResponsiveContainer>
              <ScatterChart margin={{ top: 16, right: 24, bottom: 18, left: 8 }}>
                <CartesianGrid stroke="#e2e8f0" />
                <XAxis dataKey="cost" type="number" name={recommendationPage.paretoX} tick={{ fontSize: 10, fill: '#64748b' }} label={{ value: recommendationPage.paretoX, position: 'insideBottom', offset: -12, fontSize: 11, fill: '#475569' }} />
                <YAxis dataKey="risk" type="number" domain={[0, 1]} tickFormatter={(v: number) => pct(v, 0)} width={44} tick={{ fontSize: 10, fill: '#64748b' }} label={{ value: recommendationPage.paretoY, angle: -90, position: 'insideLeft', offset: 4, fontSize: 11, fill: '#475569', style: { textAnchor: 'middle' } }} />
                <Tooltip formatter={(v, name) => (name === recommendationPage.paretoX ? num(Number(v)) : pct(Number(v), 0))} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                <Scatter data={points} fill="#6366f1" isAnimationActive={false} />
                <ReferenceDot x={best.cost} y={best.risk} r={9} fill="none" stroke="#059669" strokeWidth={2.5} label={{ value: recommendationPage.chosen, position: 'top', fontSize: 11, fill: '#059669' }} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          {apply && (
            <div className="mt-3 flex items-center justify-end gap-3 text-xs text-slate-500">
              <Icon name="flask" className="h-4 w-4" />
              {recommendationPage.applyHint}
              <Button icon="check" onClick={() => navigate('what-if', { lever: apply.variable, value: apply.value })}>
                {recommendationPage.apply}
              </Button>
            </div>
          )}
        </Card>
      )}
    </>
  )
}
