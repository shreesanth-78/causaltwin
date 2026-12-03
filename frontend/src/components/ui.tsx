import type { ReactNode } from 'react'

import { insights as insightsCopy, live as liveCopy } from '../content'
import { Icon } from './icons'
import type { IconName } from './icons'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-slate-200 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${className}`}>
      {children}
    </section>
  )
}

export function Eyebrow({ children, className = 'text-indigo-500' }: { children: ReactNode; className?: string }) {
  return <div className={`text-[11px] font-semibold uppercase tracking-[0.2em] ${className}`}>{children}</div>
}

export function CardHeader({
  eyebrow,
  title,
  right,
}: {
  eyebrow: string
  title: string
  right?: ReactNode
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <Eyebrow>{eyebrow}</Eyebrow>
        <h2 className="mt-1 text-[17px] font-semibold text-slate-900">{title}</h2>
      </div>
      {right && <div className="flex items-center gap-2">{right}</div>}
    </div>
  )
}

/** Data-source label: design placeholder (mock layer), live backend session, or evaluated report. */
export function SimBadge({ live = false, kind }: { live?: boolean; kind?: 'placeholder' | 'live' | 'evaluated' }) {
  const k = kind ?? (live ? 'live' : 'placeholder')
  if (k === 'evaluated') {
    return (
      <span
        title={insightsCopy.provenance.evaluatedHint}
        className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-indigo-700"
      >
        <Icon name="check" className="h-3 w-3" />
        {insightsCopy.provenance.evaluated}
      </span>
    )
  }
  if (k === 'live') {
    return (
      <span
        title={liveCopy.badgeHint}
        className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-emerald-700"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
        {liveCopy.badge}
      </span>
    )
  }
  return (
    <span
      title={insightsCopy.provenance.placeholderHint}
      className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-slate-500"
    >
      <Icon name="database" className="h-3 w-3" />
      {insightsCopy.provenance.placeholder}
      <Icon name="info" className="h-3 w-3" />
    </span>
  )
}

export function Button({
  children,
  onClick,
  icon,
  variant = 'primary',
  disabled,
  className = '',
}: {
  children: ReactNode
  onClick?: () => void
  icon?: IconName
  variant?: 'primary' | 'secondary' | 'amber'
  disabled?: boolean
  className?: string
}) {
  const styles = {
    primary: 'bg-indigo-600 text-white shadow-sm hover:bg-indigo-500',
    secondary: 'border border-slate-200 bg-white text-slate-800 shadow-sm hover:bg-slate-50',
    amber: 'bg-amber-400 text-slate-900 shadow-sm hover:bg-amber-300',
  }[variant]
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors duration-200 disabled:cursor-not-allowed disabled:opacity-40 ${styles} ${className}`}
    >
      {icon && <Icon name={icon} className="h-4 w-4" />}
      {children}
    </button>
  )
}

/** Clickable tile that opens another page. */
export function LinkTile({ href, title, text, meta }: { href: string; title: string; text: string; meta?: string }) {
  return (
    <a
      href={href}
      className="group flex flex-col rounded-xl border border-slate-200 bg-white p-4 transition-all duration-200 hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"
    >
      {meta && <span className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-indigo-500">{meta}</span>}
      <span className="flex items-center justify-between gap-2 text-sm font-semibold text-slate-900">
        {title}
        <Icon name="arrowRight" className="h-3.5 w-3.5 shrink-0 text-slate-300 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:text-indigo-500" />
      </span>
      <span className="mt-1 text-xs leading-relaxed text-slate-500">{text}</span>
    </a>
  )
}

export function Banner({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) {
  return (
    <div className="flex min-h-20 items-center gap-6 overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-600 via-blue-600 to-teal-400 px-6 py-3.5 text-white shadow-lg shadow-indigo-500/10">
      <div className="shrink-0">
        <Eyebrow className="text-white/80">{eyebrow}</Eyebrow>
        <h1 className="mt-1 text-[22px] font-bold leading-tight tracking-tight">{title}</h1>
      </div>
      <p className="ml-auto max-w-xl text-right text-[13px] leading-snug text-white/85">{subtitle}</p>
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-white/40 bg-white/10" title={subtitle}>
        <Icon name="info" className="h-4 w-4" />
      </span>
    </div>
  )
}
