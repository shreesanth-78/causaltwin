import { CartesianGrid, Line, LineChart, ResponsiveContainer, XAxis, YAxis } from 'recharts'

import { Icon } from '../components/icons'
import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, levers, recommendationPage as copy } from '../content'
import { recommendation as rec } from '../mock'
import { navigate } from '../router'

const pct = (p: number) => `${Math.round(p * 100)}%`

export default function Recommendation() {
  return (
    <>
      <Banner {...banners.recommendation} />
      <div className="grid gap-6 lg:grid-cols-[1fr_1.5fr]">
        <Card className="p-6">
          <CardHeader eyebrow={copy.eyebrow} title={copy.title} right={<SimBadge />} />
          <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
            <div className="flex justify-between">
              <span className="text-xs text-slate-500">{copy.interveneOn}</span>
              <span className="rounded-md bg-emerald-500 px-2 py-0.5 font-mono text-xs font-semibold text-white">{rec.change}%</span>
            </div>
            <div className="mt-1 font-mono font-semibold">{levers[rec.lever].toLowerCase()}</div>
            <div className="mt-3 flex items-center gap-3 text-2xl font-semibold tabular-nums">
              <span className="text-rose-600">{pct(rec.riskBefore)}</span>
              <Icon name="arrowRight" className="h-4 w-4 text-slate-400" />
              <span className="text-emerald-600">{pct(rec.riskAfter)}</span>
            </div>
            <div className="mt-3 grid grid-cols-3 text-[11px]">
              <div>
                <div className="text-slate-500">{copy.ci}</div>
                <div className="font-mono">{`${Math.round(rec.ci[0] * 100)}–${pct(rec.ci[1])}`}</div>
              </div>
              <div>
                <div className="text-slate-500">{copy.stability}</div>
                <div className="font-mono">{pct(rec.stability)}</div>
              </div>
              <div>
                <div className="text-slate-500">{copy.cost}</div>
                <div className="font-mono">{copy.units(rec.cost)}</div>
              </div>
            </div>
          </div>
          <div className="mt-4 flex items-end gap-4">
            <div className="h-28 flex-1">
              <ResponsiveContainer>
                <LineChart data={rec.pareto}>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="cost" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} width={28} />
                  <Line dataKey="risk" stroke="#4f46e5" />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <Button icon="check" onClick={() => navigate('what-if')}>
              {copy.apply}
            </Button>
          </div>
        </Card>
        <Card className="p-6">
          <CardHeader eyebrow={copy.rationaleEyebrow} title={copy.rationaleTitle} />
          <ol className="mt-5 space-y-5">
            {copy.rationale.map((r, i) => (
              <li key={r.title} className="flex gap-4">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-indigo-50 font-mono text-xs text-indigo-600">
                  {String(i + 1).padStart(2, '0')}
                </span>
                <div>
                  <div className="text-sm font-semibold">{r.title}</div>
                  <p className="mt-1 text-sm text-slate-500">{r.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </>
  )
}
