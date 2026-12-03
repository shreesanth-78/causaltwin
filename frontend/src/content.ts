/** All user-facing copy for the dashboard. Figures come from src/mock, not from here. */

export type PageId =
  | 'overview'
  | 'problem'
  | 'how'
  | 'graph'
  | 'telemetry'
  | 'what-if'
  | 'recommendation'
  | 'results'
  | 'requirements'
  | 'architecture'
  | 'methods'
  | 'roadmap'

export const brand = {
  first: 'Causal',
  second: 'Twin',
  tagline: 'Intervention intelligence',
  cluster: 'Cluster 07',
}

export const nav: { group: string; items: { id: PageId; label: string }[] }[] = [
  {
    group: 'Demo',
    items: [
      { id: 'overview', label: 'Overview' },
      { id: 'graph', label: 'Causal Graph' },
      { id: 'telemetry', label: 'Live Telemetry' },
      { id: 'what-if', label: 'What-If' },
      { id: 'recommendation', label: 'Recommendation' },
      { id: 'results', label: 'Confidence & Results' },
    ],
  },
  {
    group: 'Learn',
    items: [
      { id: 'problem', label: 'The Problem' },
      { id: 'how', label: 'How It Works' },
      { id: 'architecture', label: 'Architecture' },
      { id: 'methods', label: 'Methods & Limits' },
    ],
  },
  {
    group: 'Project',
    items: [
      { id: 'requirements', label: 'Requirements' },
      { id: 'roadmap', label: 'Roadmap' },
    ],
  },
]

export const shell = {
  walkthroughTitle: 'Need a walkthrough?',
  walkthroughAction: 'Launch guided demo',
  guidedDemo: 'Guided Demo',
  api: {
    ok: 'API connected',
    checking: 'Checking API…',
    down: 'API unreachable',
    waking: 'Server waking up…',
  },
  mockBadge: 'Mock data',
  mockHint: 'VITE_USE_MOCK=true: figures come from the mock data layer.',
  help: 'Help',
  helpText:
    'Every figure in this demo is simulated. Use the sidebar to move between pages, or start the guided demo.',
  guideStep: (i: number, n: number) => `Guided demo · step ${i} of ${n}`,
  guideNext: 'Next',
  guideExit: 'Exit',
}

export const banners: Record<PageId, { eyebrow: string; title: string; subtitle: string }> = {
  overview: {
    eyebrow: 'Overview · Intervention Court',
    title: 'Find the cause. Change the outcome.',
    subtitle: 'Put a predictive fix and a causal intervention on trial against {n} seeded incidents.',
  },
  problem: {
    eyebrow: 'Challenge framing',
    title: 'The problem: prediction is not prevention',
    subtitle: 'A signal can predict failure perfectly and still be the wrong thing to change.',
  },
  how: {
    eyebrow: 'Causal workflow',
    title: 'How CausalTwin works',
    subtitle: 'Seven auditable stages turn telemetry into an evaluated intervention, not a black-box guess.',
  },
  graph: {
    eyebrow: 'Structure learning',
    title: 'Dynamic causal graph',
    subtitle: 'See how failures propagate through the cluster, and how the structure changes under drift.',
  },
  telemetry: {
    eyebrow: 'Real-time observability',
    title: 'Live telemetry',
    subtitle: 'Track streaming system signals, incidents, and changing outage risk in one focused view.',
  },
  'what-if': {
    eyebrow: 'Intervention lab',
    title: 'What-If Simulator',
    subtitle: 'Change controllable variables and estimate the causal effect before touching production.',
  },
  recommendation: {
    eyebrow: 'Decision support',
    title: 'Recommendation & Pareto frontier',
    subtitle: 'Choose the lowest-cost stable intervention that meets the target outage risk.',
  },
  results: {
    eyebrow: 'Evidence & communication',
    title: 'Confidence, results & narrative',
    subtitle: 'Validate the learned structure, measure outcomes, and translate the incident into plain language.',
  },
  requirements: {
    eyebrow: 'Traceability',
    title: 'Requirements coverage',
    subtitle: 'A direct map from the challenge brief to working evidence in this demo.',
  },
  architecture: {
    eyebrow: 'Technical design',
    title: 'Architecture & technology stack',
    subtitle: 'A clean separation between the experience layer, API, causal decisions, evaluation, and narration.',
  },
  methods: {
    eyebrow: 'Evidence quality',
    title: 'Methodology & limits',
    subtitle: 'What supports the causal claims, how confidence is measured, and what remains uncertain.',
  },
  roadmap: {
    eyebrow: 'Delivery plan',
    title: 'Roadmap',
    subtitle: 'A transparent view of the build phases and the path toward live-cluster validation.',
  },
}

