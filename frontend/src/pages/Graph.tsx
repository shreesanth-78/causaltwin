import { Background, Controls, Handle, MarkerType, Position, ReactFlow, useNodesInitialized, useReactFlow } from '@xyflow/react'
import type { Edge, Node, NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'

import { Icon } from '../components/icons'
import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, graphPage as copy, nodeLabels } from '../content'
import { EDGES, NODES, stabilityTier } from '../mock/graph'
import type { MockEdge, NodeRole, Truth } from '../mock/graph'

/** Layered layout: confounder top-left, deploy window bottom-left, the causal chain between. */
const COL = 250
const POS: Record<string, { x: number; y: number }> = {
  traffic: { x: 0, y: 0 },
  cpu: { x: 2 * COL, y: 0 },
  deploy: { x: 0, y: 300 },
  cache: { x: COL, y: 150 },
  db_pool: { x: 2 * COL, y: 150 },
  queue: { x: 3 * COL, y: 150 },
  p99: { x: 4 * COL, y: 150 },
  retry: { x: 5 * COL, y: 150 },
  outage: { x: 6 * COL, y: 150 },
}

const TIER_STYLE = {
  high: { strokeWidth: 3.2, strokeDasharray: undefined as string | undefined },
  medium: { strokeWidth: 2, strokeDasharray: undefined as string | undefined },
  low: { strokeWidth: 1.2, strokeDasharray: '6 5' },
}
const TRUTH_COLOR: Record<Truth, string> = { correct: '#059669', spurious: '#e11d48', unstable: '#d97706' }
const BASE_COLOR = '#4f46e5'

const NODE_STYLE: Record<NodeRole, string> = {
  event: 'border-violet-200 bg-violet-50 text-violet-700',
  metric: 'border-slate-200 bg-white text-slate-800',
  outcome: 'border-rose-200 bg-rose-50 text-rose-600',
}

type CausalNodeData = { label: string; role: NodeRole; confounder?: boolean; highlight?: boolean }

function CausalNode({ data }: NodeProps<Node<CausalNodeData>>) {
  return (
    <div
      className={`relative w-[150px] rounded-xl border px-3 py-2.5 text-center text-xs font-medium shadow-sm transition-shadow duration-300 ${NODE_STYLE[data.role]} ${data.highlight ? 'shadow-md ring-2 ring-amber-300' : ''}`}
    >
      {data.confounder && (
        <span className="absolute -top-2.5 left-1/2 -translate-x-1/2 rounded-full bg-violet-600 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-white">
          {copy.confounder}
        </span>
      )}
      <Handle type="target" position={Position.Left} className="!h-1.5 !w-1.5 !border-0 !bg-slate-300" />
      {data.label}
      <Handle type="source" position={Position.Right} className="!h-1.5 !w-1.5 !border-0 !bg-slate-300" />
    </div>
  )
}

const NODE_TYPES = { causal: CausalNode }

/** Re-fits the view when the nodes are measured or the container resizes. */
function AutoFit({ container }: { container: RefObject<HTMLDivElement | null> }) {
  const { fitView } = useReactFlow()
  const ready = useNodesInitialized()
  useEffect(() => {
    if (ready) void fitView({ padding: 0.12 })
  }, [ready, fitView])
  useEffect(() => {
    const el = container.current
    if (!el) return
    const observer = new ResizeObserver(() => void fitView({ padding: 0.12 }))
    observer.observe(el)
    return () => observer.disconnect()
  }, [container, fitView])
  return null
}

function LineSample({ tier, color = BASE_COLOR }: { tier: keyof typeof TIER_STYLE; color?: string }) {
  const s = TIER_STYLE[tier]
  return (
    <svg viewBox="0 0 40 8" className="h-2 w-10">
      <line x1="0" y1="4" x2="40" y2="4" stroke={color} strokeWidth={s.strokeWidth} strokeDasharray={s.strokeDasharray} />
    </svg>
  )
}

type Injection = 'confounder' | 'regime' | 'deploy'
const INJECTED_SOURCES: Record<Injection, string[]> = {
  confounder: ['traffic'],
  deploy: ['deploy'],
  regime: NODES.map((n) => n.id),
}

