import { Icon } from '../components/icons'
import { Banner, Card, CardHeader, LinkTile } from '../components/ui'
import { banners, fill, methodsPage as copy } from '../content'
import { INCIDENTS } from '../mock'
import { href } from '../router'

export default function Methods() {
  return (
    <>
      <Banner {...banners.methods} />
      <div className="grid gap-6 md:grid-cols-3">
        {copy.methods.map((m) => (
          <Card key={m.tag} className="min-h-[260px] p-6">
            <div className="font-mono text-[11px] uppercase text-indigo-500">{m.tag}</div>
            <h2 className="mt-4 text-lg font-semibold">{m.title}</h2>
            <p className="mt-3 text-[15px] leading-relaxed text-slate-600">{fill(m.text, INCIDENTS)}</p>
          </Card>
        ))}
      </div>
      <Card className="p-6">
        <CardHeader eyebrow={copy.evidenceEyebrow} title={copy.evidenceTitle} />
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {copy.evidence.map((e) => (
            <LinkTile key={e.title} href={href(e.page)} title={e.title} text={e.text} />
          ))}
        </div>
      </Card>
      <div className="flex gap-4 rounded-2xl border border-orange-200 bg-orange-50/60 p-5">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-orange-100 text-orange-600">
          <Icon name="alert" />
        </span>
        <div className="flex-1">
          <div className="font-semibold">{copy.limitsTitle}</div>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            {copy.limits.map((l) => (
              <div key={l} className="rounded-lg border border-orange-200 bg-white/70 p-3 text-sm text-slate-600">
                {l}
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  )
}