export const levers: Record<string, string> = {
  traffic: 'Traffic RPS',
  cpu: 'CPU',
  cache: 'Cache hit ratio',
  db_pool: 'DB pool usage',
  retry: 'Retry rate',
}

export const nodeLabels: Record<string, string> = {
  traffic: 'Traffic',
  deploy: 'Deploy window',
  cpu: 'CPU',
  cache: 'Cache hit ratio',
  db_pool: 'DB pool',
  queue: 'Queue depth',
  p99: 'P99 latency',
  retry: 'Retry rate',
  outage: 'Outage',
}

export const landing = {
  pill: 'Causal AI for cloud systems',
  headline: ["Don't just predict", 'failure.', 'Change the', 'outcome.'],
  lead: 'Learn why your microservices cluster fails, simulate interventions, and find the smallest fix that actually works.',
  cta: 'Get Started',
  ctaNote: 'Live digital twin · No setup required',
  steps: ['Observe', 'Explain', 'Intervene'],
  orbit: { core: 'Causal core', services: 'Services', database: 'Database', signals: 'Signals', causality: 'Causality' },
  stats: {
    incidents: 'Incidents replayed in the Intervention Court',
    incidentsEvaluated: (evaluated: number, none: number) =>
      `Incidents in the Intervention Court (${evaluated} evaluated, ${none} with no outage to prevent)`,
    success: 'Intervention success: causal vs naive',
    successEvaluated: 'Outages prevented: causal fix vs naive predictive fix',
    f1: 'Graph F1 against the hidden ground truth',
  },
  teaserEyebrow: 'The correlation trap',
  teaserTitle: 'CPU predicts the outage. Cutting CPU does not prevent it.',
  teaserText:
    'Traffic drives both CPU and the outage, so the two move together. A predictive model picks CPU as the fix; CausalTwin traces the outage to the database pool instead.',
  teaserNaive: (action: string, risk: string) => `${action} → ${risk} risk`,
  teaserCausal: (action: string, risk: string) => `${action} → ${risk} risk`,
  teaserCta: 'See the trap',
  featuresEyebrow: 'What you can do',
  featuresTitle: 'One workspace from signal to fix',
  features: [
    { page: 'graph', title: 'Dynamic causal graph', text: 'Lagged causes with bootstrap stability on every edge.' },
    { page: 'telemetry', title: 'Live telemetry', text: 'Streaming signals with incidents, thresholds and outage zones.' },
    { page: 'what-if', title: 'What-if simulator', text: 'Set do(X = x) and see the risk change with its uncertainty.' },
    { page: 'recommendation', title: 'Smallest effective fix', text: 'Cost-risk frontier and the cheapest action that meets the target.' },
    { page: 'overview', title: 'Intervention Court', text: 'The causal fix and the naive fix, replayed on the same incidents.' },
    { page: 'results', title: 'Confidence & narrative', text: 'Refutation checks, a scoreboard and a plain-language summary.' },
  ] as { page: PageId; title: string; text: string }[],
  simulated: 'Design placeholder figures: start the API to see the evaluated results.',
  evaluated: 'Evaluated results, read from evaluation/*.json by the API.',
  footer: "SNH'26 - AI Track - SNH-AI-01 CausalTwin",
  builtBy: (name: string) => `Built by ${name}`,
  github: 'GitHub',
  video: 'Demo video',
  linkPending: 'link to be added',
}

