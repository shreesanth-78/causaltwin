import { Icon } from '../components/icons'
import { Banner, Card, CardHeader } from '../components/ui'
import { banners, requirementsPage as copy } from '../content'

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <Card className="p-6">
      <CardHeader eyebrow={copy.eyebrow} title={title} />
      <ul className="mt-5 space-y-2.5">
        {items.map((item) => (
          <li key={item} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-sm">
            <span className="grid h-6 w-6 place-items-center rounded-full bg-emerald-100 text-emerald-600">
              <Icon name="check" className="h-3.5 w-3.5" />
            </span>
            <span className="flex-1">{item}</span>
            <Icon name="arrowRight" className="h-3.5 w-3.5 text-slate-300" />
          </li>
        ))}
      </ul>
    </Card>
  )
}

export default function Requirements() {
  return (
    <>
      <Banner {...banners.requirements} />
      <div className="grid gap-6 lg:grid-cols-2">
        <List title={copy.officialTitle} items={copy.official} />
        <List title={copy.outputsTitle} items={copy.outputs} />
      </div>
    </>
  )
}