function edgeFor(e: MockEdge, overlay: boolean, highlight: boolean): Edge {
  const tier = TIER_STYLE[stabilityTier(e.stability)]
  const color = overlay ? TRUTH_COLOR[e.truth] : highlight ? '#d97706' : BASE_COLOR
  return {
    id: `${e.source}-${e.target}`,
    source: e.source,
    target: e.target,
    type: 'smoothstep',
    animated: highlight,
    label: copy.edgeLabel(e.lagSeconds, e.stability),
    labelStyle: { fontSize: 10, fill: '#334155', fontWeight: 500 },
    labelBgStyle: { fill: '#ffffff' },
    labelBgPadding: [4, 2],
    labelBgBorderRadius: 4,
    markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
    style: { stroke: color, strokeWidth: tier.strokeWidth, strokeDasharray: highlight ? undefined : tier.strokeDasharray },
  }
}

export default function Graph() {
  const [overlay, setOverlay] = useState(false)
  const [injected, setInjected] = useState<Injection | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const sources = injected ? INJECTED_SOURCES[injected] : []

  const nodes: Node<CausalNodeData>[] = NODES.map((n) => ({
    id: n.id,
    type: 'causal',
    position: POS[n.id],
    data: { label: nodeLabels[n.id], role: n.role, confounder: n.confounder, highlight: injected !== 'regime' && sources.includes(n.id) },
    draggable: false,
  }))
  const edges = EDGES.map((e) => edgeFor(e, overlay, sources.includes(e.source)))

  const inject = (kind: Injection) => {
    setInjected(kind)
    window.setTimeout(() => setInjected((cur) => (cur === kind ? null : cur)), 4000)
  }

  return (
    <>
      <Banner {...banners.graph} />
      <Card className="p-6">
        <CardHeader
          eyebrow={copy.eyebrow}
          title={copy.title}
          right={
            <>
              <SimBadge />
              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600">
                <input type="checkbox" checked={overlay} onChange={(e) => setOverlay(e.target.checked)} className="accent-indigo-600" />
                {copy.overlay}
              </label>
            </>
          }
        />
        <div ref={box} className="mt-5 h-[480px] overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            fitView
            fitViewOptions={{ padding: 0.12 }}
            nodesConnectable={false}
            minZoom={0.4}
            maxZoom={1.8}
          >
            <Background gap={22} color="#cbd5e1" />
            <Controls showInteractive={false} position="top-right" />
            <AutoFit container={box} />
          </ReactFlow>
        </div>
        <div className="mt-4 grid gap-4 text-xs text-slate-600 lg:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <div className="mb-2 font-semibold text-slate-800">{copy.legendTitle}</div>
            <ul className="space-y-1.5">
              {(['high', 'medium', 'low'] as const).map((t) => (
                <li key={t} className="flex items-center gap-3">
                  <LineSample tier={t} />
                  {copy.styles[t]}
                </li>
              ))}
            </ul>
            <p className="mt-2 text-slate-400">{copy.labelHint}</p>
          </div>
          <div>
            <span className="rounded-full bg-violet-600 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-white">{copy.confounder}</span>
            <p className="mt-2 leading-relaxed">{copy.confounderHint}</p>
          </div>
          <div className={`transition-opacity duration-300 ${overlay ? 'opacity-100' : 'opacity-40'}`}>
            <div className="mb-2 font-semibold text-slate-800">{copy.truthTitle}</div>
            <ul className="space-y-1.5">
              {(Object.keys(TRUTH_COLOR) as Truth[]).map((t) => (
                <li key={t} className="flex items-center gap-3">
                  <LineSample tier="medium" color={TRUTH_COLOR[t]} />
                  {copy.legend[t]}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Card>
      <Card className="flex flex-wrap items-center justify-between gap-4 bg-gradient-to-r from-indigo-50/60 to-white p-5">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-indigo-100 text-indigo-600">
            <Icon name="flask" />
          </span>
          <div>
            <div className="font-semibold">{copy.injectTitle}</div>
            <p className="text-xs text-slate-500" aria-live="polite">
              {injected ? copy.injected(copy.inject[injected]) : copy.injectText}
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" icon="zap" onClick={() => inject('confounder')}>
            {copy.inject.confounder}
          </Button>
          <Button variant="secondary" icon="radio" onClick={() => inject('regime')}>
            {copy.inject.regime}
          </Button>
          <Button variant="amber" icon="rocket" onClick={() => inject('deploy')}>
            {copy.inject.deploy}
          </Button>
        </div>
      </Card>
    </>
  )
}