export const overview = {
  courtEyebrow: 'Intervention Court',
  courtTitle: 'Correlation stands trial',
  rerun: 'Re-run',
  naiveLabel: 'Naive predictive fix',
  naiveTag: 'Naive',
  naiveAction: (change: number) => `Reduce CPU by ${Math.abs(change)}%`,
  naiveWhy: 'Correlated with outages, but not on the causal path.',
  causalLabel: 'CausalTwin fix',
  causalTag: 'Causal',
  causalAction: (change: number) => `Reduce DB pool by ${Math.abs(change)}%`,
  causalWhy: 'Smallest action that breaks the retry feedback loop.',
  successRate: 'Incident success rate',
  preventedRate: (n: number) => `Outages prevented (${n} evaluated incidents)`,
  chartY: 'Outage probability',
  chartX: 'Minutes since incident start',
  incidentWindow: 'Incident window',
  fixApplied: 'Fix applied',
  stillHigh: (p: string) => `Stays at ${p}`,
  dropsTo: (p: string) => `Drops to ${p}`,
  caption: (n: number) => `n=${n} incidents`,
  illustrative: 'Illustrative incident · design placeholder',
  readEyebrow: 'How to read this',
  readSteps: [
    { title: 'Same incident, two fixes', text: 'Both sides replay the same incidents. The shaded band is the incident window.' },
    { title: 'The marker is the fix', text: 'The dashed line shows when each fix is applied to the system.' },
    { title: 'Watch what happens next', text: 'A real cause pulls outage risk down. A correlated signal leaves it high.' },
  ],
  readCta: 'Why correlation fails: The Problem',
  strategies: [
    { eyebrow: 'Naive strategy', title: 'Treat the strongest correlation', text: 'Fast to find, but frequently fails under intervention.' },
    { eyebrow: 'Causal strategy', title: 'Break the propagation path', text: 'Targets the smallest stable cause of the outage.' },
  ],
  evidenceEyebrow: 'Evidence base',
  evidenceText: 'Past incidents replayed',
  evidenceEvaluated: (evaluated: number) => `Seeded incidents replayed (${evaluated} evaluated)`,
}

export const problem = {
  eyebrow: 'The problem',
  title: 'Correlation predicts. Causation prevents.',
  text: 'The core distinction in this challenge is not whether a sensor moves with failure, but whether changing it would prevent failure.',
  observeTag: 'Observe',
  observeQuote: '"Sensor X is correlated with the failure."',
  interveneTag: 'Intervene',
  interveneQuote: '"Changing Sensor X would actually prevent the failure."',
  diagramEyebrow: 'Interactive intuition',
  diagramTitle: 'Observe vs. do(CPU)',
  modes: { observe: 'Observe', intervene: 'Intervene' },
  nodes: { traffic: 'Traffic', cpu: 'CPU', outage: 'Outage' },
  levels: { moving: 'Moves with traffic', forced: 'Forced low', high: 'Still high' },
  cut: 'do(CPU)',
  nextEyebrow: 'From intuition to evidence',
  next: [
    { page: 'overview', title: 'Intervention Court', text: 'Both fixes replayed on the same incidents.' },
    { page: 'graph', title: 'Causal graph', text: 'Traffic flagged as the confounder.' },
    { page: 'what-if', title: 'What-if', text: 'Try do(CPU) and do(DB pool) yourself.' },
  ] as { page: PageId; title: string; text: string }[],
  trapTitle: 'Why predictive models fall into this trap',
  trap: [
    'They learn co-movement, not mechanism: CPU rises with outages because traffic drives both.',
    "Feature importance ranks predictors, not levers: it explains the model's forecast, not what changes when you act.",
    'Training data rarely contains the intervention: the model never sees CPU forced down while traffic stays high.',
  ],
  observeNote:
    'Traffic raises both CPU and outage. CPU and outage move together, so a predictive model may incorrectly choose CPU as the fix.',
  interveneNote:
    'do(CPU) cuts the Traffic → CPU edge and forces CPU down. Traffic still drives the outage, so the risk stays high.',
}

