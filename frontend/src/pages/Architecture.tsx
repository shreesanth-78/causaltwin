import { Fragment } from 'react'

import { Icon } from '../components/icons'
import type { IconName } from '../components/icons'
import { Banner, Card, CardHeader } from '../components/ui'
import { architecturePage as copy, banners } from '../content'

const LAYER_STYLE: { icon: IconName; tint: string }[] = [
  { icon: 'code', tint: 'bg-indigo-50 text-indigo-600' },
  { icon: 'server', tint: 'bg-sky-50 text-sky-600' },
  { icon: 'brain', tint: 'bg-violet-50 text-violet-600' },
  { icon: 'gauge', tint: 'bg-emerald-50 text-emerald-600' },
  { icon: 'database', tint: 'bg-orange-50 text-orange-500' },
]

/** Arrow between two layers: request down, response up, each with a moving packet. */
function Link({ label, index }: { label: string; index: number }) {
  const delay = `${index * 140}ms`
  return (
    <div className="relative mx-auto flex h-16 w-full max-w-2xl items-center justify-center">
      <svg viewBox="0 0 40 64" className="h-16 w-10 overflow-visible" aria-hidden="true">
        <defs>
          <marker id={`arch-down-${index}`} viewBox="0 0 10 10" refX={10} refY={5} markerWidth={8} markerHeight={8} orient="auto">
            <path d="M0 0 L10 5 L0 10 z" fill="#6366f1" />
          </marker>
          <marker id={`arch-up-${index}`} viewBox="0 0 10 10" refX={10} refY={5} markerWidth={8} markerHeight={8} orient="auto">
            <path d="M0 0 L10 5 L0 10 z" fill="#14b8a6" />
          </marker>
        </defs>
        <line x1={14} y1={2} x2={14} y2={62} stroke="#6366f1" strokeWidth={1.8} markerEnd={`url(#arch-down-${index})`} />
        <line x1={26} y1={62} x2={26} y2={2} stroke="#14b8a6" strokeWidth={1.8} markerEnd={`url(#arch-up-${index})`} />
        <circle cx={14} cy={4} r={3.5} fill="#6366f1" className="ct-packet-down" style={{ animationDelay: delay }} />
        <circle cx={26} cy={60} r={3.5} fill="#14b8a6" className="ct-packet-up" style={{ animationDelay: delay }} />
      </svg>
      <span className="absolute left-1/2 ml-8 rounded-full border border-slate-200 bg-white px-2.5 py-0.5 font-mono text-[11px] text-slate-600 shadow-sm">
        {label}
      </span>
    </div>
  )
}

export default function Architecture() {
  return (
    <>
      <Banner {...banners.architecture} />
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_300px]">
        <Card className="p-6">
          <CardHeader eyebrow={copy.eyebrow} title={copy.title} right={<span className="text-xs text-slate-400">{copy.linkHint}</span>} />
          <div className="mx-auto mt-6 max-w-2xl">
            {copy.layers.map((layer, i) => (
              <Fragment key={layer.title}>
                {i > 0 && <Link label={copy.links[i - 1]} index={i - 1} />}
                <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition-shadow duration-200 hover:shadow-md">
                  <span className={`grid h-10 w-10 place-items-center rounded-lg ${LAYER_STYLE[i].tint}`}>
                    <Icon name={LAYER_STYLE[i].icon} />
                  </span>
                  <div>
                    <div className="text-sm font-semibold">{layer.title}</div>
                    <div className="text-xs text-slate-500">{layer.text}</div>
                  </div>
                </div>
              </Fragment>
            ))}
          </div>
        </Card>
        <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-5">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-lg bg-amber-100 text-amber-600">
              <Icon name="lock" />
            </span>
            <div className="font-semibold">{copy.boundaryTitle}</div>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-slate-600">
            {copy.boundaryText[0]}
            <strong className="text-slate-900">{copy.boundaryText[1]}</strong>
            {copy.boundaryText[2]}
          </p>
        </div>
      </div>
    </>
  )
}
