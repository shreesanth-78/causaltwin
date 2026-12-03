import { Icon } from '../components/icons'
import type { IconName } from '../components/icons'
import { Logo } from '../components/Shell'
import { PROJECT } from '../config'
import { brand, landing, overview } from '../content'
import { SimBadge } from '../components/ui'
import { useHeadline } from '../evaluated'
import { court } from '../mock'
import { href, navigate } from '../router'

const pct = (p: number) => `${Math.round(p * 100)}%`

function OrbitTile({ icon, label, color, className }: { icon: IconName; label: string; color: string; className: string }) {
  return (
    <div className={`absolute flex h-24 w-24 flex-col items-center justify-center gap-2 rounded-2xl bg-white shadow-lg shadow-slate-200 ${className}`}>
      <span className={`grid h-10 w-10 place-items-center rounded-xl text-white ${color}`}>
        <Icon name={icon} className="h-5 w-5" />
      </span>
      <span className="text-[11px] text-slate-600">{label}</span>
    </div>
  )
}

export default function Landing() {
  const [a, b, c, d] = landing.headline
  const headline = useHeadline()
  const evaluated = headline.source === 'evaluated'
  return (
    <div className="relative min-h-screen overflow-hidden bg-slate-50 text-slate-900">
      <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-indigo-500 via-sky-400 to-teal-400" />
      <div className="pointer-events-none absolute -left-40 top-20 h-96 w-96 rounded-full bg-indigo-200/40 blur-3xl" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[28rem] w-[28rem] rounded-full bg-cyan-100/70 blur-3xl" />

      <section className="relative mx-auto grid min-h-screen max-w-7xl items-center gap-12 px-10 py-16 lg:grid-cols-[1.1fr_1fr]">
        <div>
          <div className="flex items-center gap-3">
            <Logo />
            <div>
              <div className="text-lg font-semibold">
                {brand.first}
                <span className="text-indigo-600">{brand.second}</span>
              </div>
              <div className="text-[10px] uppercase tracking-[0.25em] text-slate-500">{brand.tagline}</div>
            </div>
          </div>
          <span className="mt-16 inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.2em] text-indigo-600">
            <Icon name="sparkles" className="h-3.5 w-3.5" />
            {landing.pill}
          </span>
          <h1 className="mt-6 text-6xl font-bold leading-[1.05] tracking-tight">
            {a}
            <br />
            {b}{' '}
            <span className="bg-gradient-to-r from-indigo-600 to-sky-500 bg-clip-text text-transparent">{c}</span>
            <br />
            <span className="bg-gradient-to-r from-sky-500 to-teal-400 bg-clip-text text-transparent">{d}</span>
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-slate-600">{landing.lead}</p>
          <div className="mt-8 flex items-center gap-5">
            <button
              type="button"
              onClick={() => navigate('overview')}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-indigo-500/30 transition-colors duration-200 hover:bg-indigo-500"
            >
              {landing.cta}
              <Icon name="arrowRight" className="h-4 w-4" />
            </button>
            <span className="text-sm text-slate-500">{landing.ctaNote}</span>
          </div>
          <div className="mt-14 flex gap-6 text-[11px] uppercase tracking-[0.2em] text-slate-400">
            {landing.steps.map((s, i) => (
              <span key={s}>
                {s}
                {i < landing.steps.length - 1 && <span className="ml-6">/</span>}
              </span>
            ))}
          </div>
        </div>

        <div className="relative mx-auto h-[480px] w-[480px]">
          <div className="absolute inset-0 rounded-full border border-slate-200 bg-white/60" />
          <div className="absolute inset-10 rounded-full border border-dashed border-sky-200" />
          <div className="absolute inset-24 rounded-full border border-dashed border-indigo-200" />
          <div className="absolute left-1/2 top-1/2 flex -translate-x-1/2 -translate-y-1/2 flex-col items-center gap-3">
            <span className="grid h-28 w-28 place-items-center rounded-3xl bg-gradient-to-br from-indigo-600 to-sky-400 text-white shadow-2xl shadow-indigo-500/40">
              <Icon name="pulse" className="h-10 w-10" />
            </span>
            <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-indigo-600">{landing.orbit.core}</span>
          </div>
          <OrbitTile icon="server" label={landing.orbit.services} color="bg-indigo-500" className="left-10 top-32" />
          <OrbitTile icon="database" label={landing.orbit.database} color="bg-violet-500" className="right-10 top-32" />
          <OrbitTile icon="pulse" label={landing.orbit.signals} color="bg-sky-500" className="bottom-24 left-10" />
          <OrbitTile icon="graph" label={landing.orbit.causality} color="bg-emerald-500" className="bottom-24 right-10" />
        </div>
      </section>

      <section className="relative mx-auto max-w-7xl px-10 pb-16">
        <div className="grid gap-5 md:grid-cols-3">
          {[
            {
              value: String(headline.totalIncidents),
              label: evaluated && headline.noIncident !== null
                ? landing.stats.incidentsEvaluated(headline.evaluatedIncidents, headline.noIncident)
                : landing.stats.incidents,
              tone: 'text-indigo-600',
            },
            {
              value: `${pct(headline.causalPrevention)} vs ${pct(headline.naivePrevention)}`,
              label: evaluated ? landing.stats.successEvaluated : landing.stats.success,
              tone: 'text-emerald-600',
            },
            { value: headline.graphF1.toFixed(2), label: landing.stats.f1, tone: 'text-sky-600' },
          ].map((s) => (
            <div key={s.label} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className={`text-4xl font-bold tabular-nums ${s.tone}`}>{s.value}</div>
              <div className="mt-2 text-sm text-slate-500">{s.label}</div>
            </div>
          ))}
        </div>
        <div className="mt-3 flex items-center gap-2 text-xs text-slate-400">
          <SimBadge kind={evaluated ? 'evaluated' : 'placeholder'} />
          {evaluated ? landing.evaluated : landing.simulated}
        </div>

        <div className="mt-10 grid items-center gap-8 rounded-3xl border border-orange-100 bg-gradient-to-br from-orange-50 via-white to-emerald-50 p-8 lg:grid-cols-[1.2fr_1fr]">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.2em] text-orange-500">{landing.teaserEyebrow}</div>
            <h2 className="mt-3 text-3xl font-semibold leading-tight">{landing.teaserTitle}</h2>
            <p className="mt-3 text-slate-600">{landing.teaserText}</p>
            <a
              href={href('problem')}
              className="mt-5 inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-800 shadow-sm transition-colors duration-200 hover:bg-slate-50"
            >
              {landing.teaserCta}
              <Icon name="arrowRight" className="h-4 w-4" />
            </a>
          </div>
          <div className="space-y-3">
            {[
              { label: landing.teaserNaive(overview.naiveAction(court.naive.change), pct(court.naive.risk)), risk: court.naive.risk, bar: 'bg-orange-400' },
              { label: landing.teaserCausal(overview.causalAction(court.causal.change), pct(court.causal.risk)), risk: court.causal.risk, bar: 'bg-emerald-500' },
            ].map((r) => (
              <div key={r.label} className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="text-sm font-medium text-slate-800">{r.label}</div>
                <div className="mt-2 h-2 rounded-full bg-slate-100">
                  <div className={`h-2 rounded-full ${r.bar}`} style={{ width: pct(r.risk) }} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-12">
          <div className="text-[11px] font-semibold uppercase tracking-[0.2em] text-indigo-500">{landing.featuresEyebrow}</div>
          <h2 className="mt-2 text-2xl font-semibold">{landing.featuresTitle}</h2>
          <div className="mt-5 grid gap-4 md:grid-cols-3">
            {landing.features.map((f) => (
              <a
                key={f.title}
                href={href(f.page)}
                className="group rounded-2xl border border-slate-200 bg-white p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"
              >
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-600">
                  <Icon name={FEATURE_ICON[f.page] ?? 'sparkles'} className="h-5 w-5" />
                </span>
                <div className="mt-4 flex items-center justify-between font-semibold text-slate-900">
                  {f.title}
                  <Icon name="arrowRight" className="h-4 w-4 text-slate-300 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:text-indigo-500" />
                </div>
                <p className="mt-1 text-sm text-slate-500">{f.text}</p>
              </a>
            ))}
          </div>
        </div>
      </section>

      <footer className="relative border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-10 py-6 text-sm text-slate-500">
          <span className="font-medium text-slate-700">{landing.footer}</span>
          <div className="flex flex-wrap items-center gap-5">
            <span>{landing.builtBy(PROJECT.builder)}</span>
            <FooterLink url={PROJECT.githubUrl} icon="github" label={landing.github} />
            <FooterLink url={PROJECT.videoUrl} icon="video" label={landing.video} />
          </div>
        </div>
      </footer>
    </div>
  )
}

const FEATURE_ICON: Record<string, IconName> = {
  graph: 'graph',
  telemetry: 'radio',
  'what-if': 'flask',
  recommendation: 'bulb',
  overview: 'scale',
  results: 'chart',
}

function FooterLink({ url, icon, label }: { url: string; icon: IconName; label: string }) {
  if (!url) {
    return (
      <span className="flex items-center gap-1.5 text-slate-400" title={landing.linkPending}>
        <Icon name={icon} className="h-4 w-4" />
        {label} ({landing.linkPending})
      </span>
    )
  }
  return (
    <a href={url} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-indigo-600">
      <Icon name={icon} className="h-4 w-4" />
      {label}
    </a>
  )
}
