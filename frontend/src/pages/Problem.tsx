import { useEffect, useRef, useState } from 'react'

import { Icon } from '../components/icons'
import { Banner, Card, CardHeader, Eyebrow, LinkTile } from '../components/ui'
import { banners, problem } from '../content'
import { usePrefersReducedMotion } from '../hooks'
import { href } from '../router'

type Mode = 'observe' | 'intervene'

/** Node boxes in SVG units; edges start and end exactly on these borders. */
const W = 132
const H = 64
const BOX = {
  traffic: { x: 40, y: 108 },
  cpu: { x: 448, y: 34 },
  outage: { x: 448, y: 182 },
}
const right = (b: { x: number; y: number }, dy = 0) => ({ x: b.x + W, y: b.y + H / 2 + dy })
const left = (b: { x: number; y: number }) => ({ x: b.x, y: b.y + H / 2 })
const curve = (a: { x: number; y: number }, b: { x: number; y: number }) => {
  const mx = (a.x + b.x) / 2
  return `M${a.x} ${a.y} C${mx} ${a.y}, ${mx} ${b.y}, ${b.x} ${b.y}`
}
const TO_CPU = curve(right(BOX.traffic, -10), left(BOX.cpu))
const TO_OUTAGE = curve(right(BOX.traffic, 10), left(BOX.outage))
const PULSE_MS = 550
const GAP_MS = 850

const NODE_TONE = {
  traffic: { fill: '#ede9fe', stroke: '#c4b5fd', text: '#6d28d9', bar: '#8b5cf6' },
  cpu: { fill: '#fef3c7', stroke: '#fcd34d', text: '#c2410c', bar: '#f59e0b' },
  outage: { fill: '#ffe4e6', stroke: '#fda4af', text: '#e11d48', bar: '#e11d48' },
}

function NodeBox({ id, label, level, sub }: { id: keyof typeof BOX; label: string; level: 'moving' | 'forced' | 'high' | null; sub?: string }) {
  const b = BOX[id]
  const t = NODE_TONE[id]
  const barClass = level === 'moving' ? 'ct-level-move' : level === 'high' ? 'ct-level-high' : ''
  const scale = level === 'forced' ? 0.15 : level === 'high' ? 0.9 : 0.6
  return (
    <g>
      <rect x={b.x} y={b.y} width={W} height={H} rx={12} fill={t.fill} stroke={t.stroke} strokeWidth={1.5} />
      <text x={b.x + W / 2} y={level ? b.y + 26 : b.y + H / 2 + 5} textAnchor="middle" fontSize={15} fontWeight={600} fill={t.text}>
        {label}
      </text>
      {level && (
        <>
          <rect x={b.x + 16} y={b.y + 38} width={W - 32} height={6} rx={3} fill="#ffffff" opacity={0.8} />
          <rect
            x={b.x + 16}
            y={b.y + 38}
            width={W - 32}
            height={6}
            rx={3}
            fill={t.bar}
            className={barClass}
            style={{ transformBox: 'fill-box', transformOrigin: 'left center', transform: barClass ? undefined : `scaleX(${scale})` }}
          />
          {sub && (
            <text x={b.x + W / 2} y={b.y + 58} textAnchor="middle" fontSize={9} fill="#64748b">
              {sub}
            </text>
          )}
        </>
      )}
    </g>
  )
}

