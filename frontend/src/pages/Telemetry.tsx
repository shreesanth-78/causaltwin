import { useEffect, useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, XAxis, YAxis } from 'recharts'

import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, telemetryPage } from '../content'
import { telemetry } from '../mock'
import { createTelemetryStream } from '../mock/telemetry'
import type { TelemetryPoint } from '../mock/telemetry'

const COLORS = { latency: '#0ea5e9', cpu: '#8b5cf6', traffic: '#059669', risk: '#e11d48' }

export default function Telemetry() {
  const [points, setPoints] = useState<TelemetryPoint[]>([])
  const [paused, setPaused] = useState(false)
  useEffect(() => {
    if (paused) return
    const stream = createTelemetryStream()
    const id = window.setInterval(() => setPoints([stream.next()]), 1000 / telemetry.rateHz)
    return () => window.clearInterval(id)
  }, [paused])
  const risk = telemetry.currentRisk
  return (
    <>
      <Banner {...banners.telemetry} />
      <Card className="p-6">
        <CardHeader
          eyebrow={telemetryPage.eyebrow}
          title={telemetryPage.title}
          right={
            <>
              <SimBadge />
              <Button variant="secondary" icon={paused ? 'play' : 'pause'} onClick={() => setPaused((p) => !p)}>
                {paused ? telemetryPage.resume : telemetryPage.pause}
              </Button>
            </>
          }
        />
        <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_180px]">
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={points}>
                <CartesianGrid stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="t" hide />
                <YAxis domain={[0, 100]} hide />
                {(Object.keys(COLORS) as (keyof typeof COLORS)[]).map((k) => (
                  <Line key={k} dataKey={k} stroke={COLORS[k]} isAnimationActive={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 p-4">
            <div className="text-3xl font-semibold tabular-nums">{Math.round(risk * 100)}%</div>
            <div className="mt-2 text-[11px] uppercase tracking-widest text-slate-500">{telemetryPage.outageRisk}</div>
            <span className="mt-2 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] text-emerald-700">{telemetryPage.nominal}</span>
          </div>
        </div>
      </Card>
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{telemetryPage.stats.rate}</div>
          <div className="mt-1 font-mono text-xl text-sky-600">{telemetryPage.hz(telemetry.rateHz)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{telemetryPage.stats.buffer}</div>
          <div className="mt-1 font-mono text-xl text-violet-600">{telemetryPage.pts(telemetry.prefill)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-[11px] uppercase tracking-widest text-slate-500">{telemetryPage.stats.connection}</div>
          <div className="mt-1 font-mono text-xl text-emerald-600">{telemetryPage.healthy}</div>
        </Card>
      </div>
    </>
  )
}
