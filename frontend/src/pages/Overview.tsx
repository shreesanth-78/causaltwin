import { useState } from 'react'

import { Icon } from '../components/icons'
import { Banner, Button, Card, Eyebrow, SimBadge } from '../components/ui'
import { banners, fill, overview } from '../content'
import { court } from '../mock'

function Sparkline({ path, color }: { path: string; color: string }) {
  return (
    <svg viewBox="0 0 110 50" className="h-12 w-28">
      <path d={`${path} L110 50 L0 50 Z`} fill={color} opacity={0.15} />
      <path d={path} fill="none" stroke={color} strokeWidth={1.6} />
    </svg>
  )
}

function Side({
  tone,
  label,
  tag,
  action,
  why,
  rate,
}: {
  tone: 'naive' | 'causal'
  label: string
  tag: string
  action: string
  why: string
  rate: number
}) {
  const naive = tone === 'naive'
  return (
    <div className={`flex flex-col p-6 ${naive ? 'bg-orange-50/40' : 'bg-emerald-50/40'}`}>
      <div className="flex items-center justify-between">
        <span className={`text-sm font-semibold ${naive ? 'text-orange-500' : 'text-emerald-600'}`}>{label}</span>
        <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] text-slate-500">{tag}</span>
      </div>
      <div className="mt-6 flex items-start justify-between gap-4">
        <div>
          <div className="text-2xl font-semibold text-slate-900">{action}</div>
          <p className="mt-2 text-sm text-slate-500">{why}</p>
        </div>
        <Sparkline
          path={naive ? 'M0 8 C20 4 40 6 60 10 S90 8 110 9' : 'M0 4 L60 30 L95 44 L110 44'}
          color={naive ? '#f97316' : '#059669'}
        />
      </div>
      <div className="mt-6 flex items-end justify-between border-t border-slate-200 pt-4">
        <Eyebrow className="text-slate-500">{overview.successRate}</Eyebrow>
        <span className={`text-2xl font-semibold tabular-nums ${naive ? 'text-orange-500' : 'text-emerald-600'}`}>
          {Math.round(rate * 100)}%
        </span>
      </div>
    </div>
  )
}

export default function Overview() {
  const [, setRun] = useState(0)
  const b = banners.overview
  return (
    <>
      <Banner eyebrow={b.eyebrow} title={b.title} subtitle={fill(b.subtitle, court.incidents)} />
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
            <SimBadge />
            <Button icon="sparkles" onClick={() => setRun((r) => r + 1)}>
              {overview.rerun}
            </Button>
          </div>
        </div>
        <div className="grid md:grid-cols-2 md:divide-x md:divide-slate-200">
          <Side
            tone="naive"
            label={overview.naiveLabel}
            tag={overview.naiveTag}
            action={overview.naiveAction(court.naive.change)}
            why={overview.naiveWhy}
            rate={court.naive.successRate}
          />
          <Side
            tone="causal"
            label={overview.causalLabel}
            tag={overview.causalTag}
            action={overview.causalAction(court.causal.change)}
            why={overview.causalWhy}
            rate={court.causal.successRate}
          />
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
          <div className="mt-2 text-2xl font-semibold tabular-nums text-indigo-700">{court.incidents}</div>
          <p className="mt-1 text-sm text-slate-500">{overview.evidenceText}</p>
        </div>
      </div>
    </>
  )
}
