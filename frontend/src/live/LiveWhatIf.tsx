import { useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { api } from '../api'
import { HOSTED_API, RUNS } from '../config'
import { Button, Card, CardHeader, SimBadge } from '../components/ui'
import { live as copy, whatIfPage } from '../content'
import { LABELS, num, pct } from '../format'
import type { Lever, Row, WhatIfResult } from '../types'
import { useLiveSession } from './context'

const HORIZON = 60

function defaultValue(lever: Lever | undefined, last: Row | undefined): number {
  if (!lever || lever.kind === 'event') return 0
  const current = last ? Number(last[lever.variable as keyof Row]) : (lever.lower + lever.upper) / 2
  return Math.min(lever.upper, Math.max(lever.lower, current))
}

/** do() on the running session: learned vs true P(outage) and the latency trajectories. */
export default function LiveWhatIf({ initial }: { initial?: { lever: string; value: number } }) {
  const session = useLiveSession()
  const { levers, rows, header } = session
  const [variable, setVariable] = useState(initial?.lever ?? 'db_connections')
  const lever = levers.find((l) => l.variable === variable)
  const [value, setValue] = useState<number | null>(initial?.value ?? null)
  const [interval, setUseInterval] = useState(true)
  const [truth, setTruth] = useState(true)
  const [result, setResult] = useState<WhatIfResult | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const shown = value ?? defaultValue(lever, rows[rows.length - 1])
  const isEvent = lever?.kind === 'event'
  const digits = variable === 'cache_hit_rate' ? 3 : 1

  const run = async () => {
    if (!header) return
    setRunning(true)
    setError(null)
    try {
      setResult(
        await api.whatif(header.id, {
          interventions: [{ variable, value: isEvent ? 0 : shown }],
          horizon: HORIZON,
          uncertainty: interval,
          compare_truth: truth,
          n_runs: RUNS.n_runs,
          truth_runs: RUNS.truth_runs,
        }),
      )
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  const t = result?.trajectories.api_latency_ms
  const chart = t
    ? t.learned_observed.map((_, i) => ({
        minute: i,
        obs: t.learned_observed[i],
        do: t.learned_intervened[i],
        ...(t.truth_observed ? { tobs: t.truth_observed[i] } : {}),
        ...(t.truth_intervened ? { tdo: t.truth_intervened[i] } : {}),
      }))
    : []

  return (
    <Card className="p-6">
      <CardHeader eyebrow={copy.whatIf.eyebrow} title={whatIfPage.title} right={<SimBadge live />} />
      <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <div className="space-y-5 text-sm">
          <label className="block text-xs text-slate-600">
            {copy.whatIf.lever}
            <select
              value={variable}
              onChange={(e) => {
                setVariable(e.target.value)
                setValue(null)
              }}
              className="mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 shadow-sm"
            >
              {levers.map((l) => (
                <option key={l.variable} value={l.variable}>
                  {LABELS[l.variable] ?? l.variable} · {l.action}
                </option>
              ))}
            </select>
          </label>
          {isEvent ? (
            <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">{copy.whatIf.eventOff}</p>
          ) : (
            lever && (
              <label className="block text-xs text-slate-600">
                <div className="flex justify-between">
                  <span>
                    {copy.whatIf.value}: do({variable} = <span className="font-mono text-indigo-600">{num(shown, digits)}</span>)
                  </span>
                  <span className="font-mono text-slate-400">
                    {num(lever.lower, digits)}–{num(lever.upper, digits)}
                  </span>
                </div>
                <input
                  type="range"
                  min={lever.lower}
                  max={lever.upper}
                  step={(lever.upper - lever.lower) / 100}
                  value={shown}
                  onChange={(e) => setValue(Number(e.target.value))}
                  className="mt-2 w-full accent-indigo-600"
                />
              </label>
            )
          )}
          <div className="flex flex-col gap-2 text-xs text-slate-600">
            <span className="text-slate-400">{copy.whatIf.horizon(HORIZON)}</span>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={interval} onChange={(e) => setUseInterval(e.target.checked)} className="accent-indigo-600" />
              {copy.whatIf.interval}
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={truth} onChange={(e) => setTruth(e.target.checked)} className="accent-indigo-600" />
              {copy.whatIf.truth}
            </label>
          </div>
          <Button icon="flask" disabled={running || !lever} onClick={() => void run()} className="w-full">
            {running ? copy.whatIf.running : copy.whatIf.run}
          </Button>
          {running && HOSTED_API && <p className="text-xs text-amber-700">{copy.whatIf.slowHint}</p>}
          {error && <p className="text-xs text-rose-600">{error}</p>}
        </div>
        <div>
          {result ? (
            <>
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3">
                  <div className="text-[11px] text-slate-500">{copy.whatIf.learned}</div>
                  <div className="mt-1 font-semibold tabular-nums text-slate-900">
                    {pct(result.learned.observed, 0)} → <span className="text-emerald-600">{pct(result.learned.intervened, 0)}</span>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3">
                  <div className="text-[11px] text-slate-500">{copy.whatIf.truthLabel}</div>
                  <div className="mt-1 font-semibold tabular-nums text-slate-900">
                    {result.truth ? (
                      <>
                        {pct(result.truth.observed, 0)} → <span className="text-emerald-600">{pct(result.truth.intervened, 0)}</span>
                      </>
                    ) : (
                      '–'
                    )}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3">
                  <div className="text-[11px] text-slate-500">{copy.whatIf.effect}</div>
                  <div className="mt-1 font-semibold tabular-nums text-indigo-600">{pct(result.learned.effect, 0)}</div>
                  {result.interval && (
                    <div className="text-[10px] tabular-nums text-slate-500">
                      {copy.whatIf.ci(pct(result.interval.effect_interval[0], 0), pct(result.interval.effect_interval[1], 0))}
                    </div>
                  )}
                </div>
              </div>
              <div className="mt-3 text-xs font-medium text-slate-600">{copy.whatIf.chartTitle}</div>
              <div className="mt-1 h-[260px]">
                <ResponsiveContainer>
                  <LineChart data={chart} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="minute" tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} />
                    <YAxis width={44} tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} axisLine={false} />
                    <Tooltip formatter={(v, name) => [num(Number(v), 0), copy.whatIf.series[name as keyof typeof copy.whatIf.series] ?? name]} contentStyle={{ borderRadius: 10, fontSize: 12 }} />
                    <Line dataKey="obs" stroke="#e11d48" strokeWidth={1.8} dot={false} animationDuration={450} />
                    <Line dataKey="do" stroke="#059669" strokeWidth={2.4} dot={false} animationDuration={450} />
                    {result.truth && <Line dataKey="tobs" stroke="#e11d48" strokeDasharray="5 4" dot={false} animationDuration={450} />}
                    {result.truth && <Line dataKey="tdo" stroke="#059669" strokeDasharray="5 4" dot={false} animationDuration={450} />}
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-slate-500">
                {(['obs', 'do', 'tobs', 'tdo'] as const).map((k) => (
                  <span key={k} className="flex items-center gap-1.5">
                    <span
                      className={`w-5 border-t-2 ${k.endsWith('obs') ? 'border-rose-600' : 'border-emerald-600'} ${k.startsWith('t') ? 'border-dashed' : ''}`}
                    />
                    {copy.whatIf.series[k]}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <div className="grid h-full min-h-[300px] place-items-center rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-400">
              {copy.whatIf.empty}
            </div>
          )}
        </div>
      </div>
    </Card>
  )
}
