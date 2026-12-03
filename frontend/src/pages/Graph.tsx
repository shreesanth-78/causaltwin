import { Background, Controls, ReactFlow } from '@xyflow/react'
import type { Edge, Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useState } from 'react'

import { Icon } from '../components/icons'
import { Banner, Button, Card, CardHeader, SimBadge } from '../components/ui'
import { banners, graphPage, nodeLabels } from '../content'
import { EDGES, NODES } from '../mock/graph'

const POS: Record<string, { x: number; y: number }> = {
  traffic: { x: 0, y: 0 },
  cpu: { x: 200, y: -10 },
  deploy: { x: 0, y: 220 },
  cache: { x: 200, y: 140 },
  db_pool: { x: 380, y: 140 },
  queue: { x: 560, y: 140 },
  p99: { x: 740, y: 140 },
  retry: { x: 920, y: 140 },
  outage: { x: 1100, y: 140 },
}

export default function Graph() {
  const [overlay, setOverlay] = useState(false)
  const nodes: Node[] = NODES.map((n) => ({
    id: n.id,
    position: POS[n.id],
    data: { label: nodeLabels[n.id] },
    style: { borderRadius: 12, fontSize: 12, width: 130 },
  }))
  const edges: Edge[] = EDGES.map((e) => ({
    id: `${e.source}-${e.target}`,
    source: e.source,
    target: e.target,
    label: `${e.lagSeconds}s`,
    style: { stroke: '#22d3ee', strokeDasharray: '4 4', strokeWidth: 2 },
  }))
  return (
    <>
      <Banner {...banners.graph} />
      <Card className="p-6">
        <CardHeader
          eyebrow={graphPage.eyebrow}
          title={graphPage.title}
          right={
            <>
              <SimBadge />
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <input type="checkbox" checked={overlay} onChange={(e) => setOverlay(e.target.checked)} />
                {graphPage.overlay}
              </label>
            </>
          }
        />
        <div className="mt-5 h-80 rounded-xl border border-slate-200 bg-slate-50">
          <ReactFlow nodes={nodes} edges={edges} fitView>
            <Background gap={22} color="#cbd5e1" />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>
      </Card>
      <Card className="flex items-center justify-between bg-gradient-to-r from-indigo-50/60 to-white p-5">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-indigo-100 text-indigo-600">
            <Icon name="flask" />
          </span>
          <div>
            <div className="font-semibold">{graphPage.injectTitle}</div>
            <p className="text-xs text-slate-500">{graphPage.injectText}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" icon="zap">
            {graphPage.inject.confounder}
          </Button>
          <Button variant="secondary" icon="radio">
            {graphPage.inject.regime}
          </Button>
          <Button variant="amber" icon="rocket">
            {graphPage.inject.deploy}
          </Button>
        </div>
      </Card>
    </>
  )
}
