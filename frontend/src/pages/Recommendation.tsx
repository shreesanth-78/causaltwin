import { CartesianGrid, ComposedChart, Line, ReferenceDot, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from 'recharts'

import { Icon } from '../components/icons'
import { Banner, Button, Card, CardHeader, Eyebrow, SimBadge } from '../components/ui'
import { banners, levers, recommendationPage as copy } from '../content'
import { court, recommendation as rec } from '../mock'
import { USE_MOCK } from '../config'
import LiveCourt from '../live/LiveCourt'
import SessionGate from '../live/SessionGate'
import { navigate } from '../router'

const pct = (p: number) => `${Math.round(p * 100)}%`

/** Ring plus a callout box drawn at the chosen frontier point. */
function ChosenMarker({ cx = 0, cy = 0 }: { cx?: number; cy?: number }) {
  const text = copy.chosenTip(rec.cost, pct(rec.riskAfter))
  const w = text.length * 5.6 + 16
  return (
    <g>
      <circle cx={cx} cy={cy} r={11} fill="none" stroke="#059669" strokeWidth={2} />
      <circle cx={cx} cy={cy} r={5} fill="#059669" />
      <g transform={`translate(${cx - w / 2}, ${cy - 42})`}>
        <rect width={w} height={22} rx={6} fill="#0f172a" />
        <text x={w / 2} y={15} textAnchor="middle" fontSize={10.5} fill="#ffffff">
          {text}
        </text>
        <path d={`M${w / 2 - 5} 22 L${w / 2} 27 L${w / 2 + 5} 22 z`} fill="#0f172a" />
      </g>
    </g>
  )
}

function Pareto() {
  return (
    <div>
      <div className="mb-1 text-xs font-semibold text-slate-700">{copy.paretoTitle}</div>
      <div className="h-[240px]">
        <ResponsiveContainer>
          <ComposedChart data={rec.pareto} margin={{ top: 40, right: 24, bottom: 18, left: 8 }}>
            <CartesianGrid stroke="#e2e8f0" />
            <XAxis
              dataKey="cost"
              type="number"
              domain={[0, 5]}
              ticks={[0, 1, 2, 3, 4, 5]}
              tick={{ fontSize: 10, fill: '#64748b' }}
              label={{ value: copy.paretoX, position: 'insideBottom', offset: -12, fontSize: 11, fill: '#475569' }}
            />
            <YAxis
              domain={[0, 0.6]}
              ticks={[0, 0.2, 0.4, 0.6]}
              tickFormatter={pct}
              width={44}
              tick={{ fontSize: 10, fill: '#64748b' }}
              label={{ value: copy.paretoY, angle: -90, position: 'insideLeft', offset: 4, fontSize: 11, fill: '#475569', style: { textAnchor: 'middle' } }}
            />
            <Tooltip
              formatter={(v, name) => (name === 'risk' ? [pct(Number(v)), copy.paretoY] : [String(v), copy.paretoX])}
              labelFormatter={(c) => `${copy.paretoX}: ${c}`}
              contentStyle={{ borderRadius: 10, border: '1px solid #e2e8f0', fontSize: 12 }}
            />
            <Line dataKey="risk" stroke="#6366f1" strokeWidth={2} dot={false} isAnimationActive={false} />
            <Scatter dataKey="risk" fill="#6366f1" isAnimationActive={false} />
            <ReferenceDot x={rec.chosenCost} y={rec.riskAfter} shape={(p: { cx?: number; cy?: number }) => <ChosenMarker cx={p.cx} cy={p.cy} />} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

function CompareCard({ tone }: { tone: 'naive' | 'causal' }) {
  const naive = tone === 'naive'
  const fix = naive ? court.naive : court.causal
  return (
    <div className={`flex items-center justify-between gap-4 rounded-xl border p-4 ${naive ? 'border-orange-200 bg-orange-50/60' : 'border-emerald-200 bg-emerald-50/60'}`}>
      <div>
        <Eyebrow className={naive ? 'text-orange-500' : 'text-emerald-600'}>{naive ? copy.naive.tag : copy.causal.tag}</Eyebrow>
        <div className="mt-1 text-lg font-semibold text-slate-900">{naive ? copy.naive.action(fix.change) : copy.causal.action(fix.change)}</div>
      </div>
      <div className="flex items-center gap-3 text-right">
        <Icon name="arrowRight" className="h-4 w-4 text-slate-400" />
        <div>
          <div className={`text-2xl font-semibold tabular-nums ${naive ? 'text-orange-500' : 'text-emerald-600'}`}>{copy.riskAfter(pct(fix.risk))}</div>
          <div className="text-[11px] text-slate-500">{copy.baseline(pct(court.baselineRisk))}</div>
        </div>
      </div>
    </div>
  )
}

function MockRecommendation() {
  return (
    <>
      <Banner {...banners.recommendation} />
      <Card className="p-6">
        <CardHeader eyebrow={copy.compareEyebrow} title={copy.compareTitle} right={<SimBadge />} />
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <CompareCard tone="naive" />
          <CompareCard tone="causal" />
        </div>
      </Card>
      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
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
                <div className="font-mono tabular-nums">{`${Math.round(rec.ci[0] * 100)}–${pct(rec.ci[1])}`}</div>
              </div>
              <div>
                <div className="text-slate-500">{copy.stability}</div>
                <div className="font-mono tabular-nums">{pct(rec.stability)}</div>
              </div>
              <div>
                <div className="text-slate-500">{copy.cost}</div>
                <div className="font-mono tabular-nums">{copy.units(rec.cost)}</div>
              </div>
            </div>
          </div>
          <div className="mt-5">
            <Pareto />
          </div>
          <div className="mt-3 flex justify-end">
            <Button icon="check" onClick={() => navigate('what-if', { [rec.lever]: rec.change })}>
              <span title={copy.applyHint}>{copy.apply}</span>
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

export default function Recommendation() {
  if (USE_MOCK) return <MockRecommendation />
  return (
    <>
      <Banner {...banners.recommendation} />
      <SessionGate>
        <LiveCourt />
      </SessionGate>
    </>
  )
}