/** Dots that travel each path in PULSE_MS, then rest for GAP_MS (all paths in step). */
function Pulses({ paths }: { paths: { d: string; color: string }[] }) {
  const tracks = useRef<(SVGPathElement | null)[]>([])
  const dots = useRef<(SVGCircleElement | null)[]>([])
  useEffect(() => {
    let raf = 0
    const start = performance.now()
    const tick = (now: number) => {
      const k = ((now - start) % (PULSE_MS + GAP_MS)) / PULSE_MS
      tracks.current.forEach((track, i) => {
        const dot = dots.current[i]
        if (!track || !dot) return
        if (k > 1) {
          dot.setAttribute('opacity', '0')
          return
        }
        const pt = track.getPointAtLength(track.getTotalLength() * k)
        dot.setAttribute('cx', String(pt.x))
        dot.setAttribute('cy', String(pt.y))
        dot.setAttribute('opacity', String(Math.min(1, k * 8, (1 - k) * 8)))
      })
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [paths])
  return (
    <g>
      {paths.map((p, i) => (
        <g key={p.d}>
          <path
            ref={(el) => {
              tracks.current[i] = el
            }}
            d={p.d}
            fill="none"
            stroke="none"
          />
          <circle
            ref={(el) => {
              dots.current[i] = el
            }}
            r={5.5}
            fill={p.color}
            opacity={0}
          />
        </g>
      ))}
    </g>
  )
}

const OBSERVE_PULSES = [
  { d: TO_CPU, color: '#6366f1' },
  { d: TO_OUTAGE, color: '#10b981' },
]
const INTERVENE_PULSES = [{ d: TO_OUTAGE, color: '#10b981' }]

function Diagram({ mode }: { mode: Mode }) {
  const reduced = usePrefersReducedMotion()
  const intervene = mode === 'intervene'
  const cutX = (right(BOX.traffic).x + BOX.cpu.x) / 2
  return (
    <svg viewBox="0 0 620 280" className="h-[280px] w-full" role="img" aria-label={problem.diagramTitle}>
      <defs>
        {(['violet', 'emerald', 'slate'] as const).map((c) => (
          <marker key={c} id={`tip-${c}`} viewBox="0 0 10 10" refX={10} refY={5} markerWidth={10} markerHeight={10} markerUnits="userSpaceOnUse" orient="auto">
            <path d="M0 0 L10 5 L0 10 z" fill={{ violet: '#6366f1', emerald: '#10b981', slate: '#94a3b8' }[c]} />
          </marker>
        ))}
        <clipPath id="cut-gap">
          <rect x={0} y={0} width={cutX - 14} height={280} />
          <rect x={cutX + 14} y={0} width={620} height={280} />
        </clipPath>
      </defs>

      {/* Traffic -> CPU: intact when observing, cut by do(CPU) when intervening. */}
      <path
        d={TO_CPU}
        fill="none"
        stroke={intervene ? '#94a3b8' : '#6366f1'}
        strokeWidth={2.4}
        strokeDasharray={intervene ? '6 5' : undefined}
        clipPath={intervene ? 'url(#cut-gap)' : undefined}
        markerEnd={intervene ? 'url(#tip-slate)' : 'url(#tip-violet)'}
        className="transition-[stroke] duration-300"
      />
      <path d={TO_OUTAGE} fill="none" stroke="#10b981" strokeWidth={2.4} markerEnd="url(#tip-emerald)" />

      {intervene && (
        <g>
          <rect x={cutX - 34} y={44} width={68} height={22} rx={11} fill="#0f172a" />
          <text x={cutX} y={59} textAnchor="middle" fontSize={11} fontWeight={600} fill="#ffffff">
            {problem.cut}
          </text>
          <path d={`M${cutX - 8} 86 l16 16 M${cutX + 8} 86 l-16 16`} stroke="#e11d48" strokeWidth={2.4} strokeLinecap="round" />
        </g>
      )}

      {!reduced && <Pulses key={mode} paths={intervene ? INTERVENE_PULSES : OBSERVE_PULSES} />}

      <NodeBox id="traffic" label={problem.nodes.traffic} level={null} />
      <NodeBox id="cpu" label={problem.nodes.cpu} level={intervene ? 'forced' : 'moving'} sub={intervene ? problem.levels.forced : problem.levels.moving} />
      <NodeBox id="outage" label={problem.nodes.outage} level={intervene ? 'high' : 'moving'} sub={intervene ? problem.levels.high : problem.levels.moving} />
    </svg>
  )
}

export default function Problem() {
  const [mode, setMode] = useState<Mode>('observe')
  return (
    <>
      <Banner {...banners.problem} />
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
          <div className="mt-6 border-t border-slate-100 pt-5">
            <div className="text-sm font-semibold text-slate-900">{problem.trapTitle}</div>
            <ul className="mt-3 space-y-2.5">
              {problem.trap.map((t) => (
                <li key={t} className="flex gap-3 text-sm leading-relaxed text-slate-600">
                  <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-rose-50 text-rose-500">
                    <Icon name="alert" className="h-3.5 w-3.5" />
                  </span>
                  {t}
                </li>
              ))}
            </ul>
          </div>
        </Card>
        <Card className="flex flex-col p-6">
          <CardHeader
            eyebrow={problem.diagramEyebrow}
            title={problem.diagramTitle}
            right={
              <div className="flex rounded-lg bg-slate-100 p-1 text-xs" role="tablist">
                {(['observe', 'intervene'] as Mode[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    role="tab"
                    aria-selected={mode === m}
                    onClick={() => setMode(m)}
                    className={`rounded-md px-3 py-1.5 transition-all duration-200 ${mode === m ? 'bg-white font-medium text-indigo-700 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}
                  >
                    {problem.modes[m]}
                  </button>
                ))}
              </div>
            }
          />
          <div className="mt-5 flex-1 rounded-xl border border-slate-200 bg-slate-50 p-2">
            <Diagram mode={mode} />
          </div>
          <p
            key={mode}
            className={`mt-4 rounded-xl border p-4 text-sm transition-colors duration-300 ${mode === 'observe' ? 'border-orange-200 bg-orange-50 text-orange-800' : 'border-rose-200 bg-rose-50 text-rose-800'}`}
          >
            {mode === 'observe' ? problem.observeNote : problem.interveneNote}
          </p>
        </Card>
      </div>
      <Card className="p-5">
        <Eyebrow>{problem.nextEyebrow}</Eyebrow>
        <div className="mt-3 grid gap-3 md:grid-cols-3">
          {problem.next.map((n) => (
            <LinkTile key={n.title} href={href(n.page)} title={n.title} text={n.text} />
          ))}
        </div>
      </Card>
    </>
  )
}
