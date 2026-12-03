import { useEffect, useState } from 'react'
import {
  Area,
  CartesianGrid,
  ComposedChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, telemetryPage as copy } from '../content'
import { telemetry } from '../mock'
import { createTelemetryStream } from '../mock/telemetry'
import type { TelemetryEvent, TelemetryPoint } from '../mock/telemetry'

type SeriesKey = 'latency' | 'cpu' | 'traffic' | 'risk'
const SERIES: { key: SeriesKey; color: string }[] = [
  { key: 'latency', color: '#0ea5e9' },
  { key: 'cpu', color: '#8b5cf6' },
  { key: 'traffic', color: '#059669' },
  { key: 'risk', color: '#e11d48' },
]
const EVENT_COLOR = { deploy: '#7c3aed', spike: '#d97706' }
const THRESHOLD = telemetry.riskThreshold * 100
const SECONDS_PER_POINT = 1 / telemetry.rateHz

/** Contiguous [start, end] ranges where risk is at or above the threshold. */
function outageZones(points: TelemetryPoint[]): [number, number][] {
  const zones: [number, number][] = []
  let start: number | null = null
  for (const p of points) {
    if (p.risk >= THRESHOLD && start === null) start = p.t
    if (p.risk < THRESHOLD && start !== null) {
      zones.push([start, p.t])
      start = null
    }
  }
  if (start !== null && points.length) zones.push([start, points[points.length - 1].t])
  return zones
}

/** A fresh stream with ``prefill`` points of history already drawn from it. */
function prefilledStream() {
  const stream = createTelemetryStream()
  const points = Array.from({ length: telemetry.prefill }, () => stream.next())
  return { stream, points, events: [...stream.events] }
}

function useMockStream(paused: boolean) {
  // One initializer owns the stream and its history, so they always stay in step.
  const [init] = useState(prefilledStream)
  const { stream } = init
  const [points, setPoints] = useState<TelemetryPoint[]>(init.points)
  const [events, setEvents] = useState<TelemetryEvent[]>(init.events)
  useEffect(() => {
    if (paused) return
    const id = window.setInterval(() => {
      const next = stream.next()
      setPoints((prev) => {
        const merged = [...prev, next]
        return merged.length > telemetry.maxBuffer ? merged.slice(merged.length - telemetry.maxBuffer) : merged
      })
      setEvents([...stream.events])
    }, 1000 / telemetry.rateHz)
    return () => window.clearInterval(id)
  }, [paused, stream])
  return { points, events }
}

function RiskGauge({ risk }: { risk: number }) {
  const r = 34
  const c = 2 * Math.PI * r
  const high = risk >= telemetry.riskThreshold
  const color = high ? '#e11d48' : risk >= 0.4 ? '#f59e0b' : '#10b981'
  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 84 84" className="h-24 w-24 -rotate-90">
        <circle cx="42" cy="42" r={r} fill="none" stroke="#e2e8f0" strokeWidth="7" />
        <circle
          cx="42"
          cy="42"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={`${c * risk} ${c}`}
          className="transition-all duration-500 ease-out"
        />
      </svg>
      <div className="-mt-[66px] mb-10 text-2xl font-semibold tabular-nums text-slate-900">{Math.round(risk * 100)}%</div>
      <div className="mt-1 text-[11px] uppercase tracking-widest text-slate-500">{copy.outageRisk}</div>
      <span
        className={`mt-2 rounded-full px-2.5 py-0.5 text-[11px] font-medium transition-colors duration-300 ${high ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'}`}
      >
        {high ? copy.elevated : copy.nominal}
      </span>
    </div>
  )
}

