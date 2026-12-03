import { Icon } from '../components/icons'
import { Banner, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, nodeLabels, resultsPage as copy } from '../content'
import { narrative, scoreboard } from '../mock'
import { EDGES, stabilityTier } from '../mock/graph'

const pct = (p: number) => `${Math.round(p * 100)}%`
const TIER_BAR = { high: 'bg-indigo-500', medium: 'bg-sky-400', low: 'bg-amber-400' }
const TIER_PILL = { high: 'bg-indigo-50 text-indigo-700', medium: 'bg-sky-50 text-sky-700', low: 'bg-amber-50 text-amber-700' }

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
        <CardHeader eyebrow={copy.edgesEyebrow} title={copy.edgesTitle} right={<SimBadge />} />
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wider text-slate-400">
            <tr className="border-b border-slate-100">
              <th className="py-2 font-medium">{copy.edgeCols.edge}</th>
              <th className="py-2 font-medium">{copy.edgeCols.lag}</th>
              <th className="w-[34%] py-2 font-medium">{copy.edgeCols.stability}</th>
              <th className="py-2 font-medium">{copy.edgeCols.tier}</th>
              <th className="py-2 font-medium">{copy.edgeCols.refutation}</th>
            </tr>
          </thead>
          <tbody>
            {EDGES.map((e) => {
              const tier = stabilityTier(e.stability)
              return (
                <tr key={`${e.source}-${e.target}`} className="border-b border-slate-50 last:border-0">
                  <td className="py-2 text-slate-800">
                    {nodeLabels[e.source]} <span className="text-slate-400">→</span> {nodeLabels[e.target]}
                  </td>
                  <td className="py-2 font-mono tabular-nums text-slate-600">{e.lagSeconds}s</td>
                  <td className="py-2">
                    <div className="flex items-center gap-3">
                      <div className="h-1.5 flex-1 rounded-full bg-slate-100">
                        <div className={`h-1.5 rounded-full ${TIER_BAR[tier]}`} style={{ width: pct(e.stability) }} />
                      </div>
                      <span className="w-10 text-right font-mono text-xs tabular-nums text-slate-600">{pct(e.stability)}</span>
                    </div>
                  </td>
                  <td className="py-2">
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${TIER_PILL[tier]}`}>{copy.tiers[tier]}</span>
                  </td>
                  <td className="py-2">
                    <span className={`text-xs ${e.refutation === 'passed' ? 'text-emerald-600' : 'text-amber-600'}`}>{copy.refutations[e.refutation]}</span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </Card>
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
