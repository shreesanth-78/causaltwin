import { useState } from 'react'

import { api } from '../api'
import { LABELS, VERDICT_STYLE, num, pct } from '../format'
import type { RecommendResult, Recommendation, Verdict } from '../types'

type Props = { sid: string; disabled: boolean }

function Card({ title, subtitle, rec, verdict, accent }: {
  title: string
  subtitle: string
  rec: Recommendation | null
  verdict?: Verdict
  accent: string
}) {
  const best = rec?.recommendation
  const ranking = rec?.details?.shap_ranking as { feature: string; mean_abs_shap: number }[] | undefined
  return (
    <div className={`rounded-lg border p-3 ${accent}`}>
      <div className="flex items-baseline justify-between">
        <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
        <span className="text-[10px] uppercase tracking-wide text-slate-500">{subtitle}</span>
      </div>
      {!rec || !best ? (
        <p className="mt-2 text-xs text-slate-500">No recommendation.</p>
      ) : (
        <div className="mt-2 space-y-1.5 text-xs">
          <div className="text-base font-semibold text-slate-100">{best.actions.join(' + ')}</div>
          <div className="font-mono text-slate-400">
            {best.settings.map((s) => `do(${s.variable} = ${num(s.value, s.variable === 'cache_hit_rate' ? 3 : 1)})`).join(', ')}
          </div>
          <div className="grid grid-cols-3 gap-1 pt-1">
            <div>
              <div className="text-slate-500">cost</div>
              <div className="font-semibold text-slate-200">{num(best.cost)}</div>
            </div>
            <div>
              <div className="text-slate-500">predicted risk</div>
              <div className="font-semibold text-slate-200">
                {pct(rec.risk_before)} → {pct(rec.risk_after)}
              </div>
            </div>
            <div>
              <div className="text-slate-500">target</div>
              <div className={rec.meets_target ? 'font-semibold text-emerald-300' : 'font-semibold text-amber-300'}>
                {rec.meets_target ? 'met' : 'not met'}
              </div>
            </div>
          </div>
          {ranking && (
            <div className="pt-1 text-slate-500">
              top SHAP: {ranking.slice(0, 4).map((r) => LABELS[r.feature] ?? r.feature).join(' › ')}
            </div>
          )}
          {verdict && (
            <div className={`mt-2 rounded-md border px-2 py-1.5 ${VERDICT_STYLE[verdict.verdict]}`}>
              <span className="font-semibold uppercase">{verdict.verdict.replace('_', ' ')}</span>
              <span className="text-slate-300">
                {' '}· true risk {pct(verdict.true_risk_before)} → {pct(verdict.true_risk_after)}
              </span>
            </div>
          )}
          {rec.alternatives.length > 0 && rec.method === 'causal' && (
            <details className="pt-1 text-slate-400">
              <summary className="cursor-pointer text-slate-500">{rec.alternatives.length} alternatives</summary>
              <ul className="mt-1 max-h-28 space-y-0.5 overflow-y-auto">
                {rec.alternatives.slice(0, 12).map((c) => (
                  <li key={c.settings.map((s) => `${s.variable}=${s.value}`).join('|')} className="flex justify-between gap-2">
                    <span className="truncate">{c.actions.join(' + ')}</span>
                    <span className="shrink-0 font-mono">
                      risk {pct(c.risk)} · cost {num(c.cost)}
                    </span>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </div>
  )
}

export default function Recommend({ sid, disabled }: Props) {
  const [horizon, setHorizon] = useState(60)
  const [judge, setJudge] = useState(true)
  const [result, setResult] = useState<RecommendResult | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async () => {
    setRunning(true)
    setError(null)
    try {
      setResult(await api.recommend(sid, { horizon, judge }))
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  const verdict = (m: 'causal' | 'naive') => result?.verdicts?.find((v) => v.method === m)

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">
        Recommendation · Intervention Court
      </h2>
      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
        <label className="flex items-center gap-1">
          horizon
          <select
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200"
          >
            {[30, 60, 120].map((h) => (
              <option key={h} value={h}>
                {h} min
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1">
          <input type="checkbox" checked={judge} onChange={(e) => setJudge(e.target.checked)} className="accent-emerald-400" />
          judge both in the true simulator
        </label>
        <button
          disabled={disabled || running}
          onClick={run}
          className="ml-auto rounded-lg bg-emerald-500 px-4 py-2 font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-40"
        >
          {running ? 'Optimising…' : 'Recommend smallest fix'}
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-rose-400">{error}</p>}
      {result && (
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <Card
            title="Causal twin"
            subtitle="minimal do() on the learned SCM"
            rec={result.causal}
            verdict={verdict('causal')}
            accent="border-emerald-500/40 bg-emerald-500/5"
          />
          <Card
            title="Naive baseline"
            subtitle="XGBoost + SHAP, top feature"
            rec={result.naive}
            verdict={verdict('naive')}
            accent="border-slate-700 bg-slate-950/40"
          />
        </div>
      )}
      {!result && (
        <p className="mt-3 text-xs text-slate-500">
          Inject an incident, let it run for a few minutes, then ask both recommenders for a fix. They only see
          telemetry up to now; the court then replays both fixes in forks of the true simulator.
        </p>
      )}
    </section>
  )
}
