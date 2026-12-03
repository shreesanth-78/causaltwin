import type { ReactNode } from 'react'

import { shell } from '../content'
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

export function SimBadge() {
  return (
    <span
      title={shell.simulatedHint}
      className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-slate-500"
    >
      <Icon name="database" className="h-3 w-3" />
      {shell.simulated}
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

export function Banner({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) {
  return (
    <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-600 via-blue-600 to-teal-400 px-6 py-7 text-white shadow-lg shadow-indigo-500/10">
      <Eyebrow className="text-white/85">{eyebrow}</Eyebrow>
      <h1 className="mt-2 text-[26px] font-bold tracking-tight">{title}</h1>
      <p className="mt-2 text-sm text-white/85">{subtitle}</p>
      <span className="absolute right-5 top-5 grid h-9 w-9 place-items-center rounded-full border border-white/40 bg-white/10">
        <Icon name="info" className="h-4 w-4" />
      </span>
    </div>
  )
}
