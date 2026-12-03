import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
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
import { USE_MOCK } from '../config'
import { banners, live as liveCopy, telemetryPage as copy } from '../content'
import { clock } from '../format'
import { useLiveSession } from '../live/context'
import SessionGate from '../live/SessionGate'
import { telemetry } from '../mock'
import { createTelemetryStream } from '../mock/telemetry'
import type { TelemetryPoint } from '../mock/telemetry'
import type { EventKind, Row } from '../types'

type SeriesKey = 'latency' | 'cpu' | 'traffic' | 'risk'
type Point = TelemetryPoint & { outage: boolean }
type Marker = { t: number; label: string; color: string }

const SERIES: { key: SeriesKey; color: string }[] = [
  { key: 'latency', color: '#0ea5e9' },
  { key: 'cpu', color: '#8b5cf6' },
  { key: 'traffic', color: '#059669' },
  { key: 'risk', color: '#e11d48' },
]
const THRESHOLD = telemetry.riskThreshold * 100
const EVENT_COLOR: Record<string, string> = { deploy: '#7c3aed', spike: '#d97706', traffic_spike: '#d97706', config_push: '#0284c7' }

/** Contiguous [start, end] ranges of outage points. */
function outageZones(points: Point[]): [number, number][] {
  const zones: [number, number][] = []
  let start: number | null = null
  for (const p of points) {
    if (p.outage && start === null) start = p.t
    if (!p.outage && start !== null) {
      zones.push([start, p.t])
      start = null
    }
  }
  if (start !== null && points.length) zones.push([start, points[points.length - 1].t])
  return zones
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

type ViewProps = {
  eyebrow: string
  live: boolean
  points: Point[]
  markers: Marker[]
  seriesLabels: Record<SeriesKey, string>
  formatX: (t: number) => string
  controls: ReactNode
  extra?: ReactNode
  stats: { rate: string; buffer: number; connection: string; ok: boolean }
}

/** Chart, legend, gauge and stats; shared by the mock and live data sources. */
function TelemetryView({ eyebrow, live, points, markers, seriesLabels, formatX, controls, extra, stats }: ViewProps) {
  const [hidden, setHidden] = useState<Set<SeriesKey>>(new Set())
  const lo = points[0]?.t ?? 0
  const hi = points[points.length - 1]?.t ?? 1
  const zones = outageZones(points)
  const visible = markers.filter((m) => m.t >= lo && m.t <= hi)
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
      <Card className="p-6">
        <CardHeader
          eyebrow={eyebrow}
          title={copy.title}
          right={
            <>
              <SimBadge live={live} />
              {controls}
            </>
          }
        />
        {extra}
        <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_200px]">
          <div>
            <div className="h-[420px]">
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
                    tickFormatter={formatX}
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
                  {visible.map((m) => (
                    <ReferenceLine key={`e-${m.t}-${m.label}`} x={m.t} stroke={m.color} strokeWidth={1.5} label={{ value: m.label, position: 'top', fontSize: 10, fill: m.color }} />
                  ))}
                  <Tooltip
                    labelFormatter={(t) => formatX(Number(t))}
                    formatter={(v, name) => [Number(v).toFixed(1), seriesLabels[name as SeriesKey] ?? name]}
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
                    {seriesLabels[s.key]}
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
          <div className="mt-1 font-mono text-xl tabular-nums text-sky-600">{stats.rate}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{copy.stats.buffer}</div>
          <div className="mt-1 font-mono text-xl tabular-nums text-violet-600">{copy.pts(stats.buffer)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{copy.stats.connection}</div>
          <div className={`mt-1 font-mono text-xl ${stats.ok ? 'text-emerald-600' : 'text-slate-500'}`}>{stats.connection}</div>
        </Card>
      </div>
    </>
  )
}

// --- mock data source ------------------------------------------------------------------

const SECONDS_PER_POINT = 1 / telemetry.rateHz
const asPoint = (p: TelemetryPoint): Point => ({ ...p, outage: p.risk >= THRESHOLD })

/** A fresh stream with ``prefill`` points of history already drawn from it. */
function prefilledStream() {
  const stream = createTelemetryStream()
  const points = Array.from({ length: telemetry.prefill }, () => asPoint(stream.next()))
  return { stream, points, events: [...stream.events] }
}