export default function Telemetry() {
  const [paused, setPaused] = useState(false)
  const [hidden, setHidden] = useState<Set<SeriesKey>>(new Set())
  const { points, events } = useMockStream(paused)

  const lo = points[0]?.t ?? 0
  const hi = points[points.length - 1]?.t ?? 1
  const zones = outageZones(points)
  const visibleEvents = events.filter((e) => e.t >= lo && e.t <= hi)
  const latest = points[points.length - 1]
  const toggle = (k: SeriesKey) =>
    setHidden((prev) => {
      const next = new Set(prev)
      if (next.has(k)) next.delete(k)
      else next.add(k)
      return next
    })

  return (
    <>
      <Banner {...banners.telemetry} />
      <Card className="p-6">
        <CardHeader
          eyebrow={copy.eyebrow}
          title={copy.title}
          right={
            <>
              <SimBadge />
              <Button variant="secondary" icon={paused ? 'play' : 'pause'} onClick={() => setPaused((p) => !p)}>
                {paused ? copy.resume : copy.pause}
              </Button>
            </>
          }
        />
        <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_200px]">
          <div>
            <div className="h-[340px]">
              <ResponsiveContainer>
                <ComposedChart data={points} margin={{ top: 22, right: 16, bottom: 0, left: 0 }}>
                  <defs>
                    {SERIES.map((s) => (
                      <linearGradient key={s.key} id={`fade-${s.key}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={s.color} stopOpacity={0.22} />
                        <stop offset="100%" stopColor={s.color} stopOpacity={0} />
                      </linearGradient>
                    ))}
                  </defs>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  {zones.map(([a, b]) => (
                    <ReferenceArea key={`z-${a}`} x1={a} x2={b} fill="#fda4af" fillOpacity={0.28} ifOverflow="hidden" />
                  ))}
                  <XAxis
                    dataKey="t"
                    type="number"
                    domain={[lo, hi]}
                    tickFormatter={(t: number) => copy.clock(t * SECONDS_PER_POINT)}
                    tick={{ fontSize: 10, fill: '#64748b' }}
                    tickLine={false}
                    axisLine={{ stroke: '#cbd5e1' }}
                    allowDataOverflow
                  />
                  <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} width={32} tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} axisLine={false} />
                  <ReferenceLine
                    y={THRESHOLD}
                    stroke="#e11d48"
                    strokeDasharray="6 4"
                    label={{ value: copy.threshold(telemetry.riskThreshold), position: 'insideTopRight', fontSize: 10, fill: '#e11d48' }}
                  />
                  {visibleEvents.map((e) => (
                    <ReferenceLine
                      key={`e-${e.t}`}
                      x={e.t}
                      stroke={EVENT_COLOR[e.kind]}
                      strokeWidth={1.5}
                      label={{ value: copy.events[e.kind], position: 'top', fontSize: 10, fill: EVENT_COLOR[e.kind] }}
                    />
                  ))}
                  <Tooltip
                    labelFormatter={(t) => copy.clock(Number(t) * SECONDS_PER_POINT)}
                    formatter={(v, name) => [Number(v).toFixed(1), copy.series[name as SeriesKey] ?? name]}
                    contentStyle={{ borderRadius: 10, border: '1px solid #e2e8f0', fontSize: 12 }}
                  />
                  {SERIES.filter((s) => !hidden.has(s.key)).map((s) => (
                    <Area
                      key={s.key}
                      type="monotone"
                      dataKey={s.key}
                      stroke={s.color}
                      strokeWidth={s.key === 'risk' ? 2.2 : 1.6}
                      fill={`url(#fade-${s.key})`}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
              {SERIES.map((s) => {
                const off = hidden.has(s.key)
                return (
                  <button
                    key={s.key}
                    type="button"
                    aria-pressed={!off}
                    onClick={() => toggle(s.key)}
                    className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 transition-all duration-200 ${off ? 'border-slate-200 text-slate-400 line-through' : 'border-slate-200 bg-white text-slate-700 shadow-sm'}`}
                  >
                    <span className="h-2 w-2 rounded-full" style={{ background: off ? '#cbd5e1' : s.color }} />
                    {copy.series[s.key]}
                  </button>
                )
              })}
              <span className="ml-2 flex items-center gap-1.5 text-slate-500">
                <span className="h-2.5 w-3.5 rounded-sm bg-rose-300/60" />
                {copy.outageZone}
              </span>
              <span className="ml-auto text-slate-400">
                {copy.normalized} · {copy.toggleHint}
              </span>
            </div>
          </div>
          <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <RiskGauge risk={(latest?.risk ?? 0) / 100} />
          </div>
        </div>
      </Card>
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{copy.stats.rate}</div>
          <div className="mt-1 font-mono text-xl tabular-nums text-sky-600">{copy.hz(paused ? 0 : telemetry.rateHz)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{copy.stats.buffer}</div>
          <div className="mt-1 font-mono text-xl tabular-nums text-violet-600">{copy.pts(points.length)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{copy.stats.connection}</div>
          <div className={`mt-1 font-mono text-xl ${paused ? 'text-slate-500' : 'text-emerald-600'}`}>{paused ? copy.paused : copy.healthy}</div>
        </Card>
      </div>
    </>
  )
}
