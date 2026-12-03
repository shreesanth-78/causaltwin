import { useState } from 'react'
import { Area, AreaChart, CartesianGrid, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Icon } from '../components/icons'
import { Banner, Button, Card, Eyebrow, SimBadge } from '../components/ui'
import { banners, fill, overview } from '../content'
import { usePrefersReducedMotion } from '../hooks'
import { useHeadline } from '../evaluated'
import type { Headline } from '../evaluated'
import { court, courtCurve, courtTimeline } from '../mock'
import { navigate } from '../router'

const pct = (p: number) => `${Math.round(p * 100)}%`

const TONE = {
  naive: { stroke: '#f97316', fill: '#fdba74', text: 'text-orange-500', bg: 'bg-orange-50/40' },
  causal: { stroke: '#059669', fill: '#6ee7b7', text: 'text-emerald-600', bg: 'bg-emerald-50/40' },
}

function OutageChart({ tone, after, run }: { tone: 'naive' | 'causal'; after: number; run: number }) {
  const reduced = usePrefersReducedMotion()
  const t = TONE[tone]
  const data = courtCurve(after)
  const id = `court-${tone}`
  return (
    <div className="h-[220px]">
      <ResponsiveContainer>
        <AreaChart key={run} data={data} margin={{ top: 18, right: 12, bottom: 4, left: 0 }}>
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={t.fill} stopOpacity={0.55} />
              <stop offset="100%" stopColor={t.fill} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#e2e8f0" vertical={false} />
          <ReferenceArea
            x1={courtTimeline.incident[0]}
            x2={courtTimeline.incident[1]}
            fill="#94a3b8"
            fillOpacity={0.12}
            label={{ value: overview.incidentWindow, position: 'insideTopLeft', fontSize: 10, fill: '#64748b' }}
          />
          <XAxis
            dataKey="minute"
            type="number"
            domain={[0, courtTimeline.minutes]}
            ticks={[0, 10, 20, 30, 40, 50, 60]}
            tick={{ fontSize: 10, fill: '#64748b' }}
            tickLine={false}
            axisLine={{ stroke: '#cbd5e1' }}
          />
          <YAxis
            domain={[0, 1]}
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            tickFormatter={pct}
            tick={{ fontSize: 10, fill: '#64748b' }}
            width={40}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            formatter={(v) => [pct(Number(v)), overview.chartY]}
            labelFormatter={(m) => `${m} min`}
            contentStyle={{ borderRadius: 10, border: '1px solid #e2e8f0', fontSize: 12 }}
          />
          <ReferenceLine
            x={courtTimeline.fixAt}
            stroke="#4f46e5"
            strokeDasharray="4 3"
            label={{ value: overview.fixApplied, position: 'top', fontSize: 10, fill: '#4f46e5' }}
          />
          <Area
            type="monotone"
            dataKey="p"
            stroke={t.stroke}
            strokeWidth={2.2}
            fill={`url(#${id})`}
            isAnimationActive={!reduced}
            animationDuration={550}
            animationEasing="ease-out"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

function Side({ tone, run, headline }: { tone: 'naive' | 'causal'; run: number; headline: Headline }) {
  const naive = tone === 'naive'
  const fix = naive ? court.naive : court.causal
  const t = TONE[tone]
  return (
    <div className={`flex flex-col p-6 ${t.bg}`}>
      <div className="flex items-center justify-between">
        <span className={`text-sm font-semibold ${t.text}`}>{naive ? overview.naiveLabel : overview.causalLabel}</span>
        <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] text-slate-500">
          {naive ? overview.naiveTag : overview.causalTag}
        </span>
      </div>
      <div className="mt-4 flex items-end justify-between gap-4">
        <div>
          <div className="text-2xl font-semibold text-slate-900">
            {naive ? overview.naiveAction(fix.change) : overview.causalAction(fix.change)}
          </div>
          <p className="mt-1 text-sm text-slate-500">{naive ? overview.naiveWhy : overview.causalWhy}</p>
        </div>
        <span className={`shrink-0 rounded-full bg-white px-2.5 py-1 text-xs font-semibold tabular-nums shadow-sm ${t.text}`}>
          {naive ? overview.stillHigh(pct(fix.risk)) : overview.dropsTo(pct(fix.risk))}
        </span>
      </div>
      <div className="mt-4 rounded-xl border border-slate-200 bg-white/80 px-2 pt-2">
        <div className="flex justify-between px-2 text-[10px] text-slate-400">
          <span className="uppercase tracking-wider">{overview.chartY}</span>
          <span className="font-medium text-slate-500">
            {headline.source === 'evaluated' ? overview.illustrative : overview.caption(court.incidents)}
          </span>
        </div>
        <OutageChart tone={tone} after={fix.risk} run={run} />
        <div className="pb-2 text-center text-[10px] text-slate-400">{overview.chartX}</div>
      </div>
      <div className="mt-4 flex items-end justify-between border-t border-slate-200 pt-4">
        <Eyebrow className="text-slate-500">
          {headline.source === 'evaluated' ? overview.preventedRate(headline.evaluatedIncidents) : overview.successRate}
        </Eyebrow>
        <span className={`text-2xl font-semibold tabular-nums ${t.text}`}>
          {pct(naive ? headline.naivePrevention : headline.causalPrevention)}
        </span>
      </div>
    </div>
  )
}

export default function Overview() {
  const [run, setRun] = useState(0)
  const headline = useHeadline()
  const b = banners.overview
  return (
    <>
      <Banner eyebrow={b.eyebrow} title={b.title} subtitle={fill(b.subtitle, headline.totalIncidents)} />
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-indigo-50 text-indigo-600">
              <Icon name="scale" />
            </span>
            <div>
              <Eyebrow className="text-slate-500">{overview.courtEyebrow}</Eyebrow>
              <h2 className="text-lg font-semibold">{overview.courtTitle}</h2>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {headline.source === 'evaluated' && <SimBadge kind="evaluated" />}
            <SimBadge />
            <Button icon="sparkles" onClick={() => setRun((r) => r + 1)}>
              {overview.rerun}
            </Button>
          </div>
        </div>
        <div className="grid md:grid-cols-2 md:divide-x md:divide-slate-200">
          <Side tone="naive" run={run} headline={headline} />
          <Side tone="causal" run={run} headline={headline} />
        </div>
      </Card>
      <div className="grid gap-4 md:grid-cols-3">
        {overview.strategies.map((s, i) => (
          <div key={s.title} className={`rounded-2xl border p-5 ${i === 0 ? 'border-orange-100 bg-orange-50/60' : 'border-emerald-100 bg-emerald-50/60'}`}>
            <Eyebrow className={i === 0 ? 'text-orange-500' : 'text-emerald-600'}>{s.eyebrow}</Eyebrow>
            <div className="mt-2 font-semibold">{s.title}</div>
            <p className="mt-1 text-sm text-slate-500">{s.text}</p>
          </div>
        ))}
        <div className="rounded-2xl border border-indigo-100 bg-indigo-50/60 p-5">
          <Eyebrow>{overview.evidenceEyebrow}</Eyebrow>
          <div className="mt-2 text-2xl font-semibold tabular-nums text-indigo-700">{headline.totalIncidents}</div>
          <p className="mt-1 text-sm text-slate-500">
            {headline.source === 'evaluated' ? overview.evidenceEvaluated(headline.evaluatedIncidents) : overview.evidenceText}
          </p>
        </div>
      </div>
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <Eyebrow>{overview.readEyebrow}</Eyebrow>
          <Button variant="secondary" icon="book" onClick={() => navigate('problem')}>
            {overview.readCta}
          </Button>
        </div>
        <ol className="mt-4 grid gap-4 md:grid-cols-3">
          {overview.readSteps.map((step, i) => (
            <li key={step.title} className="flex gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-indigo-600 text-xs font-semibold text-white">{i + 1}</span>
              <div>
                <div className="text-sm font-semibold text-slate-900">{step.title}</div>
                <p className="mt-1 text-sm text-slate-500">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </Card>
    </>
  )
}
