import {
  Background,
  Controls,
  MarkerType,
  Position,
  ReactFlow,
  useNodesInitialized,
  useReactFlow,
} from '@xyflow/react'
import type { Edge, Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { memo, useEffect, useMemo, useRef } from 'react'

import { LABELS } from '../format'
import type { GraphView } from '../types'

/** Re-fits the view when the graph changes or its container is resized. */
function AutoFit({ version, container }: { version: number; container: React.RefObject<HTMLDivElement | null> }) {
  const { fitView } = useReactFlow()
  const ready = useNodesInitialized()
  useEffect(() => {
    if (ready) void fitView({ padding: 0.08 })
  }, [ready, version, fitView])
  useEffect(() => {
    const el = container.current
    if (!el) return
    const observer = new ResizeObserver(() => void fitView({ padding: 0.08 }))
    observer.observe(el)
    return () => observer.disconnect()
  }, [container, fitView])
  return null
}

// Layered layout: events -> resources -> internals -> symptoms -> outage.
const POSITIONS: Record<string, { x: number; y: number }> = {
  traffic_spike: { x: 0, y: 0 },
  deploy: { x: 0, y: 150 },
  config_push: { x: 0, y: 300 },
  traffic_rps: { x: 190, y: 0 },
  memory_util: { x: 190, y: 150 },
  cache_hit_rate: { x: 190, y: 300 },
  cpu_util: { x: 380, y: 0 },
  gc_pause_ms: { x: 380, y: 150 },
  db_connections: { x: 380, y: 300 },
  api_latency_ms: { x: 570, y: 75 },
  db_latency_ms: { x: 570, y: 300 },
  error_rate: { x: 760, y: 190 },
  outage: { x: 930, y: 190 },
}

const ROLE_STYLE: Record<string, React.CSSProperties> = {
  event: { background: '#1e1b4b', borderColor: '#818cf8', color: '#e0e7ff' },
  metric: { background: '#0f172a', borderColor: '#475569', color: '#e2e8f0' },
  outcome: { background: '#4c0519', borderColor: '#fb7185', color: '#ffe4e6' },
}

const EDGE_COLOR = { kept: '#cbd5e1', added: '#34d399', removed: '#fb7185', retained: '#64748b' }

type Props = { graph: GraphView | null; changed: string[] }

function CausalGraph({ graph, changed }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const nodes: Node[] = useMemo(
    () =>
      (graph?.nodes ?? []).map((n) => ({
        id: n.id,
        position: POSITIONS[n.id] ?? { x: 0, y: 0 },
        data: { label: LABELS[n.id] ?? n.id },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        draggable: true,
        style: {
          ...ROLE_STYLE[n.role],
          borderWidth: changed.includes(n.id) ? 3 : 1,
          borderColor: changed.includes(n.id) ? '#e879f9' : ROLE_STYLE[n.role].borderColor,
          borderRadius: 10,
          fontSize: 12,
          width: 130,
          padding: 6,
        },
      })),
    [graph, changed],
  )

  const edges: Edge[] = useMemo(
    () =>
      (graph?.edges ?? []).map((e) => {
        const color = EDGE_COLOR[e.status]
        const s = Math.max(0, Math.min(1, e.support))
        const lagged = e.lags.some((l) => l > 0)
        return {
          id: `${e.source}->${e.target}`,
          source: e.source,
          target: e.target,
          label: lagged ? `lag ${e.lags.filter((l) => l > 0).join(',')}` : undefined,
          labelStyle: { fill: '#94a3b8', fontSize: 9 },
          labelBgStyle: { fill: '#0f172a' },
          animated: e.status === 'added',
          markerEnd: e.kind === 'directed' ? { type: MarkerType.ArrowClosed, color, width: 14, height: 14 } : undefined,
          style: {
            stroke: color,
            strokeWidth: e.status === 'removed' ? 1.5 : 1 + 2.5 * s,
            opacity: e.status === 'removed' ? 0.45 : 0.35 + 0.65 * s,
            strokeDasharray: e.status === 'removed' ? '5 4' : e.status === 'retained' ? '2 3' : s < 0.5 ? '5 4' : undefined,
          },
        }
      }),
    [graph],
  )

  const counts = useMemo(() => {
    const c = { kept: 0, added: 0, removed: 0, retained: 0 }
    for (const e of graph?.edges ?? []) c[e.status] += 1
    return c
  }, [graph])

  return (
    <section className="flex h-full min-h-[460px] flex-col rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div className="mb-2 flex items-baseline justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          Learned causal graph <span className="text-slate-500">v{graph?.version ?? '–'}</span>
        </h2>
        <div className="flex gap-3 text-xs text-slate-400">
          <span>{counts.kept + counts.added + counts.retained} edges</span>
          {counts.added > 0 && <span className="text-emerald-400">+{counts.added} added</span>}
          {counts.removed > 0 && <span className="text-rose-400">−{counts.removed} removed</span>}
          {counts.retained > 0 && (
            <span className="text-slate-500" title="No evidence in the re-learning data (variable never varied)">
              {counts.retained} retained
            </span>
          )}
          <span className="text-slate-500">width/opacity = stability · dashed = low</span>
        </div>
      </div>
      <div ref={box} className="min-h-0 flex-1 overflow-hidden rounded-lg border border-slate-800">
        <ReactFlow
          className="ct-flow"
          nodes={nodes}
          edges={edges}
          fitView
          fitViewOptions={{ padding: 0.12 }}
          proOptions={{ hideAttribution: true }}
          nodesConnectable={false}
          minZoom={0.3}
        >
          <Background color="#1e293b" gap={20} />
          <Controls showInteractive={false} />
          <AutoFit version={graph?.version ?? 0} container={box} />
        </ReactFlow>
      </div>
    </section>
  )
}

export default memo(CausalGraph)
