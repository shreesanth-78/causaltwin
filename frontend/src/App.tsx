import type { ComponentType } from 'react'

import Shell from './components/Shell'
import type { PageId } from './content'
import Architecture from './pages/Architecture'
import Graph from './pages/Graph'
import HowItWorks from './pages/HowItWorks'
import Landing from './pages/Landing'
import Methods from './pages/Methods'
import Overview from './pages/Overview'
import Problem from './pages/Problem'
import Recommendation from './pages/Recommendation'
import Requirements from './pages/Requirements'
import Results from './pages/Results'
import Roadmap from './pages/Roadmap'
import Telemetry from './pages/Telemetry'
import WhatIf from './pages/WhatIf'
import { useRoute } from './router'

const PAGES: Record<PageId, ComponentType> = {
  overview: Overview,
  problem: Problem,
  how: HowItWorks,
  graph: Graph,
  telemetry: Telemetry,
  'what-if': WhatIf,
  recommendation: Recommendation,
  results: Results,
  requirements: Requirements,
  architecture: Architecture,
  methods: Methods,
  roadmap: Roadmap,
}

export default function App() {
  const route = useRoute()
  if (route.page === 'landing') return <Landing />
  const Page = PAGES[route.page]
  return (
    <Shell active={route.page}>
      <Page key={route.page} />
    </Shell>
  )
}
