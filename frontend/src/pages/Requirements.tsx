import { Icon } from '../components/icons'
import type { IconName } from '../components/icons'
import { Banner, Card, CardHeader } from '../components/ui'
import { REQUIREMENTS } from '../config'
import type { RequirementStatus } from '../config'
import { banners, nav, requirementsPage as copy } from '../content'
import type { PageId } from '../content'
import { href } from '../router'

const STATUS: Record<RequirementStatus, { icon: IconName; badge: string; dot: string }> = {
  simulated: { icon: 'database', badge: 'border-sky-200 bg-sky-50 text-sky-700', dot: 'bg-sky-100 text-sky-600' },
  live: { icon: 'check', badge: 'border-emerald-200 bg-emerald-50 text-emerald-700', dot: 'bg-emerald-100 text-emerald-600' },
  planned: { icon: 'map', badge: 'border-slate-200 bg-slate-100 text-slate-500', dot: 'bg-slate-100 text-slate-400' },
}

const PAGE_LABEL = Object.fromEntries(nav.flatMap((g) => g.items.map((i) => [i.id, i.label]))) as Record<PageId, string>

function List({ title, rows }: { title: string; rows: { id: string; page: PageId; status: RequirementStatus }[] }) {
  return (
    <Card className="p-6">
      <CardHeader eyebrow={copy.eyebrow} title={title} />
      <ul className="mt-5 space-y-2.5">
        {rows.map((row) => {
          const s = STATUS[row.status]
          return (
            <li key={row.id}>
              <a
                href={href(row.page)}
                title={copy.open(PAGE_LABEL[row.page])}
                className="group flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-4 text-sm transition-all duration-200 hover:border-indigo-200 hover:bg-white hover:shadow-sm"
              >
                <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-full ${s.dot}`}>
                  <Icon name={s.icon} className="h-3.5 w-3.5" />
                </span>
                <span className="flex-1 text-slate-800">{copy.labels[row.id]}</span>
                <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${s.badge}`}>{copy.status[row.status]}</span>
                <span className="hidden w-32 text-right text-[11px] text-slate-400 group-hover:text-indigo-600 md:block">
                  {PAGE_LABEL[row.page]}
                </span>
                <Icon name="arrowRight" className="h-3.5 w-3.5 text-slate-300 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:text-indigo-500" />
              </a>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

export default function Requirements() {
  const all = [...REQUIREMENTS.official, ...REQUIREMENTS.outputs]
  const statuses = Object.keys(STATUS) as RequirementStatus[]
  return (
    <>
      <Banner {...banners.requirements} />
      <div className="grid gap-4 md:grid-cols-3" aria-label={copy.summaryTitle}>
        {statuses.map((s) => (
          <Card key={s} className="flex items-center gap-4 p-4">
            <span className={`grid h-10 w-10 place-items-center rounded-xl ${STATUS[s].dot}`}>
              <Icon name={STATUS[s].icon} className="h-5 w-5" />
            </span>
            <div>
              <div className="text-2xl font-semibold tabular-nums text-slate-900">
                {all.filter((r) => r.status === s).length}
                <span className="text-sm font-normal text-slate-400"> / {all.length}</span>
              </div>
              <div className="text-xs text-slate-500">{copy.status[s]}</div>
            </div>
          </Card>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <List title={copy.officialTitle} rows={REQUIREMENTS.official} />
        <List title={copy.outputsTitle} rows={REQUIREMENTS.outputs} />
      </div>
      <p className="text-xs text-slate-400">{copy.legend}</p>
    </>
  )
}
