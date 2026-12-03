import { useState } from 'react'
import { Area, ComposedChart, Line, ResponsiveContainer, XAxis, YAxis } from 'recharts'

import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, levers, whatIfPage } from '../content'
import { BASELINE, LEVER_IDS, PRESETS, RANGE, ZERO, predict, trajectory } from '../mock/whatif'
import type { Settings } from '../mock/whatif'
import { navigate } from '../router'

const pct = (p: number) => `${Math.round(p * 100)}%`

export default function WhatIf() {
  const [settings, setSettings] = useState<Settings>(ZERO)
  const result = predict(settings)
  const data = trajectory(settings)
  return (
    <>
      <Banner {...banners['what-if']} />
      <Card className="p-6">
        <CardHeader
          eyebrow={whatIfPage.eyebrow}
          title={whatIfPage.title}
          right={
            <>
              <SimBadge />
              <Button variant="secondary" icon="refresh" onClick={() => setSettings(ZERO)}>
                {whatIfPage.reset}
              </Button>
            </>
          }
        />
        <div className="mt-4 flex gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setSettings(p.settings)}
              className={`rounded-full border px-3 py-1.5 text-xs font-medium ${p.id === 'cpu' ? 'border-orange-200 bg-orange-50 text-orange-600' : 'border-emerald-200 bg-emerald-50 text-emerald-700'}`}
            >
              {p.id === 'cpu'
                ? whatIfPage.presets.cpu(pct(predict(p.settings).risk))
                : whatIfPage.presets.db(pct(BASELINE.risk), pct(predict(p.settings).risk))}
            </button>
          ))}
        </div>
        <div className="mt-6 grid gap-8 lg:grid-cols-2">
          <div className="space-y-5">
            {LEVER_IDS.map((id) => (
              <label key={id} className="block text-xs text-slate-600">
                <div className="flex justify-between">
                  <span>{levers[id]}</span>
                  <span className="font-mono text-indigo-600">{settings[id]}%</span>
                </div>
                <input
                  type="range"
                  min={RANGE.min}
                  max={RANGE.max}
                  step={RANGE.step}
                  value={settings[id]}
                  onChange={(e) => setSettings({ ...settings, [id]: Number(e.target.value) })}
                  className="mt-2 w-full accent-indigo-600"
                />
              </label>
            ))}
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-widest text-slate-500">{whatIfPage.riskAfter}</div>
            <div className="mt-1 text-2xl font-semibold tabular-nums text-emerald-600">{pct(result.risk)}</div>
            <div className="h-40">
              <ResponsiveContainer>
                <ComposedChart data={data}>
                  <XAxis dataKey="minute" hide />
                  <YAxis domain={[0, 1]} hide />
                  <Area dataKey="band" fill="#a7f3d0" stroke="none" />
                  <Line dataKey="intervened" stroke="#059669" dot={false} />
                  <Line dataKey="baseline" stroke="#e11d48" strokeDasharray="4 4" dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </Card>
      <Card className="flex items-center justify-between bg-indigo-50/50 p-5">
        <div>
          <div className="font-semibold">{whatIfPage.ctaTitle}</div>
          <p className="text-xs text-slate-500">{whatIfPage.ctaText}</p>
        </div>
        <Button onClick={() => navigate('recommendation')}>{whatIfPage.cta}</Button>
      </Card>
    </>
  )
}