function MockTelemetry() {
  const [paused, setPaused] = useState(false)
  // One initializer owns the stream and its history, so they always stay in step.
  const [init] = useState(prefilledStream)
  const { stream } = init
  const [points, setPoints] = useState<Point[]>(init.points)
  const [events, setEvents] = useState(init.events)
  useEffect(() => {
    if (paused) return
    const id = window.setInterval(() => {
      const next = asPoint(stream.next())
      setPoints((prev) => {
        const merged = [...prev, next]
        return merged.length > telemetry.maxBuffer ? merged.slice(merged.length - telemetry.maxBuffer) : merged
      })
      setEvents([...stream.events])
    }, 1000 / telemetry.rateHz)
    return () => window.clearInterval(id)
  }, [paused, stream])

  return (
    <TelemetryView
      eyebrow={copy.eyebrow}
      live={false}
      points={points}
      markers={events.map((e) => ({ t: e.t, label: copy.events[e.kind], color: EVENT_COLOR[e.kind] }))}
      seriesLabels={copy.series}
      formatX={(t) => copy.clock(t * SECONDS_PER_POINT)}
      controls={
        <Button variant="secondary" icon={paused ? 'play' : 'pause'} onClick={() => setPaused((p) => !p)}>
          {paused ? copy.resume : copy.pause}
        </Button>
      }
      stats={{ rate: copy.hz(paused ? 0 : telemetry.rateHz), buffer: points.length, connection: paused ? copy.paused : copy.healthy, ok: !paused }}
    />
  )
}

// --- live data source ------------------------------------------------------------------

const SPEEDS = [1, 5, 15, 60]
const TICK_HZ = 1000 / 300 // useLive streams with a 300 ms interval
const OUTAGE_WINDOW = 15
const clamp = (v: number) => Math.max(0, Math.min(100, v))
const INJECT: { kind: EventKind; duration: number }[] = [
  { kind: 'deploy', duration: 120 },
  { kind: 'config_push', duration: 60 },
  { kind: 'traffic_spike', duration: 45 },
]

/** Backend rows on the shared 0-100 scale; risk is the share of the last 15 minutes in outage. */
function toPoints(rows: Row[]): Point[] {
  let recent = 0
  return rows.map((r, i) => {
    recent += r.outage > 0.5 ? 1 : 0
    if (i >= OUTAGE_WINDOW && rows[i - OUTAGE_WINDOW].outage > 0.5) recent -= 1
    const n = Math.min(i + 1, OUTAGE_WINDOW)
    return {
      t: r.minute,
      latency: clamp(r.api_latency_ms / 6),
      cpu: clamp(r.cpu_util),
      traffic: clamp(r.traffic_rps / 12),
      risk: (100 * recent) / n,
      outage: r.outage > 0.5,
    }
  })
}

function LiveTelemetry() {
  const session = useLiveSession()
  const { header, rows, playing, speed } = session
  const busy = session.busy !== null
  const markers: Marker[] = (header?.events ?? []).map((e) => ({ t: e.start, label: liveCopy.telemetry.events[e.kind], color: EVENT_COLOR[e.kind] }))
  return (
    <TelemetryView
      eyebrow={liveCopy.telemetry.eyebrow}
      live
      points={toPoints(rows)}
      markers={markers}
      seriesLabels={liveCopy.telemetry.series}
      formatX={(t) => clock(t).slice(-5)}
      controls={
        <>
          <div className="flex overflow-hidden rounded-lg border border-slate-200 text-xs" role="group" aria-label={liveCopy.telemetry.speed}>
            {SPEEDS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => session.setSpeed(s)}
                className={`px-2.5 py-2 transition-colors duration-200 ${speed === s ? 'bg-indigo-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}
              >
                {s}×
              </button>
            ))}
          </div>
          <Button variant="secondary" icon={playing ? 'pause' : 'play'} disabled={busy} onClick={playing ? session.pause : session.play}>
            {playing ? copy.pause : copy.resume}
          </Button>
        </>
      }
      extra={
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500">{liveCopy.telemetry.inject}:</span>
          {INJECT.map((i) => (
            <button
              key={i.kind}
              type="button"
              disabled={busy}
              onClick={() => void session.inject(i.kind, 1, i.duration)}
              className="rounded-full border px-3 py-1 font-medium transition-colors duration-200 hover:bg-slate-50 disabled:opacity-40"
              style={{ borderColor: EVENT_COLOR[i.kind], color: EVENT_COLOR[i.kind] }}
            >
              {liveCopy.telemetry.events[i.kind]}
            </button>
          ))}
        </div>
      }
      stats={{
        rate: playing ? liveCopy.telemetry.rate(TICK_HZ, speed) : liveCopy.telemetry.rate(0, speed),
        buffer: rows.length,
        connection: playing ? liveCopy.telemetry.streaming : liveCopy.telemetry.paused,
        ok: playing,
      }}
    />
  )
}

export default function Telemetry() {
  return (
    <>
      <Banner {...banners.telemetry} />
      {USE_MOCK ? (
        <MockTelemetry />
      ) : (
        <SessionGate>
          <LiveTelemetry />
        </SessionGate>
      )}
    </>
  )
}
