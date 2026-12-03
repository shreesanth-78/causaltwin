import { useState } from 'react'
import type { ReactNode } from 'react'

import { HOSTED_API, USE_MOCK } from '../config'
import { brand, nav, shell } from '../content'
import type { PageId } from '../content'
import { useApiHealth } from '../hooks'
import LiveChip from '../live/LiveChip'
import { href, navigate } from '../router'
import { Icon } from './icons'
import type { IconName } from './icons'

const NAV_ICONS: Record<PageId, IconName> = {
  overview: 'home',
  problem: 'book',
  how: 'layers',
  graph: 'graph',
  telemetry: 'radio',
  'what-if': 'flask',
  recommendation: 'bulb',
  results: 'chart',
  requirements: 'clipboard',
  architecture: 'boxes',
  methods: 'map',
  roadmap: 'sparkles',
}

export function Logo({ size = 'h-10 w-10' }: { size?: string }) {
  return (
    <span className={`grid ${size} place-items-center rounded-xl bg-gradient-to-br from-indigo-500 to-sky-400 text-white shadow-md shadow-indigo-500/30`}>
      <Icon name="pulse" className="h-5 w-5" />
    </span>
  )
}

function Sidebar({ active, onGuide }: { active: PageId; onGuide: () => void }) {
  return (
    <aside className="fixed inset-y-0 left-0 z-20 flex w-64 flex-col border-r border-slate-200 bg-white">
      <a href={href('landing')} className="flex items-center gap-3 border-b border-slate-100 px-5 py-5">
        <Logo />
        <div>
          <div className="text-[15px] font-semibold text-slate-900">
            {brand.first}
            <span className="text-indigo-600">{brand.second}</span>
          </div>
          <div className="text-[10px] uppercase tracking-[0.2em] text-slate-400">{brand.cluster}</div>
        </div>
      </a>
      <nav className="flex-1 overflow-y-auto px-3 py-4">
        {nav.map((group) => (
          <div key={group.group} className="mb-5">
            <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400">{group.group}</div>
            {group.items.map((item) => {
              const isActive = item.id === active
              return (
                <a
                  key={item.id}
                  href={href(item.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`relative mb-0.5 flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] outline-none transition-colors duration-200 focus-visible:ring-2 focus-visible:ring-indigo-300 ${
                    isActive ? 'bg-indigo-50 font-medium text-indigo-700' : 'text-slate-600 hover:text-indigo-600'
                  }`}
                >
                  {isActive && <span className="absolute -left-3 top-1.5 bottom-1.5 w-1 rounded-r bg-indigo-600" />}
                  <Icon name={NAV_ICONS[item.id]} className="h-4 w-4" />
                  {item.label}
                </a>
              )
            })}
          </div>
        ))}
      </nav>
      <div className="m-3 rounded-xl border border-indigo-100 bg-indigo-50/60 p-3 text-xs">
        <div className="flex items-center gap-2 font-medium text-slate-800">
          <Icon name="sparkles" className="h-3.5 w-3.5 text-indigo-500" />
          {shell.walkthroughTitle}
        </div>
        <button type="button" onClick={onGuide} className="mt-1.5 flex items-center gap-2 text-indigo-600 hover:underline">
          <Icon name="play" className="h-3 w-3" />
          {shell.walkthroughAction}
        </button>
      </div>
    </aside>
  )
}

const HEALTH_DOT = { ok: 'bg-emerald-500', checking: 'bg-slate-300 animate-pulse', down: 'bg-rose-500' }
const HEALTH_TEXT = { ok: 'text-slate-600', checking: 'text-slate-400', down: 'text-rose-600' }

function Header({ onGuide }: { onGuide: () => void }) {
  const { status: health } = useApiHealth()
  // A hosted API (e.g. a free Space) sleeps when idle: 'down' then means 'waking up'.
  const waking = HOSTED_API && health === 'down'
  return (
    <header className="sticky top-0 z-10 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-8 backdrop-blur">
      <span role="status" className={`flex items-center gap-2 text-xs transition-colors duration-300 ${waking ? 'text-amber-700' : HEALTH_TEXT[health]}`}>
        <span className={`h-2 w-2 rounded-full transition-colors duration-300 ${waking ? 'animate-pulse bg-amber-400' : HEALTH_DOT[health]}`} />
        {waking ? shell.api.waking : shell.api[health]}
      </span>
      <div className="flex items-center gap-3">
        {!USE_MOCK && <LiveChip />}
        {USE_MOCK && (
          <span
            title={shell.mockHint}
            className="rounded-md border border-sky-200 bg-sky-50 px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-sky-700"
          >
            {shell.mockBadge}
          </span>
        )}
        <button
          type="button"
          onClick={onGuide}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 shadow-sm transition-colors duration-200 hover:bg-slate-50"
        >
          <Icon name="play" className="h-3.5 w-3.5" />
          {shell.guidedDemo}
        </button>
      </div>
    </header>
  )
}

function HelpButton() {
  const [open, setOpen] = useState(false)
  return (
    <div className="fixed bottom-5 right-5 z-30">
      {open && (
        <div className="mb-2 w-72 rounded-xl border border-slate-200 bg-white p-4 text-xs leading-relaxed text-slate-600 shadow-lg">
          {shell.helpText}
        </div>
      )}
      <button
        type="button"
        aria-label={shell.help}
        onClick={() => setOpen((o) => !o)}
        className="ml-auto grid h-9 w-9 place-items-center rounded-full border border-slate-200 bg-white text-slate-600 shadow-md transition-colors duration-200 hover:bg-slate-50"
      >
        <Icon name="help" className="h-4 w-4" />
      </button>
    </div>
  )
}

/** Guided demo: walks through the nav pages in order. */
const GUIDE: PageId[] = nav.flatMap((g) => g.items.map((i) => i.id))

function GuideBar({ active, onExit }: { active: PageId; onExit: () => void }) {
  const i = GUIDE.indexOf(active)
  const next = GUIDE[i + 1]
  return (
    <div className="fixed bottom-5 left-1/2 z-30 flex -translate-x-1/2 items-center gap-3 rounded-full border border-indigo-200 bg-white px-4 py-2 text-xs shadow-lg">
      <span className="font-medium text-slate-700">{shell.guideStep(i + 1, GUIDE.length)}</span>
      {next && (
        <button type="button" onClick={() => navigate(next)} className="rounded-full bg-indigo-600 px-3 py-1 font-semibold text-white hover:bg-indigo-500">
          {shell.guideNext}
        </button>
      )}
      <button type="button" onClick={onExit} className="text-slate-500 hover:text-slate-800">
        {shell.guideExit}
      </button>
    </div>
  )
}

export default function Shell({ active, children }: { active: PageId; children: ReactNode }) {
  const [guiding, setGuiding] = useState(false)
  const startGuide = () => {
    setGuiding(true)
    navigate(GUIDE[0])
  }
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <div className="fixed inset-x-0 top-0 z-40 h-1 bg-gradient-to-r from-indigo-500 via-sky-400 to-teal-400" />
      <Sidebar active={active} onGuide={startGuide} />
      <div className="pl-64">
        <Header onGuide={startGuide} />
        <main className="space-y-5 px-8 py-6">{children}</main>
      </div>
      {guiding && <GuideBar active={active} onExit={() => setGuiding(false)} />}
      <HelpButton />
    </div>
  )
}
