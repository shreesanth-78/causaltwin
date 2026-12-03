import { Background, Controls, Handle, MarkerType, Position, ReactFlow, useNodesInitialized, useReactFlow } from '@xyflow/react'
import type { Edge, Node, NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'

import { Icon } from '../components/icons'
import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { USE_MOCK } from '../config'
import { banners, graphPage as copy, insights as insightsCopy, live as liveCopy, nodeLabels } from '../content'
import { LABELS } from '../format'
import { api } from '../api'
import EdgeInspector from '../components/EdgeInspector'
import type { InspectorData } from '../components/EdgeInspector'
import { confidenceLabel, edgeOnPaths, refutationSummary } from '../insights'
import { useLiveSession } from '../live/context'
import SessionGate from '../live/SessionGate'
import { EDGES, NODES, stabilityTier } from '../mock/graph'
import type { MockEdge, NodeRole, Truth } from '../mock/graph'
import type { EdgeRefutation, GraphEdge, NarrativeResult } from '../types'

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

function MockGraph() {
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
  const [selected, setSelected] = useState<string | null>(null)
  const edges = EDGES.map((e) => {
    const edge = edgeFor(e, overlay, sources.includes(e.source))
    return edge.id === selected ? { ...edge, selected: true, style: { ...edge.style, filter: 'drop-shadow(0 0 3px #f59e0b)' } } : edge
  })
  const pick = EDGES.find((e) => `${e.source}-${e.target}` === selected)
  const inspector: InspectorData | null = pick
    ? {
        title: `${nodeLabels[pick.source]} → ${nodeLabels[pick.target]}`,
        lag: `${pick.lagSeconds}s`,
        confidence: confidenceLabel({ confidence: stabilityTier(pick.stability), confidence_basis: 'bootstrap', stability: pick.stability, support: pick.stability }),
        inTruth: overlay ? pick.truth === 'correct' : undefined,
        refutation:
          pick.refutation === 'passed'
            ? { label: insightsCopy.refutation.robust, detail: insightsCopy.provenance.placeholder, tone: 'good' }
            : { label: insightsCopy.refutation.inconclusive, detail: insightsCopy.provenance.placeholder, tone: 'warn' },
      }
    : null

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
        <div ref={box} className="relative mt-5 h-[480px] overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            fitView
            fitViewOptions={{ padding: 0.12 }}
            nodesConnectable={false}
            minZoom={0.4}
            maxZoom={1.8}
            onEdgeClick={(_, edge) => setSelected(edge.id)}
            onPaneClick={() => setSelected(null)}
          >
            <Background gap={22} color="#cbd5e1" />
            <Controls showInteractive={false} position="top-right" />
            <AutoFit container={box} />
          </ReactFlow>
          {inspector ? (
            <EdgeInspector data={inspector} onClose={() => setSelected(null)} />
          ) : (
            <span className="pointer-events-none absolute bottom-3 left-3 text-[11px] text-slate-400">{insightsCopy.inspector.hint}</span>
          )}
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

// --- live data source ------------------------------------------------------------------

/** Layered layout for the backend variables: events -> resources -> internals -> symptoms -> outage. */
const LIVE_POS: Record<string, { x: number; y: number }> = {
  traffic_spike: { x: 0, y: 0 },
  deploy: { x: 0, y: 160 },
  config_push: { x: 0, y: 320 },
  traffic_rps: { x: COL, y: 0 },
  memory_util: { x: COL, y: 160 },
  cache_hit_rate: { x: COL, y: 320 },
  cpu_util: { x: 2 * COL, y: 0 },
  gc_pause_ms: { x: 2 * COL, y: 160 },
  db_connections: { x: 2 * COL, y: 320 },
  api_latency_ms: { x: 3 * COL, y: 80 },
  db_latency_ms: { x: 3 * COL, y: 320 },
  error_rate: { x: 4 * COL, y: 200 },
  outage: { x: 5 * COL, y: 200 },
}
const STATUS_COLOR = { kept: BASE_COLOR, added: '#059669', removed: '#e11d48', retained: '#94a3b8' }

function liveEdge(e: GraphEdge): Edge {
  const tier = TIER_STYLE[stabilityTier(e.support)]
  const color = STATUS_COLOR[e.status]
  const lagged = e.lags.filter((l) => l > 0)
  return {
    id: `${e.source}-${e.target}`,
    source: e.source,
    target: e.target,
    type: 'default',
    animated: e.status === 'added',
    label: e.status === 'removed' ? undefined : liveCopy.graph.edgeLabel(lagged, e.support),
    labelStyle: { fontSize: 10, fill: '#334155', fontWeight: 500 },
    labelBgStyle: { fill: '#ffffff' },
    labelBgPadding: [4, 2],
    labelBgBorderRadius: 4,
    markerEnd: e.kind === 'directed' ? { type: MarkerType.ArrowClosed, color, width: 16, height: 16 } : undefined,
    style: {
      stroke: color,
      strokeWidth: e.status === 'removed' ? 1.4 : tier.strokeWidth,
      strokeDasharray: e.status === 'removed' ? '6 5' : e.status === 'retained' ? '2 4' : tier.strokeDasharray,
      opacity: e.status === 'removed' ? 0.6 : 1,
    },
  }
}

function LiveGraphView() {
  const session = useLiveSession()
  const box = useRef<HTMLDivElement>(null)
  const { graph, header, lastRelearn, regimes } = session
  const busy = session.busy !== null
  const changed = new Set(lastRelearn?.changed_nodes ?? [])
  const shift = regimes[0]

  const nodes: Node<CausalNodeData>[] = (graph?.nodes ?? []).map((n) => ({
    id: n.id,
    type: 'causal',
    position: LIVE_POS[n.id] ?? { x: 0, y: 0 },
    data: { label: LABELS[n.id] ?? n.id, role: n.role, highlight: changed.has(n.id) },
    draggable: false,
  }))
  const [selected, setSelected] = useState<string | null>(null)
  const [refuted, setRefuted] = useState<Record<string, EdgeRefutation>>({})
  const [running, setRunning] = useState(false)
  const [inspectError, setInspectError] = useState<string | null>(null)
  const [story, setStory] = useState<NarrativeResult | null>(null)

  const edges = (graph?.edges ?? []).map((e) => {
    const edge = liveEdge(e)
    return edge.id === selected ? { ...edge, selected: true, style: { ...edge.style, filter: 'drop-shadow(0 0 3px #f59e0b)' } } : edge
  })
  const counts = { added: 0, removed: 0, retained: 0 }
  for (const e of graph?.edges ?? []) if (e.status !== 'kept') counts[e.status] += 1

  const version = graph?.version ?? 1
  const pick = (graph?.edges ?? []).find((e) => `${e.source}-${e.target}` === selected)
  const pickKey = pick ? `${version}:${pick.source}-${pick.target}` : ''
  const refutation = pick ? (refuted[pickKey] ?? pick.refutation ?? null) : null
  const summary = refutationSummary(refutation)
  const lagged = pick ? pick.lags.filter((l) => l > 0) : []
  const inspector: InspectorData | null = pick
    ? {
        title: `${LABELS[pick.source] ?? pick.source} → ${LABELS[pick.target] ?? pick.target}`,
        lag: lagged.length ? `${lagged.join(', ')} min` : '0 min',
        confidence: confidenceLabel(pick),
        inTruth: pick.in_truth,
        refutation: summary,
        tests: refutation?.tests,
        estimate: refutation?.estimate,
        onPath: story ? edgeOnPaths(pick.source, pick.target, story.facts.paths) : null,
        why: story?.sections.find((s) => s.title.startsWith('Why'))?.text,
      }
    : null

  const select = (id: string | null) => {
    setSelected(id)
    setInspectError(null)
    if (id && header) {
      api
        .narrative(header.id)
        .then(setStory)
        .catch(() => setStory(null))
    }
  }

  const runRefutation = async () => {
    if (!pick || !header) return
    setRunning(true)
    setInspectError(null)
    try {
      const r = await api.refute(header.id, pick.source, pick.target)
      setRefuted((prev) => ({ ...prev, [pickKey]: r }))
    } catch (e) {
      setInspectError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  return (
    <>
      <Card className="p-6">
        <CardHeader
          eyebrow={liveCopy.graph.eyebrow}
          title={copy.title}
          right={
            <>
              <span className="text-xs text-slate-500">{liveCopy.graph.score(graph?.version ?? 1)}</span>
              <SimBadge live />
            </>
          }
        />
        <div ref={box} className="relative mt-5 h-[480px] overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            fitView
            fitViewOptions={{ padding: 0.12 }}
            nodesConnectable={false}
            minZoom={0.3}
            maxZoom={1.8}
            onEdgeClick={(_, edge) => select(edge.id)}
            onPaneClick={() => select(null)}
          >
            <Background gap={22} color="#cbd5e1" />
            <Controls showInteractive={false} position="top-right" />
            <AutoFit container={box} />
          </ReactFlow>
          {inspector ? (
            <EdgeInspector
              data={inspector}
              onClose={() => select(null)}
              onRun={pick?.kind === 'directed' && pick.status !== 'removed' ? () => void runRefutation() : undefined}
              running={running}
              error={inspectError}
            />
          ) : (
            <span className="pointer-events-none absolute bottom-3 left-3 text-[11px] text-slate-400">{insightsCopy.inspector.hint}</span>
          )}
        </div>
        <div className="mt-4 grid gap-4 text-xs text-slate-600 lg:grid-cols-[1.4fr_1fr]">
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
            <p className="mt-2 text-slate-400">{liveCopy.graph.labelHint}</p>
          </div>
          <ul className="space-y-1.5">
            {(['added', 'removed', 'retained'] as const).map((s) => (
              <li key={s} className="flex items-center gap-3">
                <svg viewBox="0 0 40 8" className="h-2 w-10">
                  <line x1="0" y1="4" x2="40" y2="4" stroke={STATUS_COLOR[s]} strokeWidth={2} strokeDasharray={s === 'removed' ? '6 5' : s === 'retained' ? '2 4' : undefined} />
                </svg>
                {liveCopy.graph.status[s]} <span className="tabular-nums text-slate-400">({counts[s]})</span>
              </li>
            ))}
          </ul>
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
              {lastRelearn
                ? liveCopy.graph.relearnResult(lastRelearn.status, lastRelearn.edges_added.length, lastRelearn.edges_removed.length)
                : copy.injectText}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" icon="zap" disabled={busy} onClick={() => void session.inject('traffic_spike', 1, 45)}>
            {liveCopy.telemetry.events.traffic_spike}
          </Button>
          <Button variant="amber" icon="rocket" disabled={busy} onClick={() => void session.inject('deploy', 1, 120)}>
            {copy.inject.deploy}
          </Button>
          {header?.regime ? (
            <Button variant="secondary" icon="refresh" disabled={busy} onClick={() => void session.regime(null)}>
              {liveCopy.graph.revert}
            </Button>
          ) : (
            <Button variant="secondary" icon="radio" disabled={busy || !shift} onClick={() => shift && void session.regime(shift.name)}>
              {liveCopy.graph.regime}
            </Button>
          )}
          <Button icon="sparkles" disabled={busy} onClick={() => void session.relearn(false)}>
            {liveCopy.graph.relearn}
          </Button>
        </div>
      </Card>
    </>
  )
}

export default function Graph() {
  if (USE_MOCK) return <MockGraph />
  return (
    <>
      <Banner {...banners.graph} />
      <SessionGate>
        <LiveGraphView />
      </SessionGate>
    </>
  )
}
