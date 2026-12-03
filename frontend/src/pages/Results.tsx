import { Icon } from '../components/icons'
import { Banner, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, resultsPage as copy } from '../content'
import { narrative, scoreboard } from '../mock'

const pct = (p: number) => `${Math.round(p * 100)}%`

export default function Results() {
  const metrics: { label: string; value: string; color: string }[] = [
    { label: copy.metrics.f1, value: scoreboard.graphF1.toFixed(2), color: 'text-indigo-600' },
    { label: copy.metrics.precision, value: scoreboard.precision.toFixed(2), color: 'text-slate-900' },
    { label: copy.metrics.recall, value: scoreboard.recall.toFixed(2), color: 'text-slate-900' },
    { label: copy.metrics.predError, value: scoreboard.predError.toFixed(3), color: 'text-slate-900' },
    { label: copy.metrics.causalWin, value: pct(scoreboard.causalWin), color: 'text-emerald-600' },
    { label: copy.metrics.naiveWin, value: pct(scoreboard.naiveWin), color: 'text-orange-500' },
  ]
  return (
    <>
      <Banner {...banners.results} />
      <div className="grid gap-6 lg:grid-cols-[1fr_1.5fr]">
        <Card className="p-6">
          <CardHeader
            eyebrow={copy.confidenceEyebrow}
            title={copy.confidenceTitle}
            right={<Icon name="shield" className="h-5 w-5 text-emerald-500" />}
          />
          <div className="mt-5 grid grid-cols-2 gap-3">
            {copy.checks.map((c) => (
              <div key={c} className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                <span className="grid h-5 w-5 place-items-center rounded-full bg-emerald-100 text-emerald-600">
                  <Icon name="check" className="h-3 w-3" />
                </span>
                {c}
              </div>
            ))}
          </div>
          <div className="mt-5 flex items-center justify-between text-[11px] text-slate-500">
            <span>{copy.edgeStability}</span>
            <span className="flex items-center gap-2">
              {copy.low}
              <span className="h-1.5 w-28 rounded-full bg-gradient-to-r from-sky-200 to-indigo-600" />
              {copy.high}
            </span>
          </div>
        </Card>
        <Card className="p-6">
          <CardHeader
            eyebrow={copy.scoreEyebrow}
            title={copy.scoreTitle}
            right={
              <>
                <SimBadge />
                <span className="font-mono text-[10px] uppercase text-slate-500">{copy.incidents(scoreboard.incidents)}</span>
              </>
            }
          />
          <div className="mt-6 grid grid-cols-3 gap-6 md:grid-cols-6">
            {metrics.map((m) => (
              <div key={m.label}>
                <div className="text-[11px] uppercase tracking-widest text-slate-500">{m.label}</div>
                <div className={`mt-1 font-mono text-xl font-semibold tabular-nums ${m.color}`}>{m.value}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
      <Card className="p-6">
        <CardHeader
          eyebrow={copy.narrativeEyebrow}
          title={copy.narrativeTitle}
          right={<Icon name="sparkles" className="h-5 w-5 text-indigo-500" />}
        />
        <p className="mt-4 max-w-5xl text-[15px] leading-relaxed text-slate-700">{copy.narrative}</p>
        <div className="mt-4 flex flex-wrap gap-2 text-[11px]">
          {[
            copy.chips.rootCause(narrative.chips.rootCause),
            copy.chips.propagation(narrative.chips.propagationSeconds),
            copy.chips.rejected(narrative.chips.rejected),
            copy.chips.stability(pct(narrative.chips.stability)),
          ].map((c) => (
            <span key={c} className="rounded-full border border-indigo-100 bg-indigo-50 px-3 py-1 text-indigo-700">
              {c}
            </span>
          ))}
        </div>
      </Card>
    </>
  )
}
