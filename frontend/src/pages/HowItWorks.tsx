import { useState } from 'react'

import { Icon } from '../components/icons'
import { Banner } from '../components/ui'
import { banners, how } from '../content'

export default function HowItWorks() {
  const [open, setOpen] = useState(0)
  return (
    <>
      <Banner {...banners.how} />
      <div className="relative grid gap-4 md:grid-cols-4 xl:grid-cols-7">
        <div className="absolute left-0 right-0 top-16 hidden h-px bg-slate-200 xl:block" />
        {how.stages.map((s, i) => {
          const isOpen = open === i
          return (
            <button
              key={s.title}
              type="button"
              onClick={() => setOpen(isOpen ? -1 : i)}
              aria-expanded={isOpen}
              className={`relative rounded-2xl border bg-white p-4 text-left transition-all duration-300 ease-out ${
                isOpen ? 'border-indigo-300 shadow-md shadow-indigo-100' : 'border-slate-200 hover:border-slate-300'
              }`}
            >
              <span className="absolute -top-1.5 left-1/2 h-3 w-3 -translate-x-1/2 rounded-full bg-indigo-500 ring-4 ring-slate-50" />
              <div className="font-mono text-[11px] text-indigo-500">{String(i + 1).padStart(2, '0')}</div>
              <div className="mt-6 font-semibold text-slate-900">{s.title}</div>
              <p className="mt-2 text-xs leading-relaxed text-slate-500">{s.text}</p>
              <Icon name={isOpen ? 'chevronUp' : 'chevronDown'} className="mt-3 h-4 w-4 text-slate-400" />
              <div className={`grid transition-all duration-300 ease-out ${isOpen ? 'mt-3 grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`}>
                <div className="overflow-hidden">
                  <div className="border-t border-slate-100 pt-3 font-mono text-[11px] leading-relaxed text-indigo-600">{s.code}</div>
                  <p className="mt-2 text-xs text-slate-500">{s.detail}</p>
                </div>
              </div>
            </button>
          )
        })}
      </div>
    </>
  )
}
