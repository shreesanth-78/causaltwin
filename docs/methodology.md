# Methodology

## 1. Ground-truth structural causal model (Phase 1)

CausalTwin is evaluated against a simulated microservices cluster whose causal structure is
known exactly. The simulator (`backend/causaltwin/simulator/`) implements the structural
causal model (SCM) below; this document is the reference that later phases (causal discovery,
`do()` estimation, fix recommendation) are scored against. The code in
`simulator/graph.py` (edges) and `simulator/scm.py` (equations) is the single source of truth
and is kept in sync with this page by the unit tests.

### 1.1 Time and noise

- One time step = **1 minute**; the default horizon is 1440 steps (one day).
- Every continuous variable `X` has an independent exogenous noise term `U_X ~ N(0, 1)`,
  scaled by `σ_X`. All noise is drawn up front from a single seeded generator
  (`numpy.random.default_rng(seed)`, default `settings.random_seed = 42`), so a run is fully
  determined by `(seed, scenario, interventions)`. An intervened run reuses the same noise as
  its observational twin (*common random numbers*), so differences come only from the
  intervention.
- `clip(x, a, b)` bounds a value to the physical range of a metric.

### 1.2 Variables

| Variable | Type | Unit / range | Meaning |
|---|---|---|---|
| `traffic_spike` | event | 0–1 | Marketing / bot burst active (magnitude) |
| `deploy` | event | 0–1 | Regression from a bad deploy active (magnitude) |
| `config_push` | event | 0–1 | Bad cache config (TTL too short) active (magnitude) |
| `traffic_rps` | continuous | req/s ≥ 0 | Incoming request rate — **observed confounder** |
| `cpu_util` | continuous | % 0–100 | API tier CPU utilisation |
| `memory_util` | continuous | % 0–100 | API tier heap utilisation |
| `gc_pause_ms` | continuous | ms ≥ 0 | Garbage-collection pause per request |
| `cache_hit_rate` | continuous | 0–1 | Read-through cache hit ratio |
| `db_connections` | continuous | % 0–100 | DB connection-pool utilisation |
| `db_latency_ms` | continuous | ms ≥ 0 | DB query latency |
| `api_latency_ms` | continuous | ms ≥ 0 | API p95 latency |
| `error_rate` | continuous | 0–1 | Fraction of requests failing |
| `outage` | binary | {0, 1} | SLO breach (rule in §1.5) |

Event variables are exogenous indicator series: `E_t = magnitude` while an event of that kind
is active (`start ≤ t < end`), else 0. Every event also appears in the run's **event log**
(`kind`, `start`, `end`, `magnitude`, `label`).

### 1.3 Ground-truth DAG

Edges are written `parent → child [lag]`; lag 0 is contemporaneous, lag 1 uses the parent's
value at `t-1`. Autoregressive self-edges (`X[t-1] → X[t]`) are listed separately.

```
traffic_spike  → traffic_rps     [0]
traffic_rps    → cpu_util        [0]
traffic_rps    → cache_hit_rate  [0]
traffic_rps    → db_connections  [0]
traffic_rps    → api_latency_ms  [0]
deploy         → cpu_util        [0]
deploy         → memory_util     [0]
config_push    → cache_hit_rate  [0]
cpu_util       → api_latency_ms  [0]
memory_util    → gc_pause_ms     [1]
gc_pause_ms    → api_latency_ms  [0]
cache_hit_rate → db_connections  [0]
db_connections → db_latency_ms   [1]
db_connections → error_rate      [0]
db_latency_ms  → api_latency_ms  [1]
api_latency_ms → error_rate      [0]
api_latency_ms → outage          [0]
error_rate     → outage          [0]

self-lags [1]: cpu_util, memory_util, db_connections
```

```mermaid
graph LR
  traffic_spike --> traffic_rps
  traffic_rps --> cpu_util
  traffic_rps --> cache_hit_rate
  traffic_rps --> db_connections
  traffic_rps --> api_latency_ms
  deploy --> cpu_util
  deploy --> memory_util
  config_push --> cache_hit_rate
  cpu_util --> api_latency_ms
  memory_util -. lag 1 .-> gc_pause_ms
  gc_pause_ms --> api_latency_ms
  cache_hit_rate --> db_connections
  db_connections -. lag 1 .-> db_latency_ms
  db_connections --> error_rate
  db_latency_ms -. lag 1 .-> api_latency_ms
  api_latency_ms --> error_rate
  api_latency_ms --> outage
  error_rate --> outage
```

**Why `traffic_rps` is a confounder.** It drives `api_latency_ms` along four paths (directly,
via `cpu_util`, and via `cache_hit_rate → db_connections → db_latency_ms`) and also drives
`error_rate` through `db_connections`. A naive correlation between, say, `cpu_util` and
`outage` therefore mixes the true CPU effect with traffic; methods must adjust for
`traffic_rps` to recover it.

The three incident mechanisms are deliberately different:

| Incident | Root cause | Mechanism to outage |
|---|---|---|
| Bad deploy | `deploy` | CPU jump + memory leak → GC pauses (lag) → API latency |
| Bad config push | `config_push` | cache hit rate collapses → DB pool saturates → errors + DB latency |
| Traffic spike | `traffic_spike` | traffic → CPU + DB pool together (confounded fan-out) |

### 1.4 Structural equations

Constants are the defaults in `simulator/scm.py` (`SCMParams`). `day = 1440`.

