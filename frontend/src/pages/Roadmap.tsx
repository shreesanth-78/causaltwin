import { Banner, Card, CardHeader } from '../components/ui'
import { banners, roadmapPage as copy } from '../content'

const DOT = { done: 'bg-emerald-500 text-white', 'in-progress': 'bg-indigo-500 text-white', planned: 'bg-slate-200 text-slate-500' }
const PILL = {
  done: 'bg-emerald-50 text-emerald-700',
  'in-progress': 'bg-indigo-50 text-indigo-700',
  planned: 'bg-slate-100 text-slate-500',
}

export default function Roadmap() {
  return (
    <>
      <Banner {...banners.roadmap} />
      <Card className="p-6">
        <CardHeader eyebrow={copy.eyebrow} title={copy.title} />
        <ol className="mt-6 space-y-3">
          {copy.phases.map((p, i) => (
            <li key={p.name} className="flex items-center gap-5">
              <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-xs font-semibold ${DOT[p.status]}`}>{i}</span>
              <div className="flex flex-1 items-center justify-between rounded-xl border border-slate-200 px-4 py-3">
                <span className="text-sm">{p.name}</span>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${PILL[p.status]}`}>{copy.status[p.status]}</span>
              </div>
            </li>
          ))}
        </ol>
      </Card>
    </>
  )
}
