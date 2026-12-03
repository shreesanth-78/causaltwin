import { useEffect, useRef, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, levers, whatIfPage as copy } from '../content'
import { usePrefersReducedMotion } from '../hooks'
import { BASELINE, EXOGENOUS, HORIZON_MIN, LEVER_IDS, PRESETS, RANGE, ZERO, predict, trajectory } from '../mock/whatif'
import type { LeverId, Settings } from '../mock/whatif'
import { USE_MOCK } from '../config'
import LiveWhatIf from '../live/LiveWhatIf'
import SessionGate from '../live/SessionGate'
import { navigate, useRoute } from '../router'

const pct = (p: number) => `${Math.round(p * 100)}%`
const TWEEN_MS = 420

/** Settings state plus an eased tween to a target (instant under reduced motion). */
function useAnimatedSettings(initial: Settings) {
  const reduced = usePrefersReducedMotion()
  const [settings, setSettings] = useState<Settings>(initial)
  const [tweening, setTweening] = useState(false)
  const frame = useRef(0)
  const current = useRef(settings)

  useEffect(() => {
    current.current = settings
  }, [settings])
  useEffect(() => () => cancelAnimationFrame(frame.current), [])

  const animateTo = (target: Settings) => {
    cancelAnimationFrame(frame.current)
    if (reduced) {
      setSettings(target)
      return
    }
    const from = current.current
    const start = performance.now()
    setTweening(true)
    const tick = (now: number) => {
      const k = Math.min(1, (now - start) / TWEEN_MS)
      const ease = 1 - (1 - k) ** 3
      const next = { ...from }
      for (const id of LEVER_IDS) next[id] = Math.round(from[id] + (target[id] - from[id]) * ease)
      setSettings(next)
      if (k < 1) frame.current = requestAnimationFrame(tick)
      else setTweening(false)
    }
    frame.current = requestAnimationFrame(tick)
  }

  const set = (id: LeverId, value: number) => {
    cancelAnimationFrame(frame.current)
    setTweening(false)
    setSettings((s) => ({ ...s, [id]: value }))
  }

  return { settings, set, animateTo, animate: !reduced && !tweening }
}

/** Lever values passed in the URL (e.g. from Recommendation's Apply), clamped to range. */
function settingsFromParams(params: URLSearchParams): Settings {
  const out = { ...ZERO }
  for (const id of LEVER_IDS) {
    const raw = params.get(id)
    if (raw === null || EXOGENOUS.includes(id)) continue
    const v = Number(raw)
    if (Number.isFinite(v)) out[id] = Math.max(RANGE.min, Math.min(RANGE.max, Math.round(v)))
  }
  return out
}