export const how = {
  inputs: {
    eyebrow: 'What goes in',
    title: 'Telemetry and operational events',
    items: ['Service metrics (traffic, CPU, latency)', 'Database and cache signals', 'Deploys and config pushes', 'Traffic spikes and incidents'],
  },
  outputs: {
    eyebrow: 'What comes out',
    title: 'An evaluated intervention',
    items: ['A causal graph with edge stability', 'What-if risk with an uncertainty band', 'The smallest fix that meets the target', 'A plain-language incident narrative'],
  },
  mapEyebrow: 'In this demo',
  mapTitle: 'Where to see each stage',
  shownOn: 'Shown on',
  stagePages: ['telemetry', 'graph', 'what-if', 'what-if', 'recommendation', 'results', 'overview'] as PageId[],
  stages: [
    { title: 'Ingest', text: 'Unify metrics and operational events.', code: 'telemetry + events → aligned timeline', detail: 'Timestamp alignment and lag windows' },
    { title: 'Discover', text: 'Find candidate time-lagged causes.', code: 'PCMCI+ on sliding windows', detail: 'Conditional-independence tests with event constraints' },
    { title: 'Model', text: "Learn each node's local mechanism.", code: 'node = f(parents) + noise', detail: 'One regression per node from its learned parents' },
    { title: 'Simulate', text: 'Propagate an intervention downstream.', code: 'do(X = x) → rollout', detail: 'Cut incoming edges, replay the mechanisms forward' },
    { title: 'Recommend', text: 'Search for the smallest effective fix.', code: 'min cost  s.t.  risk ≤ target', detail: 'Cost-risk search across candidate levers' },
    { title: 'Explain', text: 'Translate evidence into operations language.', code: 'facts → narrative', detail: 'Every sentence traces back to a model output' },
    { title: 'Evaluate', text: 'Test structure and intervention outcomes.', code: 'graph F1 · court verdicts', detail: 'Replay fixes against a hidden ground-truth simulator' },
  ],
}

export const graphPage = {
  eyebrow: 'Live structure',
  title: 'Causal graph',
  overlay: 'Overlay ground truth',
  confounder: 'Confounder',
  legend: { correct: 'Correct', spurious: 'Spurious', unstable: 'Unstable' },
  edgeLabel: (lag: number, stability: number) => `${lag}s · ${Math.round(stability * 100)}%`,
  legendTitle: 'How to read the edges',
  styles: {
    high: 'Solid, thick: stability 85% or more',
    medium: 'Medium: stability 60–85%',
    low: 'Thin, dashed: stability below 60%',
  },
  labelHint: 'Edge label: lag · bootstrap stability',
  confounderHint: 'Drives several downstream nodes, so they move together without causing each other.',
  truthTitle: 'Ground-truth overlay',
  injected: (event: string) => `${event} injected: highlighted edges are the ones the model re-checks.`,
  injectTitle: 'Inject a structural event',
  injectText: 'Watch the model detect drift and update its edges.',
  inject: { confounder: 'Confounder spike', regime: 'Regime change', deploy: 'Deploy' },
}

