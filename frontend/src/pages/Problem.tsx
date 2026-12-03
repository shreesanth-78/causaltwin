import { useState } from 'react'

import { Banner, Card, CardHeader, Eyebrow } from '../components/ui'
import { banners, problem } from '../content'

type Mode = 'observe' | 'intervene'

function Diagram({ mode }: { mode: Mode }) {
  return (
    <svg viewBox="0 0 600 240" className="h-64 w-full">
      <defs>
        <marker id="arrow-p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="#6366f1" />
        </marker>
      </defs>
      <path d="M150 120 C220 110 230 70 290 70" fill="none" stroke="#6366f1" strokeWidth={2} markerEnd="url(#arrow-p)" />
      <path d="M150 128 C220 140 230 180 290 180" fill="none" stroke="#10b981" strokeWidth={2} markerEnd="url(#arrow-p)" />
      <rect x="50" y="98" width="100" height="56" rx="10" fill="#ede9fe" />
      <text x="100" y="131" textAnchor="middle" className="fill-violet-700 text-sm font-semibold">
        {problem.nodes.traffic}
      </text>
      <rect x="470" y="40" width="100" height="56" rx="10" fill="#fef3c7" />
      <text x="520" y="73" textAnchor="middle" className="fill-orange-600 text-sm font-semibold">
        {problem.nodes.cpu}
      </text>
      <rect x="470" y="150" width="100" height="56" rx="10" fill="#ffe4e6" />
      <text x="520" y="183" textAnchor="middle" className="fill-rose-600 text-sm font-semibold">
        {problem.nodes.outage}
      </text>
      {mode === 'intervene' && <text x="300" y="30">do(CPU)</text>}
    </svg>
  )
}

export default function Problem() {
  const [mode, setMode] = useState<Mode>('observe')
  const b = banners.problem
  return (
    <>
      <Banner {...b} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <Eyebrow className="text-orange-500">{problem.eyebrow}</Eyebrow>
          <h2 className="mt-3 text-3xl font-semibold leading-tight">{problem.title}</h2>
          <p className="mt-4 text-slate-600">{problem.text}</p>
          <div className="mt-6 space-y-3">
            <div className="rounded-xl border border-orange-200 bg-orange-50 p-4">
              <Eyebrow className="text-orange-500">{problem.observeTag}</Eyebrow>
              <p className="mt-1 font-medium">{problem.observeQuote}</p>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
              <Eyebrow className="text-emerald-600">{problem.interveneTag}</Eyebrow>
              <p className="mt-1 font-medium">{problem.interveneQuote}</p>
            </div>
          </div>
        </Card>
        <Card className="p-6">
          <CardHeader
            eyebrow={problem.diagramEyebrow}
            title={problem.diagramTitle}
            right={
              <div className="flex rounded-lg bg-slate-100 p-1 text-xs">
                {(['observe', 'intervene'] as Mode[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMode(m)}
                    className={`rounded-md px-3 py-1.5 transition-colors duration-200 ${mode === m ? 'bg-white font-medium text-indigo-700 shadow-sm' : 'text-slate-500'}`}
                  >
                    {problem.modes[m]}
                  </button>
                ))}
              </div>
            }
          />
          <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50">
            <Diagram mode={mode} />
          </div>
          <p className="mt-4 rounded-xl border border-orange-200 bg-orange-50 p-4 text-sm text-orange-800">
            {mode === 'observe' ? problem.observeNote : problem.interveneNote}
          </p>
        </Card>
      </div>
    </>
  )
}