function MockWhatIf() {
  const { params } = useRoute()
  const { settings, set, animateTo, animate } = useAnimatedSettings(settingsFromParams(params))
  const result = predict(settings)
  const data = trajectory(settings)
  const isPreset = (s: Settings) => LEVER_IDS.every((id) => s[id] === settings[id])

  return (
    <>
      <Banner {...banners['what-if']} />
      <Card className="p-6">
        <CardHeader
          eyebrow={copy.eyebrow}
          title={copy.title}
          right={
            <>
              <SimBadge />
              <Button variant="secondary" icon="refresh" onClick={() => animateTo(ZERO)}>
                {copy.reset}
              </Button>
            </>
          }
        />
        <div className="mt-4 flex flex-wrap gap-2">
          {PRESETS.map((p) => {
            const cpu = p.id === 'cpu'
            const active = isPreset(p.settings)
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => animateTo(p.settings)}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition-all duration-200 ${
                  cpu ? 'border-orange-200 bg-orange-50 text-orange-600' : 'border-emerald-200 bg-emerald-50 text-emerald-700'
                } ${active ? 'ring-2 ring-offset-1 ' + (cpu ? 'ring-orange-300' : 'ring-emerald-300') : 'hover:brightness-95'}`}
              >
                {cpu ? copy.presets.cpu(pct(predict(p.settings).risk)) : copy.presets.db(pct(BASELINE.risk), pct(predict(p.settings).risk))}
              </button>
            )
          })}
        </div>
        <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
          <div className="space-y-7 pt-2">
            {LEVER_IDS.map((id) => {
              const exogenous = EXOGENOUS.includes(id)
              return (
                <label key={id} className={`block text-xs ${exogenous ? 'text-slate-400' : 'text-slate-600'}`} title={exogenous ? copy.exogenousHint : undefined}>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-2">
                      {levers[id]}
                      {exogenous && (
                        <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">
                          {copy.exogenous}
                        </span>
                      )}
                    </span>
                    <span className={`font-mono tabular-nums ${exogenous ? 'text-slate-400' : 'text-indigo-600'}`}>{copy.change(settings[id])}</span>
                  </div>
                  <input
                    type="range"
                    min={RANGE.min}
                    max={RANGE.max}
                    step={RANGE.step}
                    value={settings[id]}
                    disabled={exogenous}
                    onChange={(e) => set(id, Number(e.target.value))}
                    className="mt-2 w-full accent-indigo-600 disabled:cursor-not-allowed disabled:opacity-50"
                  />
                </label>
              )
            })}
          </div>
          <div>
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <div className="text-[11px] uppercase tracking-widest text-slate-500">{copy.riskAfter}</div>
                <div className={`mt-1 text-3xl font-semibold tabular-nums transition-colors duration-300 ${result.risk < 0.3 ? 'text-emerald-600' : result.risk < 0.6 ? 'text-amber-500' : 'text-rose-600'}`}>
                  {pct(result.risk)}
                </div>
              </div>
              <div className="text-xs tabular-nums text-slate-500">{copy.from(pct(BASELINE.risk), pct(result.ci[0]), pct(result.ci[1]))}</div>
            </div>
            <div className="mt-2 h-[280px]">
              <ResponsiveContainer>
                <ComposedChart data={data} margin={{ top: 16, right: 12, bottom: 0, left: 0 }}>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="minute" type="number" domain={[0, HORIZON_MIN]} tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} axisLine={{ stroke: '#cbd5e1' }} />
                  <YAxis domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={pct} width={40} tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} axisLine={false} />
                  <Tooltip
                    formatter={(v, name) => [Array.isArray(v) ? `${pct(Number(v[0]))}–${pct(Number(v[1]))}` : pct(Number(v)), name]}
                    labelFormatter={(m) => `${m} min`}
                    contentStyle={{ borderRadius: 10, border: '1px solid #e2e8f0', fontSize: 12 }}
                  />
                  <ReferenceLine x={2} stroke="#4f46e5" strokeDasharray="4 3" label={{ value: copy.chart.applied, position: 'top', fontSize: 10, fill: '#4f46e5' }} />
                  <Area
                    dataKey="band"
                    name={copy.chart.band}
                    stroke="none"
                    fill="#6ee7b7"
                    fillOpacity={0.35}
                    isAnimationActive={animate}
                    animationDuration={450}
                  />
                  <Line
                    dataKey="baseline"
                    name={copy.chart.baseline}
                    stroke="#e11d48"
                    strokeDasharray="5 4"
                    strokeWidth={1.8}
                    dot={false}
                    isAnimationActive={animate}
                    animationDuration={450}
                  />
                  <Line
                    dataKey="intervened"
                    name={copy.chart.intervened}
                    stroke="#059669"
                    strokeWidth={2.4}
                    dot={false}
                    isAnimationActive={animate}
                    animationDuration={450}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-slate-500">
              <span className="flex items-center gap-1.5">
                <span className="h-0.5 w-5 border-t-2 border-dashed border-rose-600" />
                {copy.chart.baseline}
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-0.5 w-5 bg-emerald-600" />
                {copy.chart.intervened}
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-5 rounded-sm bg-emerald-300/50" />
                {copy.chart.band}
              </span>
              <span className="ml-auto">{copy.chart.x}</span>
            </div>
          </div>
        </div>
      </Card>
      <Card className="flex items-center justify-between bg-indigo-50/50 p-5">
        <div>
          <div className="font-semibold">{copy.ctaTitle}</div>
          <p className="text-xs text-slate-500">{copy.ctaText}</p>
        </div>
        <Button onClick={() => navigate('recommendation')}>{copy.cta}</Button>
      </Card>
    </>
  )
}

export default function WhatIf() {
  const { params } = useRoute()
  if (USE_MOCK) return <MockWhatIf />
  const lever = params.get('lever')
  const value = Number(params.get('value'))
  return (
    <>
      <Banner {...banners['what-if']} />
      <SessionGate>
        <LiveWhatIf initial={lever && Number.isFinite(value) ? { lever, value } : undefined} />
      </SessionGate>
    </>
  )
}