export const telemetryPage = {
  eyebrow: 'Streaming telemetry',
  title: 'Live telemetry',
  pause: 'Pause',
  resume: 'Resume',
  series: { latency: 'P99 latency', cpu: 'CPU', traffic: 'Traffic', risk: 'Risk' },
  normalized: 'All series normalized 0–100',
  toggleHint: 'Click a series to show or hide it',
  threshold: (v: number) => `Risk threshold ${v.toFixed(1)}`,
  outageZone: 'Outage zone',
  events: { deploy: 'Deploy', spike: 'Traffic spike' },
  outageRisk: 'Outage risk',
  nominal: 'Nominal',
  elevated: 'Above threshold',
  clock: (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`,
  stats: { rate: 'Stream rate', buffer: 'Buffer', connection: 'Connection' },
  healthy: 'Healthy',
  paused: 'Paused',
  hz: (v: number) => `${v.toFixed(2)} Hz`,
  pts: (n: number) => `${n} pts`,
}

export const whatIfPage = {
  eyebrow: 'Do-operator',
  title: 'What-if simulator',
  reset: 'Reset',
  presets: {
    cpu: (risk: string) => `Reduce CPU 20% · little effect (${risk})`,
    db: (from: string, to: string) => `Reduce DB pool 7% · ${from} → ${to}`,
  },
  riskAfter: 'Risk after intervention',
  exogenous: 'Exogenous (observe only)',
  exogenousHint: 'Traffic comes from outside the system: it can be observed, not set.',
  change: (v: number) => `${v > 0 ? '+' : ''}${v}%`,
  chart: { y: 'Outage risk', x: 'Minutes after do()', baseline: 'Baseline (no action)', intervened: 'With do()', band: '90% CI', applied: 'do() applied' },
  from: (from: string, lo: string, hi: string) => `from ${from} · 90% CI ${lo}–${hi}`,
  ctaTitle: "Want the model's smallest effective action?",
  ctaText: 'Compare your intervention against the cost-risk Pareto frontier.',
  cta: 'View recommendation',
}

export const recommendationPage = {
  eyebrow: 'Minimum effective action',
  title: 'Recommendation',
  interveneOn: 'Intervene on',
  ci: '90% CI',
  stability: 'Stability',
  cost: 'Cost',
  units: (v: number) => `${v} units`,
  apply: 'Apply',
  applyHint: 'Open the What-If simulator with this intervention prefilled',
  paretoTitle: 'Cost-risk Pareto frontier',
  paretoX: 'Cost (units)',
  paretoY: 'Residual risk',
  chosen: 'Chosen',
  chosenTip: (cost: number, risk: string) => `Chosen: cost ${cost} units · risk ${risk}`,
  compareEyebrow: 'Naive vs causal',
  compareTitle: 'Same incident, two recommendations',
  naive: { tag: 'Naive (XGBoost + SHAP)', action: (v: number) => `Reduce CPU ${Math.abs(v)}%` },
  causal: { tag: 'CausalTwin', action: (v: number) => `DB pool ${v}%` },
  riskAfter: (v: string) => `${v} risk`,
  baseline: (v: string) => `from ${v} baseline`,
  rationaleEyebrow: 'Why this action',
  rationaleTitle: 'Intervention rationale',
  rationale: [
    { title: 'Targets a root cause', text: 'DB pool pressure sits upstream of queue growth, latency, and retries.' },
    { title: 'Stable across incidents', text: 'The causal edge survives temporal, placebo, and subset refutations.' },
    { title: 'Minimizes operational cost', text: 'A 7% change reaches the target without expensive over-provisioning.' },
  ],
}

export const resultsPage = {
  confidenceEyebrow: 'Falsification suite',
  confidenceTitle: 'Confidence',
  checks: ['Placebo intervention', 'Temporal direction', 'Hidden confounder', 'Subset stability'],
  edgeStability: 'Edge stability',
  low: 'Low',
  high: 'High',
  scoreEyebrow: 'Evaluation',
  scoreTitle: 'Scoreboard',
  incidents: (n: number) => `${n} incidents`,
  metrics: { f1: 'Graph F1', precision: 'Precision', recall: 'Recall', predError: 'Pred error', causalWin: 'Causal win', naiveWin: 'Naive win' },
  edgesEyebrow: 'Edge confidence',
  edgesTitle: 'Stability and refutation per learned edge',
  edgeCols: { edge: 'Edge', lag: 'Lag', stability: 'Bootstrap stability', tier: 'Tier', refutation: 'Refutation' },
  tiers: { high: 'High', medium: 'Medium', low: 'Low' },
  refutations: { passed: 'Passed', inconclusive: 'Inconclusive' },
  narrativeEyebrow: 'Incident synthesis',
  narrativeTitle: 'What happened, and why',
  narrative:
    'Traffic rose 34% after the 14:02 deploy. The cache did not cause the outage directly: reduced cache efficiency saturated the database pool, grew the request queue, and triggered a retry storm. Reducing pool pressure by 7% breaks that feedback loop with the least operational cost.',
  chips: {
    rootCause: (v: string) => `Root cause: ${v}`,
    propagation: (v: number) => `Propagation: ${v}s`,
    rejected: (v: number) => `${v} alternatives rejected`,
    stability: (v: string) => `${v} edge stability`,
  },
}

export const requirementsPage = {
  eyebrow: 'Coverage map',
  officialTitle: 'Official requirements',
  outputsTitle: 'Expected outputs',
  labels: {
    ingest: 'Ingest time-series and events',
    discover: 'Discover causal relations',
    separate: 'Separate correlation from intervention',
    simulate: 'Simulate what-ifs',
    predict: 'Predict downstream effect',
    recommend: 'Recommend smallest intervention',
    engine: 'Causal reasoning engine',
    graph: 'Dynamic causal graph',
    whatif: 'What-if simulator',
    recommendation: 'Recommendation engine',
    confidence: 'Confidence layer',
    dataset: 'Demo dataset',
  } as Record<string, string>,
  status: {
    simulated: 'Shown with simulated data',
    live: 'Live backend',
    planned: 'Planned',
  },
  open: (page: string) => `Open ${page}`,
  summaryTitle: 'Coverage by status',
  legend: 'Status is set per requirement in config.ts.',
}

export const architecturePage = {
  eyebrow: 'System map',
  title: 'From signal to intervention',
  layers: [
    { title: 'React · Vite · TypeScript', text: 'Interactive workspace and streaming charts' },
    { title: 'FastAPI', text: 'REST endpoints + server-sent events (SSE) stream' },
    { title: 'Causal engine', text: 'tigramite PCMCI · causal-learn · DoWhy' },
    { title: 'Mechanisms & baseline', text: 'LightGBM · XGBoost + SHAP' },
    { title: 'Ground-truth simulator', text: 'Seeded incidents and hidden interventions' },
  ],
  links: ['REST + SSE', 'graph JSON', 'do() calls', 'simulated telemetry'],
  linkHint: 'Requests flow down, results flow back up.',
  boundaryTitle: 'Narration boundary',
  boundaryText: [
    'The LLM turns selected evidence into plain language. It ',
    'explains, never decides',
    ': graph discovery, simulation, and action ranking stay inside the causal engine.',
  ],
}

export const methodsPage = {
  methods: [
    {
      tag: 'Method 01',
      title: 'Events as quasi-interventions',
      text: 'Deploys, configuration pushes, and traffic shocks provide natural changes that help distinguish direction from co-movement.',
    },
    {
      tag: 'Method 02',
      title: 'Bootstrap edge stability',
      text: 'The discovery process is repeated across resampled time windows. Stability is the fraction of runs in which an edge returns with the same direction.',
    },
    {
      tag: 'Method 03',
      title: 'Intervention success rate',
      text: 'Each recommendation is replayed on 40 seeded incidents (4 scenarios × 10 seeds) in a hidden simulator. Success means the intervention keeps outage risk below the target; incidents with no outage to prevent are reported separately.',
    },
  ],
  evidenceEyebrow: 'Where to look',
  evidenceTitle: 'See each method in the demo',
  evidence: [
    { page: 'graph', title: 'Events on the causal graph', text: 'Deploy and traffic events anchor edge direction; inject one and watch the edges it touches.' },
    { page: 'results', title: 'Stability per edge', text: 'The edge confidence table lists stability and refutation for every learned edge.' },
    { page: 'overview', title: 'Success in the court', text: 'The Intervention Court replays both fixes and shows how outage risk responds.' },
  ] as { page: PageId; title: string; text: string }[],
  limitsTitle: 'Honest limitations',
  limits: [
    'Unobserved confounders can still bias an edge.',
    'The included evidence is simulated demo data.',
    'Results depend on the graph and mechanism modeling assumptions.',
  ],
}

export const roadmapPage = {
  eyebrow: 'Build plan',
  title: 'Phases 0–9',
  status: { done: 'Done', 'in-progress': 'In progress', planned: 'Planned' },
  summary: (done: number, total: number) => `${done} of ${total} phases done`,
  source: 'Mirrors docs/PROGRESS.md',
}

export const live = {
  badge: 'Live backend',
  badgeHint: 'Figures on this panel come from the FastAPI live session (a simulated cluster).',
  gateEyebrow: 'Live backend',
  gateTitle: 'Start a live twin session',
  gateText:
    'The backend learns the causal graph and structural model from history, then runs a simulated cluster you can stream, break and fix. Every page that uses live data shares this session.',
  gateTiming: 'Learning takes about a minute the first time (quicker with the smaller model) and is cached afterwards.',
  fast: 'Smaller model (faster start, less accurate fixes)',
  background: 'Background incidents (about 4 per simulated day)',
  start: 'Start session',
  starting: 'Learning the causal twin…',
  apiDown: 'The API is unreachable. Start it (make api, or docker compose up), then try again.',
  apiWaking: 'The CausalTwin server sleeps when nobody has used it for a while and is waking up now. This takes one to two minutes; this page reconnects by itself.',
  chip: (clock: string, regime: string, version: number) => `${clock} · ${regime} · graph v${version}`,
  baseRegime: 'base regime',
  newSession: 'New session',
  dismiss: 'Dismiss',
  telemetry: {
    eyebrow: 'Server-sent events',
    series: { latency: 'API latency', cpu: 'CPU', traffic: 'Traffic', risk: 'Outage (15-min share)' },
    rate: (hz: number, steps: number) => `${hz.toFixed(2)} Hz · ${steps} min/tick`,
    speed: 'Speed',
    streaming: 'Streaming',
    paused: 'Paused',
    events: { deploy: 'Deploy', config_push: 'Config push', traffic_spike: 'Traffic spike' },
    inject: 'Inject',
    zone: 'Outage',
  },
  graph: {
    eyebrow: 'Learned from the session',
    edgeLabel: (lags: number[], support: number) =>
      `${lags.length ? `lag ${lags.join(',')}` : 'lag 0'} · ${Math.round(support * 100)}%`,
    labelHint: 'Edge label: lag in minutes · window support',
    status: { added: 'Added by re-learning', removed: 'Removed by re-learning', retained: 'Retained (no new evidence)' },
    regime: 'Trigger regime shift',
    revert: 'Revert regime',
    relearn: 'Scan for drift & re-learn',
    relearnResult: (status: string, added: number, removed: number) =>
      `Re-learn: ${status.replace('_', ' ')} · +${added} / −${removed} edges`,
    score: (v: number) => `Graph v${v}`,
  },
  whatIf: {
    eyebrow: 'do() on the live session',
    lever: 'Lever',
    value: 'Value',
    eventOff: 'Turn the event off (0)',
    horizon: (m: number) => `Next ${m} min`,
    interval: '95% interval (ensemble)',
    truth: 'Compare with the true simulator',
    run: 'Simulate intervention',
    running: 'Simulating…',
    slowHint: 'On the free server this takes under a minute (2–3 minutes with the interval).',
    learned: 'Learned P(outage)',
    truthLabel: 'True P(outage)',
    effect: 'Effect',
    ci: (lo: string, hi: string) => `95% CI ${lo} – ${hi}`,
    chartTitle: 'API latency over the horizon (ms)',
    series: { obs: 'Learned · no action', do: 'Learned · do()', tobs: 'Truth · no action', tdo: 'Truth · do()' },
    empty: 'Pick a lever and run the simulation to see the learned and true effect.',
  },
  court: {
    eyebrow: 'Intervention Court · live',
    title: 'Same incident, two recommendations',
    run: 'Run Intervention Court',
    running: 'Optimising and judging…',
    slowHint: 'On the free server this takes about 2 minutes.',
    hint: 'Inject an incident on the Telemetry or Graph page, let it run a few minutes, then run the court.',
    naiveTag: 'Naive (XGBoost + SHAP)',
    causalTag: 'CausalTwin',
    none: 'No action found',
    predicted: (a: string, b: string) => `predicted ${a} → ${b}`,
    trueRisk: (a: string, b: string) => `true ${a} → ${b}`,
    verdict: { prevented: 'Prevented', mitigated: 'Mitigated', trap: 'Trap', ineffective: 'Ineffective', no_incident: 'No incident' },
    alternatives: 'Candidate fixes (cost vs predicted risk)',
  },
}

export const insights = {
  provenance: {
    placeholder: 'Simulated · design placeholder',
    placeholderHint: 'Design placeholder figures from the mock data layer; not measured results.',
    evaluated: 'Evaluated',
    evaluatedHint: 'Read from the evaluation reports in evaluation/*.json (make eval, eval-model, eval-confidence).',
  },
  refutation: {
    none: 'Not refuted yet',
    noneDetail: 'Run the DoWhy refuters on this edge.',
    robust: 'Robust',
    fragile: 'Fragile',
    inconclusive: 'Inconclusive',
    passed: (n: number, of: number, where: string) => `${n}/${of} refuters passed · ${where}`,
    failed: (names: string, where: string) => `failed: ${names} · ${where}`,
    live: 'refuted on this session',
    report: 'from the confidence report',
    run: 'Run refutation',
    running: 'Refuting…',
    tests: { placebo_treatment: 'Placebo treatment', random_common_cause: 'Random common cause', data_subset: 'Data subset' } as Record<string, string>,
  },
  tiers: { high: 'High', medium: 'Medium', low: 'Low' },
  basis: { bootstrap: 'bootstrap stability', window: 'window support' },
  grounding: {
    ok: (n: number) => `Grounded · ${n} numbers traced to session facts`,
    bad: (items: string) => `Not grounded: ${items}`,
  },
  inspector: {
    eyebrow: 'Edge inspector',
    hint: 'Click an edge to inspect it.',
    close: 'Close',
    lag: 'Lag',
    stability: 'Confidence',
    truth: 'Ground truth',
    inTruth: 'In the true graph',
    notInTruth: 'Not in the true graph',
    refutation: 'Refutation',
    estimate: (v: string) => `Effect estimate ${v} sd`,
    onPath: 'On the causal path the narrative explains',
    offPath: 'Not on the current narrative path',
    narrative: 'Narrative · why',
  },
  results: {
    evaluatedEyebrow: 'Evaluation',
    evaluatedTitle: 'Evaluated benchmark',
    offline: 'Start the API (make api, or docker compose up) to load the evaluated metrics from evaluation/*.json.',
    missing: (files: string) => `Missing reports: ${files}`,
    placeholderTitle: 'Design scoreboard',
    sessionEyebrow: 'This session',
    sessionTitle: 'Live session results',
    sessionGraph: 'Graph F1 (vs current truth)',
    sessionCourt: 'Court runs judged',
    sessionVerdicts: (p: number, t: number) => `${p} prevented · ${t} traps`,
    sessionRelearns: 'Re-learns',
    sessionIncidents: (i: number, b: number) => `${i} injected · ${b} background`,
    narrativeEyebrow: 'Grounded narrative',
    refresh: 'Refresh',
    mode: (m: string) => `${m} mode`,
    fallback: (reason: string) => `LLM fallback: ${reason}`,
    edgesTitle: 'Refutation per learned edge',
    edgesHint: 'Directed edges can be refuted on this session’s data.',
  },
}

export const errors = {
  network: 'Cannot reach the API. Check that it is running (make api, or docker compose up) and try again.',
  networkHosted: 'The CausalTwin server is waking up or briefly unreachable. Give it a minute and try again.',
  timeout: (s: number) => `The API did not answer within ${s} s. It may still be busy; try again.`,
  http: (status: number) => `The API returned an error (HTTP ${status}).`,
  sessionGone: 'This session is no longer on the server (the API restarted or dropped it). Start a new session.',
  streamLost: 'The live stream was interrupted and could not reconnect.',
  reconnecting: (n: number, of: number) => `Stream interrupted, reconnecting (${n}/${of})…`,
  pageTitle: 'This panel hit an error',
  pageText: 'The rest of the dashboard still works. Reload the panel to try again.',
  reload: 'Reload panel',
  warming: (since: string) => `The model is warming up on the server${since}. Starting a session now waits for it.`,
  warmFailed: (e: string) => `Warm-up failed on the server: ${e}`,
  ready: 'The model is ready: a new session starts in seconds.',
}

/** Replace ``{n}`` in a template. */
export function fill(template: string, n: number | string): string {
  return template.replace('{n}', String(n))
}
