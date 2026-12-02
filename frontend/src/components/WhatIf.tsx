import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { api } from '../api'
import { LABELS, pct } from '../format'
import type { Lever, WhatIfResult } from '../types'

type Props = { sid: string; levers: Lever[]; disabled: boolean }

export default function WhatIf({ sid, levers, disabled }: Props) {
  const [variable, setVariable] = useState('config_push')
  const lever = levers.find((l) => l.variable === variable)
  const [value, setValue] = useState(0)
  const [horizon, setHorizon] = useState(60)
  const [uncertainty, setUncertainty] = useState(false)
  const [truth, setTruth] = useState(true)
  const [result, setResult] = useState<WhatIfResult | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const choose = (name: string) => {
    setVariable(name)
    const next = levers.find((l) => l.variable === name)
    if (next) setValue(next.kind === 'event' ? 0 : (next.lower + next.upper) / 2)
  }

  const run = async () => {
    setRunning(true)
    setError(null)
    try {
      setResult(
        await api.whatif(sid, {
          interventions: [{ variable, value }],
          horizon,
          uncertainty,
          compare_truth: truth,
        }),
      )
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  const chart = useMemo(() => {
    if (!result) return []
    const t = result.trajectories.api_latency_ms
    return t.learned_observed.map((_, i) => ({
      minute: i,
      'learned · no action': t.learned_observed[i],
      'learned · do()': t.learned_intervened[i],
      ...(t.truth_observed ? { 'truth · no action': t.truth_observed[i] } : {}),
      ...(t.truth_intervened ? { 'truth · do()': t.truth_intervened[i] } : {}),
    }))
  }, [result])

  const min = lever?.kind === 'event' ? 0 : lever?.lower ?? 0
  const max = lever?.kind === 'event' ? 1 : lever?.upper ?? 1
  const stepSize = (max - min) / 50

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">What-if · do()</h2>
      <div className="grid grid-cols-2 gap-2 text-xs">
        <label className="col-span-2 text-slate-400">
          Lever
          <select
            value={variable}
            onChange={(e) => choose(e.target.value)}
            className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-slate-200"
          >
            {levers.map((l) => (
              <option key={l.variable} value={l.variable}>
                {LABELS[l.variable]} — {l.action}
              </option>
            ))}
          </select>
        </label>
        <label className="col-span-2 text-slate-400">
          do({variable} = <span className="font-mono text-slate-100">{value.toFixed(lever?.variable === 'cache_hit_rate' ? 3 : 1)}</span>)
          <input
            type="range"
            min={min}
            max={max}
            step={stepSize}
            value={value}
            onChange={(e) => setValue(Number(e.target.value))}
            className="mt-1 w-full accent-pink-400"
            aria-label="Intervention value"
          />
        </label>
        <label className="text-slate-400">
          Horizon
          <select
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-slate-200"
          >
            {[30, 60, 120, 240].map((h) => (
              <option key={h} value={h}>
                next {h} min
              </option>
            ))}
          </select>
        </label>
        <div className="flex flex-col justify-end gap-1 text-slate-400">
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={uncertainty} onChange={(e) => setUncertainty(e.target.checked)} className="accent-pink-400" />
            95% interval
          </label>
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={truth} onChange={(e) => setTruth(e.target.checked)} className="accent-pink-400" />
            compare ground truth
          </label>
        </div>
      </div>
      <button
        disabled={disabled || running}
        onClick={run}
        className="mt-3 w-full rounded-lg bg-pink-500 px-3 py-2 text-xs font-semibold text-white hover:bg-pink-400 disabled:opacity-40"
      >
        {running ? 'Simulating…' : 'Simulate intervention'}
      </button>
      {error && <p className="mt-2 text-xs text-rose-400">{error}</p>}

      {result && (
        <div className="mt-3 space-y-2 text-xs">
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg bg-slate-950/70 p-2">
              <div className="text-slate-500">P(outage) now</div>
              <div className="text-lg font-semibold text-slate-100">{pct(result.learned.observed)}</div>
              {result.truth && <div className="text-slate-500">truth {pct(result.truth.observed)}</div>}
            </div>
            <div className="rounded-lg bg-slate-950/70 p-2">
              <div className="text-slate-500">with do()</div>
              <div className="text-lg font-semibold text-pink-300">{pct(result.learned.intervened)}</div>
              {result.truth && <div className="text-slate-500">truth {pct(result.truth.intervened)}</div>}
            </div>
            <div className="rounded-lg bg-slate-950/70 p-2">
              <div className="text-slate-500">effect</div>
              <div className="text-lg font-semibold text-emerald-300">{pct(result.learned.effect)}</div>
              {result.interval && (
                <div className="text-slate-500">
                  [{pct(result.interval.effect_interval[0])}, {pct(result.interval.effect_interval[1])}]
                </div>
              )}
            </div>
          </div>
          <div className="h-36">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chart} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="#1e293b" vertical={false} />
                <XAxis dataKey="minute" tick={{ fill: '#64748b', fontSize: 10 }} />
                <YAxis width={40} tick={{ fill: '#64748b', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 10 }} />
                <Line dataKey="learned · no action" stroke="#94a3b8" dot={false} isAnimationActive={false} />
                <Line dataKey="learned · do()" stroke="#f472b6" dot={false} isAnimationActive={false} />
                {result.truth && (
                  <Line dataKey="truth · no action" stroke="#94a3b8" strokeDasharray="4 3" dot={false} isAnimationActive={false} />
                )}
                {result.truth && (
                  <Line dataKey="truth · do()" stroke="#f472b6" strokeDasharray="4 3" dot={false} isAnimationActive={false} />
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[11px] text-slate-500">API latency (ms) over the horizon; dashed = ground truth from simulator forks.</p>
        </div>
      )}
    </section>
  )
}
