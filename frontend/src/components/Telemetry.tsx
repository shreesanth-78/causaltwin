import { memo, useMemo } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { EVENT_COLORS, LABELS, clock } from '../format'
import type { RegimeChange, Row, SimEvent } from '../types'

type Series = { key: keyof Row; color: string; domain?: [number, number] }

const SERIES: Series[] = [
  { key: 'traffic_rps', color: '#94a3b8' },
  { key: 'cpu_util', color: '#60a5fa', domain: [0, 100] },
  { key: 'db_connections', color: '#34d399', domain: [0, 100] },
  { key: 'api_latency_ms', color: '#f472b6' },
  { key: 'error_rate', color: '#fb923c' },
]

function outageSpans(rows: Row[]): [number, number][] {
  const spans: [number, number][] = []
  let start: number | null = null
  for (const r of rows) {
    if (r.outage > 0.5 && start === null) start = r.minute
    if (r.outage <= 0.5 && start !== null) {
      spans.push([start, r.minute])
      start = null
    }
  }
  if (start !== null && rows.length) spans.push([start, rows[rows.length - 1].minute])
  return spans
}

type Props = { rows: Row[]; events: SimEvent[]; regimes: RegimeChange[] }

function Telemetry({ rows, events, regimes }: Props) {
  const lo = rows.length ? rows[0].minute : 0
  const hi = rows.length ? rows[rows.length - 1].minute : 1
  const visible = useMemo(
    () =>
      events
        .filter((e) => e.end > lo && e.start <= hi)
        .map((e) => ({ ...e, x1: Math.max(e.start, lo), x2: Math.min(e.end, hi) })),
    [events, lo, hi],
  )
  const outages = useMemo(() => outageSpans(rows), [rows])
  const shifts = regimes.filter((r) => r.time >= lo && r.time <= hi)
  const outageMinutes = rows.reduce((n, r) => n + (r.outage > 0.5 ? 1 : 0), 0)

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div className="mb-2 flex items-baseline justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">Telemetry</h2>
        <div className="flex gap-3 text-xs text-slate-400">
          {Object.entries(EVENT_COLORS).map(([k, c]) => (
            <span key={k} className="flex items-center gap-1">
              <span className="inline-block h-2 w-3 rounded-sm" style={{ background: c, opacity: 0.5 }} />
              {LABELS[k]}
            </span>
          ))}
          <span className="flex items-center gap-1">
            <span className="inline-block h-2 w-3 rounded-sm bg-rose-500/40" />
            outage ({outageMinutes} min)
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block h-3 w-0.5 bg-fuchsia-400" />
            regime shift
          </span>
        </div>
      </div>
      <div className="space-y-1">
        {SERIES.map((s, i) => (
          <div key={s.key} className="h-[92px]">
            <div className="pl-12 text-[11px] text-slate-400">{LABELS[s.key]}</div>
            <ResponsiveContainer width="100%" height="85%">
              <LineChart data={rows} syncId="telemetry" margin={{ top: 2, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="#1e293b" vertical={false} />
                <XAxis
                  dataKey="minute"
                  type="number"
                  domain={[lo, hi]}
                  hide={i < SERIES.length - 1}
                  tickFormatter={(m: number) => clock(m).slice(6)}
                  tick={{ fill: '#64748b', fontSize: 10 }}
                  allowDataOverflow
                />
                <YAxis
                  width={44}
                  domain={s.domain ?? ['auto', 'auto']}
                  tick={{ fill: '#64748b', fontSize: 10 }}
                  tickFormatter={(v: number) => (s.key === 'error_rate' ? v.toFixed(2) : String(Math.round(v)))}
                />
                {visible.map((e) => (
                  <ReferenceArea
                    key={`${e.kind}-${e.start}`}
                    x1={e.x1}
                    x2={e.x2}
                    fill={EVENT_COLORS[e.kind]}
                    fillOpacity={0.12 + 0.18 * e.magnitude}
                    ifOverflow="hidden"
                  />
                ))}
                {s.key === 'api_latency_ms' || s.key === 'error_rate'
                  ? outages.map(([a, b]) => (
                      <ReferenceArea key={`o-${a}`} x1={a} x2={b} fill="#f43f5e" fillOpacity={0.25} ifOverflow="hidden" />
                    ))
                  : null}
                {shifts.map((r) => (
                  <ReferenceLine key={`r-${r.time}`} x={r.time} stroke="#e879f9" strokeDasharray="4 3" />
                ))}
                <Tooltip
                  contentStyle={{ background: '#0f172a', border: '1px solid #334155', fontSize: 12 }}
                  labelFormatter={(m) => clock(Number(m))}
                  formatter={(v) => [Number(v).toFixed(s.key === 'error_rate' ? 4 : 1), LABELS[s.key]]}
                />
                <Line type="monotone" dataKey={s.key} stroke={s.color} dot={false} strokeWidth={1.4} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ))}
      </div>
    </section>
  )
}

export default memo(Telemetry)
