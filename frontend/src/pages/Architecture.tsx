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

export default function Architecture() {
  return (
    <>
      <Banner {...banners.architecture} />
      <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
        <Card className="p-6">
          <CardHeader eyebrow={copy.eyebrow} title={copy.title} />
          <div className="mx-auto mt-6 max-w-2xl">
            {copy.layers.map((layer, i) => (
              <Fragment key={layer.title}>
                {i > 0 && <div className="mx-auto h-8 w-px bg-slate-300" />}
                <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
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
          <span className="grid h-10 w-10 place-items-center rounded-lg bg-amber-100 text-amber-600">
            <Icon name="lock" />
          </span>
          <div className="mt-5 font-semibold">{copy.boundaryTitle}</div>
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