```
traffic_rps[t]    = clip( 400·(1 + 0.3·sin(2πt/day))·(1 + 1.5·traffic_spike[t]) + 20·U, 0, ∞)

cpu_util[t]       = clip( 0.6·cpu_util[t-1]
                        + 0.4·(10 + 0.08·traffic_rps[t] + 30·deploy[t]) + 2·U, 0, 100)

memory_util[t]    = clip( memory_util[t-1] + 1.2·deploy[t]
                        - 0.02·(memory_util[t-1] - 45) + 0.3·U, 0, 100)

gc_pause_ms[t]    = clip( 5 + 0.4·max(0, memory_util[t-1] - 60)² + 1·U, 0, ∞)

cache_hit_rate[t] = clip( 0.92 - 0.40·config_push[t]
                        - 0.00005·(traffic_rps[t] - 400) + 0.01·U, 0, 1)

db_connections[t] = clip( 0.5·db_connections[t-1]
                        + 0.5·(15 + 0.7·traffic_rps[t]·(1 - cache_hit_rate[t])) + 2·U, 0, 100)

db_latency_ms[t]  = clip( 5 + 200·(db_connections[t-1]/100)⁴ + 1·U, 0, ∞)

api_latency_ms[t] = clip( 40 + 0.02·traffic_rps[t] + 4·max(0, cpu_util[t] - 70)
                        + gc_pause_ms[t] + 1.2·db_latency_ms[t-1] + 5·U, 0, ∞)

error_rate[t]     = clip( 0.002 + 0.0001·max(0, api_latency_ms[t] - 200)
                        + 0.015·max(0, db_connections[t] - 90) + 0.001·U, 0, 1)

outage[t]         = 1[ error_rate[t] > 0.05  OR  api_latency_ms[t] > 500 ]
```

Initial values (`t = -1`) are the no-incident steady state: `cpu_util = 42`,
`memory_util = 45`, `db_connections = 37`, `db_latency_ms = 8`.

### 1.5 Outage rule

An outage minute is an SLO breach: **error rate above 5 %** or **API p95 latency above
500 ms**. The rule is deterministic given the metrics; randomness enters only through the
noise terms upstream. The **outage probability** of a scenario is the fraction of outage
minutes, averaged over `n_runs` Monte-Carlo runs with seeds derived from the base seed
(`P(outage) = mean_{runs, t ∈ window} outage[t]`). The simulator also reports
`P(any outage in run)`.

### 1.6 Interventions: `do(X = x)`

`do(X = x)` replaces the structural equation of `X` with the constant `x` for the
intervention window (default: the whole horizon). This **severs every incoming edge of `X`**
— its parents, its own lag, and its noise no longer matter — while all outgoing edges are
kept, so the effect propagates forward through the descendants' equations at the same and
later time steps. Lagged children read the intervened value at `t-1`.

- `simulator.mutilated_graph(...)` returns the graph with those incoming edges removed.
- Variables that are not descendants of `X` are bit-for-bit identical to the observational
  run (same noise), which the tests check for every variable.
- Interventions on event variables express operational fixes, e.g. `do(deploy = 0)`
  (roll back) or `do(config_push = 0)` (revert config). Interventions on continuous
  variables express capacity fixes, e.g. `do(db_connections = 60)` (scale the pool) or
  `do(cpu_util = 50)` (scale out).

### 1.7 Scenarios

Built-in scenarios (`simulator.SCENARIOS`), each over 1440 minutes:

| Scenario | Events |
|---|---|
| `baseline` | none |
| `bad_deploy` | `deploy` 1.0 at t = 600–720 |
| `config_push` | `config_push` 1.0 at t = 1100–1160 (evening) |
| `traffic_spike` | `traffic_spike` 1.0 at t = 330–375 (daily traffic peak) |
| `compound` | `traffic_spike` 0.6 at 900–960 + `config_push` 0.5 at 920–980 |

`simulator.random_scenario(seed)` draws a random mix of incidents for training data.

### 1.8 Reference outage probabilities

`P(outage)` over each scenario's incident window, 50 runs, seed 42 (regenerate with
`simulator.intervention_effect`). These are the ground-truth answers later phases must
reproduce from data.

| Scenario (window) | Observed | Intervention → P(outage) |
|---|---|---|
| `baseline` (all day) | 0.000 | — |
| `bad_deploy` (600–780) | 0.268 | `do(deploy=0)` 0.000 · `do(memory_util=55)` 0.000 · `do(gc_pause_ms=10)` 0.000 · `do(cpu_util=50)` 0.255 · `do(db_connections=60)` **0.294** (worse) |
| `config_push` (1100–1180) | 0.723 | `do(config_push=0)` 0.000 · `do(cache_hit_rate=0.9)` 0.000 · `do(db_connections=60)` 0.000 |
| `traffic_spike` (330–390) | 0.734 | `do(traffic_spike=0)` 0.000 · `do(db_connections=60)` 0.000 · `do(cpu_util=50)` 0.734 (no effect) |
| `compound` (900–1000) | 0.395 | `do(config_push=0)` 0.000 · `do(traffic_spike=0)` 0.000 · `do(db_connections=60)` 0.000 |

Two properties matter for evaluation. Scaling out CPU looks plausible for every latency
incident, because CPU correlates with latency through the `traffic_rps` confounder, but it
barely helps. And scaling the DB pool, which resolves the DB-bound incidents, slightly
*increases* outages in the bad-deploy case.
