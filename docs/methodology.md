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

## 2. Causal discovery (Phase 2)

Goal: recover the ground-truth DAG of §1.3 from observational time series plus the event log,
without access to the equations. Code: `backend/causaltwin/ingest/` and
`backend/causaltwin/discovery/`.

### 2.1 Ingest frame

All sources are normalised into one **`CausalFrame`**: a wide, regularly sampled table.

| Part | Content |
|---|---|
| index | integer step (`minute`) or a `DatetimeIndex` at a fixed `freq` (default `1min`) |
| metric columns | continuous metrics, float |
| event columns | one column per event kind (`deploy`, `config_push`, `traffic_spike`); value = active magnitude in [0, 1], 0 when idle |
| outcome column | `outage` in {0, 1} (optional) |
| `event_log` | the original event records (`kind`, `start`, `end`, `magnitude`, `label`) |
| roles | which column is a metric / event / outcome; used for background knowledge |

Adapters:

- `from_simulation(result, run)` — a simulator run (columns already aligned).
- `from_tables(metrics, events, freq)` — any tabular source: metrics either wide
  (`timestamp`, one column per metric) or long (`timestamp`, `metric`, `value`); events as a
  log with `kind`, `start`, `end` (timestamps or steps), optional `magnitude`.
  `read_csv(metrics_path, events_path)` wraps it.

Alignment rules for tabular input: metrics are resampled to `freq` with the mean; gaps of up
to `max_gap` steps (default 5) are linearly interpolated and longer gaps are dropped. An event
column takes the largest magnitude of any event of that kind overlapping the bin. Event kinds
with no records still get an all-zero column, so the schema is stable. The outcome is
resampled with `max`.

`CausalFrame.for_discovery()` returns the matrix handed to discovery. Heavy-tailed,
non-negative metrics (skewness > 2, in practice the latencies) are `log1p`-transformed, which
makes their power-law relations closer to linear. Metrics are then z-scored within the window,
and events and the outcome stay on their native scale. Constant columns are dropped and
reported, so an event that never fires in a window is dropped there.

### 2.2 Discovery data

The benchmark series is `random_scenario(seed, n_steps=4320, n_events=12)`: three simulated
days with twelve random incidents of random magnitude, one run, `seed = settings.random_seed`.
Every incident type therefore appears several times at different traffic levels.

### 2.3 Primary method: windowed PCMCI+

- **Algorithm:** PCMCI+ (`tigramite`), which finds both lagged and contemporaneous links. The
  conditional-independence test is `ParCorr` (linear partial correlation).
- **Lags:** `tau_min = 0`, `tau_max = 1`. This is the true maximum lag; `tau_max = 2` only
  adds tests and costs about 0.04 F1 (§2.6).
- **Significance:** `pc_alpha = 0.05`.
- **Sliding windows:** 1440 steps (one diurnal cycle) with step 720 (50 % overlap), giving 5
  windows over the benchmark. Each window is discovered independently. A lagged link
  `(i, j, τ)` is kept if it is found in at least `min_support = 0.5` of the windows where both
  `i` and `j` vary. Its orientation is the majority vote among those windows. Frequencies are
  returned as edge-stability scores.
- **Event regimes (optional, off by default):** each event window, padded by 60 steps
  before and 120 after (overlaps merged), is discovered as an extra group of windows. A link
  is kept if it reaches `min_support` in either group. This recovers threshold effects that
  only exist during incidents, such as `memory_util → gc_pause_ms`, but it adds more false
  positives than it fixes (§2.6).

**Events as quasi-interventions.** Deploys, config pushes and traffic spikes are set by
operators or the outside world, not by the metrics, so they act like interventions. They are
used in three ways:

1. **Background knowledge.** Event columns are exogenous: no link may point into an event, at
   any lag. The `outage` flag is a computed outcome, so it is a sink with no outgoing links.
   No link points backwards in time. These are passed to PCMCI+ as `link_assumptions`, so its
   orientation rules propagate them. For example, `deploy → cpu_util — api_latency_ms`, with
   `deploy` not adjacent to `api_latency_ms`, orients `cpu_util → api_latency_ms`.
2. **Regime orientation.** A contemporaneous link that PCMCI+ leaves unoriented (`o-o`) or
   conflicting (`x-x`) is oriented `X → Y` when some event is an ancestor of `X` but not of
   `Y` in the discovered graph. Shifting a cause moves its effect, but not the other way
   round.
3. **Lag asymmetry.** If neither rule applies, the link is oriented towards the variable
   that is better predicted by the other's past: compare `|ρ(X[t-1], Y[t] | Y[t-1])|` with
   `|ρ(Y[t-1], X[t] | X[t-1])|`.

### 2.4 Baselines

Both baselines use the same windows, preprocessing, `alpha` and `tau_max` as PCMCI+.

- **PC** (`causal-learn`): Fisher-z test on a lag-embedded matrix `[V[t-τ] … V[t]]` with
  `τ ≤ tau_max`. Background knowledge puts each lag in its own temporal tier, so no edge points
  from the present into the past, and forbids edges into events and out of the outcome.
  Because the matrix is embedded, PC also recovers lags.
- **Lagged regression (Granger):** for each target `Y`, ordinary least squares of `Y[t]` on
  the lags 1…`tau_max` of every variable. Each candidate `X` is tested with an F-test of
  excluding all of its lags, with a Bonferroni correction over candidates. It finds only
  lagged links, so contemporaneous effects show up only through persistence.

### 2.5 Evaluation against ground truth

The discovered graph is compared with §1.3 at two levels. Self-lags are excluded from both.

**Summary graph** (lags collapsed; `X → Y` if any `X[t-τ] → Y[t]`):

- *Skeleton* precision / recall / F1 over undirected adjacencies.
- *Directed* precision / recall / F1. A predicted `X → Y` is a true positive only if the
  truth has `X → Y`. Unoriented predicted edges count as predicted in neither direction,
  which lowers recall. **The headline "graph F1" is the directed summary F1.**
- *Orientation accuracy*: the share of correctly found adjacencies whose direction is right.
- *SHD* (structural Hamming distance): missing edges + extra edges + wrongly oriented or
  unoriented edges, each counted once.

**Lag-resolved:** precision / recall / F1 over `(parent, child, lag)` triples, lags 0…`tau_max`.

**Confounder check** (`traffic_rps`):

- *child recall*: the share of the true children of `traffic_rps` (`cpu_util`,
  `cache_hit_rate`, `db_connections`, `api_latency_ms`) recovered with the correct direction.
- *spurious sibling edges*: predicted edges between pairs of those children that the truth
  does not contain, i.e. associations that only exist through the confounder. The truth
  contains `cpu_util → api_latency_ms` and `cache_hit_rate → db_connections`; the other
  sibling pairs should come out empty.
- *no reversal*: no predicted edge points into `traffic_rps` from a metric.

### 2.6 Results

Benchmark (§2.2) using the defaults of §2.3: `ParCorr`, `tau_max = 1`, `alpha = 0.05`,
log-skewed preprocessing, 1440/720 windows, `min_support = 0.5`, no event regimes.
Reproduce with `causaltwin.discovery.run_benchmark(seed=...)`.

**Headline (seed 42 = `settings.random_seed`): directed graph F1 = 0.70** (precision 0.64,
recall 0.78). Skeleton F1 is 0.70, lag-resolved F1 0.70, orientation accuracy 1.00, SHD 12.

Mean directed F1 over seeds 42 / 7 / 2026:

| Method | Default settings | Initial settings (`tau_max=2`, `alpha=0.01`, no log) |
|---|---|---|
| **PCMCI+** | **0.657** (0.70 / 0.62 / 0.65) | 0.585 |
| PC (lag-embedded) | 0.487 (0.31 / 0.56 / 0.59) | 0.421 |
| Lagged regression | 0.518 (0.39 / 0.59 / 0.58) | 0.516 |

PCMCI+ variants (mean directed F1, same seeds): `tau_max = 2` 0.616, `alpha = 0.01` 0.615,
with event regimes 0.616. `RobustParCorr` (rank-based) scored 0.43–0.59 on seed 42 and was
3–5× slower, so it is available (`ci_test="robust_parcorr"`) but not the default.

**Confounder (`traffic_rps`), seed 42:** no spurious sibling edges and no edge points into
`traffic_rps` from a metric. That is, the CPU ↔ DB-pool association that exists only through
traffic is correctly explained away. Child recall is 0.50: `traffic_rps → cpu_util` and
`traffic_rps → db_connections` are recovered. Two are missed: `→ cache_hit_rate` (true effect
≈ 0.03 against noise 0.01) and the direct `→ api_latency_ms`, which is absorbed by the
mediated paths.

**What is still wrong, seed 42.**

- *Missed:* `cpu_util → api_latency_ms` (active only above 70 % CPU) and
  `db_connections → error_rate` (active only above 90 % pool use). Both are threshold effects
  that a linear test cannot see outside incidents.
- *Extra:* five of the eight extra edges are `traffic_spike → X` shortcuts to grandchildren
  (`cpu_util`, `api_latency_ms`, `db_latency_ms`, `error_rate`, `outage`). During a spike, CPU
  and the DB pool saturate at their 100 % clip, so `traffic_rps` no longer screens the spike
  off from its downstream effects. These edges are still causally meaningful: the event does
  drive those metrics, just through mediators.

These limits define the work for later phases: a nonlinear effect model in Phase 4, and
treating event → metric shortcuts as mediated effects when ranking root causes.

## 3. Learned structural model and what-if simulation (Phase 3)

Phase 2 gives a graph; Phase 3 turns it into a model that can answer `do()` questions,
without access to the simulator's equations. Code: `backend/causaltwin/model/`,
`backend/causaltwin/discovery/fusion.py` and `backend/causaltwin/api/`.

### 3.1 Per-node structural equations

For every non-event variable `Y`, the learned structural equation is

```
Y[t] = f_Y( { X[t-τ] : (X, τ) ∈ parents(Y) } ) + ε_Y[t]
```

- **Parents** are the discovered links into `Y`, at their discovered lags. This includes `Y`'s
  own past when discovery found a self-lag, plus contemporaneous parents. The outcome never
  gets a self-lag, because it is a per-minute SLO rule on metrics, not a persistent state. An
  outage self-lag would let the classifier simply carry its starting state forward.
- **Self-lag refinement** (default on): discovery's linear test leaves spurious self-lags
  wherever a nonlinear parent makes the residuals autocorrelated. For example,
  `gc_pause_ms ∝ memory_util²` keeps a `gc_pause_ms[t-1]` link. In a rollout such a self-lag
  absorbs the parent's effect, so `do(deploy=0)` never reaches GC. For every node with both
  a self-lag and cross-variable parents, the model is refit on the first 75 % of the series
  without the self-lag. If held-out skill on the last 25 % (R², or Brier skill for the outcome)
  stays within `0.02` of the full model, the self-lag is dropped. Only self-lags are tested:
  under one-step prediction a variable's own past nearly always looks useful, so applying the
  same test to every parent removed true parents (tried, §3.6). Pruned links are reported.
- **Regressor:**
  - `gbm_linear` (default): LightGBM boosted trees with a linear model in each leaf. They
    capture thresholds and saturation, and unlike plain trees they extrapolate past the
    training range.
  - `gbm`: plain LightGBM trees.
  - `linear`: ridge regression.
  
  All of them are single-threaded and deterministic, seeded from `settings.random_seed`.
- **Data:** the model is fit on the native, untransformed scale, so predictions are in real
  units (ms, %, req/s).
- **Bounds:** each prediction is clipped to the range observed in training.
- **Noise:** `ε_Y` is the empirical in-sample residual distribution. Rollouts resample it with
  a seeded generator.
- **Outcome:** `outage` is binary, so `f_outage` is a classifier, and the model reports
  `P(outage[t] | parents)` rather than a sampled value.
- **Root variables:** a variable with no discovered parents, and every event, is exogenous.
  In a rollout it is replayed from a *context* series unless it is intervened on.
- **Evaluation order:** within a time step, nodes are evaluated in the topological order of
  the contemporaneous links. If aggregation left a contemporaneous cycle, the weakest link
  (lowest support, then smallest |strength|) is dropped until the graph is acyclic, and the
  dropped links are reported.

Fit quality is reported per node (in-sample R², or AUC for the outcome).

### 3.2 Forward `do()` rollout

`rollout(context, interventions, start, end, n_runs, seed)`:

1. Rows before `start` are copied from the context. They supply the lag history.
2. For `t = start … end-1`, every node is computed in the evaluation order:
   - If an intervention on the node is active at `t`, the node is set to the forced value.
     Its equation is ignored, which cuts every incoming edge.
   - Otherwise, an exogenous node takes its context value.
   - Otherwise, the node gets `f_Y(parents)` plus a resampled residual, clipped to its bounds.
     Parents are read from the *simulated* values, so effects propagate forward across time
     steps through the lagged links.
3. `n_runs` Monte-Carlo runs are vectorised. All residual draws, one per node, step and
   run, are made up front from `default_rng(seed)` in a fixed node order. Skipping an
   intervened node therefore does not shift anyone else's noise.

**Failure probability:** `P(outage)` over a window is the mean of the predicted
`P(outage[t])` over runs and steps in that window. This matches the ground-truth definition
of §1.5. Both the observational and the intervened rollout share the same context and
residual draws, so their difference isolates the intervention.

### 3.3 Graph fusion and stability

`fuse(graphs, min_support)` combines several discovered graphs: different seeds, different
time spans, or different methods.

- A summary edge `X → Y` is kept if its pair is adjacent in at least `min_support` of the
  graphs.
- Its direction is the majority vote across those graphs.
- Its lag is the most frequent one.
- Its **stability** is the share of graphs that contain it.

Stability is reported per edge and is also used to break contemporaneous cycles (§3.1).

### 3.4 Evaluation against the ground-truth simulator

**Graph:** the PCMCI+ graph discovered in Phase 2 (seed 42, the 3-day benchmark). Nothing
about the true equations is used.

**Training history:** `random_scenario(42, n_steps=10080, n_events=40)`, i.e. 7 simulated
days of incidents. The 3-day discovery series is too thin for fitting equations. It only
contains config pushes up to magnitude 0.62 and deploys up to 0.85, while the test incidents
use 1.0. (Both are reported in §3.6.)

**Test cases:** the four incident scenarios of §1.7, crossed with the interventions of the §1.8
table, 14 cases in all. These scenarios are not in the training series.

**Procedure for each case:**

- **Truth:** `simulator.intervention_effect(scenario, do, seed, n_runs)`, i.e. the actual
  observed and intervened `P(outage)` over the incident window.
- **Learned:** run 0 of the observational simulation is the context, which supplies the
  events and the exogenous roots. The learned model is rolled out observationally and under
  `do()` over `[window_start - 60, window_end)`. `P(outage)` is measured on the incident
  window.

**Reported errors:**

| Metric | Definition |
|---|---|
| `abs_error_do` | \|P̂(outage \| do) − P(outage \| do)\| |
| `abs_error_effect` | \|Δ̂ − Δ\|, where Δ = P(outage) − P(outage \| do) |
| direction accuracy | share of cases where the learned effect has the right sign; a \|Δ\| below 0.02 counts as "no effect" |
| `latency_mae` | mean absolute error of the mean `api_latency_ms` trajectory under `do()`, in ms |

Every summary is the mean over the 14 cases, together with `mae_p_observed`, the calibration
error of the observational `P(outage)`. Two references separate graph error from
function-fitting error:

- the same pipeline with the **true parents** (oracle graph);
- the **linear** regressor instead of trees.

### 3.5 API

All routes are under `/api` (FastAPI). Discoveries and fitted models are kept in an
in-memory store, addressed by short ids.

| Method & path | Purpose |
|---|---|
| `GET /health` | service status |
| `GET /scenarios` | built-in scenarios with events and incident windows |
| `GET /graph/truth` | ground-truth variables and lagged edges |
| `POST /discovery` | run discovery on a simulated benchmark (`seed`, `n_steps`, `n_events`, discovery config); returns id, graph and evaluation |
| `GET /discovery/{id}` | discovered graph and its evaluation |
| `GET /discovery/{id}/stability` | links sorted by stability (support) |
| `POST /graph/fuse` | fuse several discoveries (`ids`, `min_support`); returns the fused graph, its evaluation and per-edge stability |
| `POST /model` | fit a structural model on a discovery's graph (`discovery_id`, `regressor`, `train_steps` default 10080, `train_events` default 40; `train_steps: null` reuses the discovery data) |
| `GET /model/{id}` | parents and fit quality per node |
| `POST /whatif` | `do()` on a fitted model for a scenario (`model_id`, `scenario`, `interventions`, `n_runs`, `seed`, `window`, `compare_truth`); returns observed and intervened `P(outage)`, mean trajectories and, optionally, the ground-truth answer |
| `POST /recommend` | (Phase 4) smallest intervention at decision time for a scenario or seeded incident (`model_id`, `scenario`, `incident_seed`, `target`, `detection_delay`, `compare_naive`); `judge = true` adds ground-truth verdicts for evaluation only |

Request and response bodies are Pydantic models, listed in `api/schemas.py`. Errors return
`404` for an unknown id and `422` for an invalid variable or scenario.

### 3.6 Results

Settings: 14 cases, 50 runs, seed 42, `P(outage)` on each incident window. The learned graph
is the Phase 2 seed-42 graph. Reproduce with
`causaltwin.model.compare_to_truth(StructuralModel.fit(frame, graph))`.

| Model | Calibration MAE (observed) | MAE P(outage \| do) | MAE effect | Direction accuracy | Latency MAE (ms) |
|---|---|---|---|---|---|
| **Learned graph, `gbm_linear`, refinement, 7-day history (default)** | 0.171 | 0.317 | **0.334** | **0.79** (11/14) | **30.2** |
| Learned graph, same, without refinement | 0.186 | 0.323 | 0.398 | 0.64 | 30.1 |
| Learned graph, 3-day history | 0.353 | 0.104 | 0.356 | 0.36 | 32.8 |
| Learned graph, `linear` | 0.421 | 0.115 | 0.364 | 0.50 | 82.6 |
| *Oracle: true parents, `gbm_linear`, 7-day history* | 0.191 | 0.070 | 0.133 | 0.86 | 35.8 |

Development sweeps at 20 runs: plain `gbm` trees with the 7-day history reached MAE
P(outage | do) of 0.79, because they flatten out above the training range. The fused
unanimous graph (§3.3), despite precision 0.92, got only 0.14 direction accuracy: it drops
edges the simulation needs, such as the outcome's parents.

Per-case results of the default learned model (truth and learned, observed → under `do()`):

| Scenario | Intervention | Truth | Learned | \|Δ̂ − Δ\| | Direction |
|---|---|---|---|---|---|
| bad_deploy | do(deploy=0) | 0.268 → 0.000 | 0.467 → 0.013 | 0.186 | ✓ |
| bad_deploy | do(memory_util=55) | 0.268 → 0.000 | 0.467 → 0.012 | 0.187 | ✓ |
| bad_deploy | do(gc_pause_ms=10) | 0.268 → 0.000 | 0.467 → 0.065 | 0.135 | ✓ |
| bad_deploy | do(cpu_util=50) | 0.268 → 0.255 | 0.467 → 0.467 | 0.012 | ✓ |
| bad_deploy | do(db_connections=60) | 0.268 → 0.294 | 0.467 → 0.665 | 0.171 | ✓ |
| config_push | do(config_push=0) | 0.723 → 0.000 | 0.681 → 0.013 | 0.055 | ✓ |
| config_push | do(cache_hit_rate=0.9) | 0.723 → 0.000 | 0.681 → 0.120 | 0.163 | ✓ |
| config_push | do(db_connections=60) | 0.723 → 0.000 | 0.681 → 0.823 | 0.865 | ✗ |
| traffic_spike | do(traffic_spike=0) | 0.734 → 0.000 | 0.395 → 0.013 | 0.352 | ✓ |
| traffic_spike | do(db_connections=60) | 0.734 → 0.000 | 0.395 → 0.890 | 1.229 | ✗ |
| traffic_spike | do(cpu_util=50) | 0.734 → 0.734 | 0.395 → 0.395 | 0.000 | ✓ |
| compound | do(config_push=0) | 0.395 → 0.000 | 0.477 → 0.245 | 0.163 | ✓ |
| compound | do(traffic_spike=0) | 0.395 → 0.000 | 0.477 → 0.423 | 0.341 | ✓ |
| compound | do(db_connections=60) | 0.395 → 0.000 | 0.477 → 0.899 | 0.817 | ✗ |

**Reading the results**

- **Root-cause fixes are ranked correctly.** For every incident, the learned model predicts
  that removing the causing event (`do(deploy=0)`, `do(config_push=0)`,
  `do(traffic_spike=0)`) brings `P(outage)` near zero (≤ 0.013), as the truth does. It also
  predicts that scaling CPU does nothing, in both the deploy and the spike incidents.
  Mediator fixes (`memory_util`, `gc_pause_ms`, `cache_hit_rate`) also come out large and in
  the right direction.
- **One failure mode accounts for the three wrong directions: `do(db_connections=60)`.** The
  learned model says freezing the DB pool *raises* outages. Two discovery errors carry over:
  - discovery missed `db_connections → error_rate`, so freezing the pool does not cut the
    path to errors;
  - discovery added shortcuts (`config_push → db_latency_ms`, `traffic_spike → error_rate`),
    so the events still reach errors around the frozen pool.
  
  Under the intervention, the DB-latency equation also sees a combination (pool at 60 % while
  the config push is active) that never occurs in training. The oracle model gets these cases
  right, which places the error in the graph, not in the function fitting.
- **Levels are less reliable than rankings.** The observational calibration error is 0.17. For
  example, the bad deploy is predicted at 0.47 against a true 0.27, and the traffic spike at
  0.40 against 0.73. Effects should therefore be read comparatively ("which fix helps most"),
  which is how Phase 5 uses them.
- **History matters more than regressor choice.** With the 3-day history, the incidents in
  the test scenarios exceed anything seen in training, and direction accuracy falls to 0.36.
  Its low MAE on P(outage | do), 0.104, is misleading: it predicts almost no outages in any
  case, which is close to the truth for the many interventions that do work.

## 4. Recommendation engine and the Correlation Trap (Phase 4)

Code: `backend/causaltwin/recommend/` (levers, optimizer, Intervention Court) and
`backend/causaltwin/baseline/` (XGBoost + SHAP).

### 4.1 Levers, feasibility and cost

Only *actionable* variables can be intervened on. Symptoms (`db_latency_ms`,
`api_latency_ms`, `error_rate`, `outage`) cannot be set directly. Each lever has a feasible
range and a base cost that reflects how disruptive the action is.

| Lever | Operational action | Feasible `do()` values | Base cost |
|---|---|---|---|
| `deploy` | roll back the release | 0 | 1.0 |
| `config_push` | revert the config | 0 | 1.0 |
| `traffic_spike` | shed or rate-limit the burst | 0 | 3.0 |
| `traffic_rps` | cap incoming traffic | 200 – 600 req/s | 3.0 |
| `cpu_util` | scale out the API tier | 30 – 70 % | 1.5 |
| `memory_util` | restart pods / raise heap | 45 – 70 % | 1.5 |
| `gc_pause_ms` | tune the GC | 5 – 40 ms | 2.0 |
| `cache_hit_rate` | warm the cache / raise TTL | 0.85 – 0.95 | 1.5 |
| `db_connections` | grow the DB pool | 30 – 80 % | 1.5 |

**Decision time.** A recommendation is made at the decision time
`t_d = incident start + detection_delay` (default 5 minutes). Only telemetry observed before
`t_d` is used. `optimizer.known_at` replaces every later row by the last observed one
(persistence), so values after `t_d` cannot influence the decision. In particular, events are
assumed to continue, since when they end is unknown. Interventions are applied from `t_d` to the
end of the incident window, and risk is measured over that same span.

The **magnitude** of `do(X = x)` is how far it moves `X` from where the incident put it:
`|x − x̄| / (hi − lo)`. Here `x̄` is the mean of `X` over the 15 minutes before `t_d`. For an
event lever, the magnitude is the share of the event's magnitude that is removed.

**Cost** = `base_cost × (1 + magnitude)`.

### 4.2 Minimal-intervention optimizer (causal recommender)

```
minimise   cost(do)
subject to R̂(do) ≤ target            (default target = 0.05)
over       single-lever interventions on a feasibility grid, refined by bisection
```

- `R̂(do)` is the learned model's `P(outage)` over `[t_d, incident end)` (§3.2). It is
  estimated with `n_runs` Monte-Carlo runs from the context as known at `t_d`.
- **Grid:** event levers have one candidate, `do(E = 0)`. Continuous levers have 6 evenly
  spaced feasible values.
- **Batching:** every candidate is simulated in one batched rollout. Candidates and runs
  share a single array axis, and all candidates use the same residual draws, so they are
  compared with common random numbers.
- **Refinement:** for each continuous lever that meets the target, the gentlest feasible
  setting is found by bisecting between the last failing and the first passing grid value,
  in 3 rounds. In each round the midpoints of all levers are evaluated together in one
  batched rollout. Lanes are independent, so this gives the same numbers as refining one
  lever at a time.
- **Fallback:** if no single lever meets the target, the two most risk-reducing levers are
  tried together. If that still fails, the recommendation is the lowest-risk candidate,
  flagged `meets_target = false`.

The output gives: the lever, the recommended setting, the action, magnitude and cost,
predicted risk before and after, whether the target is met, and the ranked alternatives
(every evaluated candidate with its predicted risk and cost).

### 4.3 Naive predictive baseline (XGBoost + SHAP)

This is what a correlation-based AIOps tool would do.

1. **Fit:** an `XGBClassifier` (deterministic, seeded) predicts `outage[t]` from every other
   variable at `t`, on the same 7-day training history as the causal model.
2. **Explain:** run `shap.TreeExplainer` over the incident minutes observed before `t_d`, and
   rank features by mean |SHAP|.
3. **Act:** take the highest-ranked *actionable* feature, using the same lever catalog as the
   causal recommender. Symptoms are skipped because they cannot be set directly. Set that
   feature to its healthy level, i.e. its median over non-outage training minutes, clipped to
   the lever's feasible range. For an event lever, healthy means 0.

The baseline never simulates an intervention. It assumes that moving the most predictive
feature back to normal removes the outage. This is the **Correlation Trap**: features that
are predictive only because they share a cause with the outage look like levers but aren't.
`cpu_util` is the obvious example, since it is driven by the same traffic that saturates the
DB pool.

### 4.4 Intervention Court: N-seed evaluation in the true simulator

Each recommendation is judged by what it actually does in the ground-truth simulator.

**Incidents.** For each of `bad_deploy`, `config_push`, `traffic_spike` and `compound`, and
each seed `s = settings.random_seed + i` (`i < N`), `make_incident(scenario, s)` jitters
the template:

- every event's magnitude is scaled by `U(0.8, 1.0)`;
- every event is shifted by up to ±60 minutes (all events in a scenario move together);
- the simulator noise uses seed `s`.

The default is `N = 10`, so 40 incidents.

**Procedure for each incident:**

1. **Decide:** the observational run 0 of the incident is the telemetry the recommenders see,
   cut off at `t_d`. Each recommender proposes one intervention, applied over
   `[t_d, incident end)`.
2. **Judge:** only after both recommendations are fixed, the true simulator is run with
   `n_runs = 30` and the same seed, without any action and with each proposed intervention.
   The true `P(outage)` is measured over `[t_d, incident end)`.

**Isolation.** Neither recommender ever reads the simulator's equations, noise, hidden state
or intervention outcomes; `recommend/optimizer.py` and `baseline/` do not import the
simulator. The true simulator is used in only two places:

- `court.judge`, after the decision has been made;
- `POST /recommend`, and only when `judge = true` is requested for evaluation.

Tests check that scrambling every telemetry row from `t_d` onwards leaves both
recommendations unchanged.

**Verdicts:**

| Verdict | Condition on the true outcome |
|---|---|
| **prevented** | true `P(outage \| do) ≤ target` (0.05) |
| **mitigated** | true risk reduced by ≥ 50 % but still above target |
| **trap** | true risk reduced by < 0.02 (no effect) or increased |
| ineffective | everything else |
| no_incident | without any action, the true `P(outage)` over `[t_d, incident end)` is ≤ target (0.05): nothing to prevent. Excluded from all rates and reported separately |

**Reported per method:** prevention rate, mean true risk reduction (absolute and relative),
trap rate, mean cost, and the share of recommendations aimed at the true root-cause lever.
All of these are also broken down per scenario.

### 4.5 Results

The run: `N = 10` seeds (42–51) × 4 scenarios = **40 incidents**, using the decision-time
protocol of §4.1 with a detection delay of 5 minutes. The learned model uses the Phase 2
graph and the 7-day history (§3.6), and judging uses 30 true-simulator runs per arm.

Four mild bad deploys never breached the target without action, so they are `no_incident`,
leaving **36 evaluated incidents**. Full numbers, including per-scenario counts, are in
`docs/evaluation.md` and `evaluation/court_report.json`. `make eval` regenerates the report,
and two consecutive runs are byte-identical.

| | Causal optimizer | Naive XGBoost + SHAP |
|---|---|---|
| **Prevented** (true risk ≤ 0.05) | **36 / 36 (100 %)** | 22 / 36 (61 %) |
| **Trap** (no effect or worse) | **0 %** | 39 % |
| Mean true risk reduction | **0.516** (100 % relative) | 0.351 (61 %) |
| Acts on a true root cause | 44 % | 0 % |
| Mean cost | 1.98 | 1.79 |

**How the trap shows up.**

- **Rankings are the same whatever the cause.** The top SHAP feature is always `error_rate`,
  a symptom the baseline has to skip. The next actionable features are `cache_hit_rate` and
  `cpu_util`.
- **In a bad deploy,** the baseline warms a cache that is already healthy, a no-op in 6/6.
  The real mechanism, memory → GC → latency, never ranks high enough to be chosen.
- **In a config push,** it mostly scales CPU (8/10 traps). CPU is predictive of outages in
  general because traffic drives both, but it is not on this incident's causal path.
- **It succeeds** only where its favourite lever happens to be causal: warming the cache
  fixes the DB-bound traffic spike and compound incidents (10/10 each).

**What the causal optimizer chooses.** It always finds an intervention that truly works.

- **Bad deploy:** it rolls back every time.
- **DB-bound incidents:** for config push, traffic spike and compound, it often prefers a
  small DB-pool change (20/36 overall). This is cheaper than reverting the config or
  shedding traffic, because 5 minutes in the pool is still far from saturated.
- **Root-cause rate:** that preference is why it acts on a root cause only 44 % of the time.
  "Smallest sufficient fix" and "root cause" are different objectives.
- **Pool setting:** the optimizer picks low utilisations, where the learned model and the
  truth agree. Phase 3 showed the learned model is wrong about `do(db_connections = 60)`.

**Look-ahead removed.** The first Phase 4 run let both recommenders read the whole incident
window. It gave causal 100 % / 0 % traps against naive 44 % / 56 %. With the decision-time
cutoff, the causal result is unchanged. The naive baseline improves to 61 %, mainly because
its early-incident SHAP ranking favours the cache in compound incidents.

**Caveats.**

- The baseline is deliberately the common "predict, explain, act on the top actionable
  feature" pattern. A human reading its SHAP ranking with domain knowledge could do better.
- All incidents are variants of four templates from one simulator.
- The detection delay is fixed at 5 minutes.
- The causal recommender relies on the learned model's risk estimates. Their calibration is
  imperfect (§3.6), but the comparisons it makes between candidates held up in every judged
  case here.

## 5. Confidence layer and drift handling (Phase 5)

Code: `backend/causaltwin/confidence/`, plus a regime-switch hook in the simulator and API
routes. Everything is seeded from `settings.random_seed`.

### 5.1 Bootstrap edge stability

Window support (§2.3) says how often an edge appears across time. Bootstrap stability says how
much it depends on the particular sample.

- **Resamples:** `B` random *contiguous* subsamples (default `B = 20`), each 60 % of the
  series long, with start points drawn from `default_rng(seed)`. Contiguous blocks keep the
  autocorrelation and lag structure intact. A moving-block bootstrap would create seams where
  lag-1 links between unrelated blocks look real.
- **Discovery:** each subsample is discovered with the same PCMCI+ settings, on the whole
  subsample without windowing.
- **Per summary edge `X → Y`, reported:**
  - `stability`: the share of resamples containing the adjacency;
  - `direction_agreement`: the share of those in which it points `X → Y`;
  - `lag_mode`: the most common lag;
  - `confidence`: **high** (stability ≥ 0.8 and direction agreement ≥ 0.8), **medium**
    (stability ≥ 0.5), or **low**.
- **Annotation:** edges of the original graph that never appear in a resample get stability 0.
- **Calibration check:** against the ground truth, report the precision of the discovered
  edges in each confidence band. High-confidence edges should be right more often.

### 5.2 Effect uncertainty intervals

A `do()` prediction (§3.2) has two sources of uncertainty:

1. **Aleatoric:** the Monte-Carlo spread over runs, i.e. the process noise.
2. **Epistemic:** uncertainty in the fitted equations.

**Ensemble.** `K` structural models (default 5) are fitted on the same graph, each on a random
contiguous 80 % subsample of the training history (seeded).

**Per member:** each member gives a paired effect
`Δ_k = P̂_k(outage) − P̂_k(outage | do)`, computed with common random numbers.

**Effect interval.** The full model's `Δ` is the point estimate. The interval combines the
member spread and the Monte-Carlo standard error:

```
interval = Δ ± q · sqrt( var_k(Δ_k) + se_MC² )      q = 1.96 for 95 %
```

The interval is centred on the full model's estimate, so it always contains the reported
effect. It is clipped to `[-1, 1]`. The same construction gives an interval for
`P(outage | do)` itself, clipped to `[0, 1]`.

**Graph uncertainty (option).** `ModelEnsemble.fit(..., graphs=...)` gives each member a
different graph, for example the bootstrap graphs of §5.1. This makes structural uncertainty
part of the interval. It is not the default; see §5.5 for why.

**Reported:** the point estimate, the interval, the member effects, and whether the interval
excludes zero (a "significant" effect).

**Coverage** is evaluated on the 14 cases of §3.4: does the interval contain the true effect?

### 5.3 Refutation diagnostics (DoWhy)

Every directed edge `X →(τ) Y` of a graph can be treated as a causal claim and tested.

**Data.** A cross-section of time steps `t`:

- the treatment is `X[t−τ]`;
- the outcome is `Y[t]`;
- the common causes are the other discovered parents of `Y` and the parents of `X`, aligned
  in time. The `Y[t−1]` lag is always included.

**Estimate:** DoWhy `backdoor.linear_regression` on z-scored data, in standard-deviation units.

**Refuters** (each with 20 simulations and a fixed seed):

| Test | What it does | Pass if |
|---|---|---|
| `placebo_treatment` | replaces `X` with a random permutation | placebo effect ≈ 0: \|new\| ≤ 0.1·\|est\| + 0.02 |
| `random_common_cause` | adds an independent random confounder | estimate stable: \|new − est\| ≤ 0.1·\|est\| + 0.02 |
| `data_subset` | re-estimates on random 80 % subsets | estimate stable: \|new − est\| ≤ 0.2·\|est\| + 0.02 |

DoWhy's own p-value is recorded next to each test. Pass/fail uses the explicit effect-size
criteria above, because its p-values have different meanings for different refuters.

**Edge verdict:**

- **robust**: all tests pass;
- **fragile**: at least one test fails;
- **inconclusive**: the edge cannot be refuted cleanly. This covers:
  - a treatment that is constant (an event that never fires in the data);
  - fewer than 50 usable rows;
  - an estimate with *no detectable effect*: not significant (DoWhy's significance test
    gives p ≥ 0.05) or effectively zero (|est| < 0.02 sd). There is nothing to refute, and
    the relative criteria would be meaningless;
  - any estimation or refutation error.
  
  An inconclusive result records the reason rather than failing the run.

These refutations check that an edge's *estimated association* is robust: it is not an
artefact of the particular sample, and adding noise confounders does not change it. They
cannot rule out unobserved confounding, and a linear estimator can understate threshold
effects. A "fragile" or "inconclusive" verdict therefore lowers confidence in an edge without
proving the edge is false.

### 5.4 Regime changes, drift detection and re-learning

**Injected regime change.** `simulate(..., regimes=[(T, params_B)])` switches the structural
equations to `params_B` from step `T` on. The default shift used in the evaluation, called
*"cache bypass + CPU-bound DB driver"*, changes the topology:

- **removed:** `config_push → cache_hit_rate`, because the TTL config no longer matters
  (`cache_config = 0`);
- **added:** `cpu_util → db_connections`, because the new DB driver holds connections while
  CPU-bound (`db_per_cpu = 0.4`, 0 by default, so the original ground truth is unchanged).

`simulator.truth_edges(params)` returns the effective ground-truth edges for a parameter set.

**Detector: mechanism residual drift.**

- The fitted structural model is the reference. For each node it gives one-step residuals,
  computed from observed parents.
- **Reference:** the first 1440 steps of the monitored stream (a burn-in assumed stable).
  Using fresh data rather than the training residuals avoids the optimism of in-sample
  residuals.
- **Windows:** the rest of the stream is scanned in windows of 720 steps with step 360. In
  every window, each node's residuals are compared with the reference using:
  - a two-sample Kolmogorov–Smirnov test;
  - the robust shift `|median_w − median_ref| / (1.4826 · MAD_ref)`.
- **Flag:** a node is flagged in a window if the KS p-value is below `0.01 / n_nodes`
  (Bonferroni) **and** the robust shift is at least 1.0.
  - Why the median: incidents move a node's residual *mean* by 0.6–1.5 sd for a window or
    two, but they cover only a minority of a window's minutes, so they barely move the
    median.
  - A changed mechanism moves *every* minute. A first version that used the mean shift
    (≥ 0.5 sd) raised false alarms on every control stream it was tried on.
- **Drift:** drift is declared when a node is flagged in **2 consecutive windows**.
- **Change point:** refined by the best single mean-change split of the most-shifted node's
  residuals.
  - **Segment:** the split runs over a segment that starts one full window before the first
    flagged window. That start may lie inside the reference period, so the segment always
    contains pre-change data.
  - **Bug found in Phase 6:** the segment used to be clamped at the end of the reference
    period. A shift exactly at that boundary was then placed arbitrarily, 13 hours late in
    one dashboard run.
  - **Regression test:** a shift at the reference boundary is located within 30 minutes.
- **Changed mechanisms:** the nodes flagged in the confirming windows are reported as the
  changed mechanisms.
- **Limit:** a change that only shows *during* rare events is not detected by this residual
  test, because it alters only a few minutes. In the default shift, `config_push` no longer
  affecting the cache is such a change.

**Re-learning.** On drift, discovery and model fitting are rerun on the post-change data from
the estimated change point. If there are fewer than 1440 steps, the re-learn waits until there
are. The report gives:

- the status: `stable`, `drift_detected` or `relearned`;
- the change point and detection delay;
- the changed nodes;
- the edges added and removed relative to the reference graph;
- the old and new graph F1 against the post-change ground truth.

**Evaluation.**

1. *Shift stream:* 3 days in regime A followed by 3 days in regime B, with random incidents,
   switching at `T = 4320`. Detection delay, changed nodes and graph F1 are measured before and
   after re-learning.
2. *Control stream:* 6 days in regime A with no shift, which must raise **no** drift alarm.

### 5.5 Results

All numbers come from `make eval-confidence`, which writes
`evaluation/confidence_report.json`: seed 42, the Phase 2 graph and the 7-day training
history.

**Bootstrap stability** (B = 20 subsamples, each 60 % of the 3-day benchmark). The 22 edges
of the Phase 2 graph, by band, against the ground truth:

| Band | Edges | Correct | Precision |
|---|---|---|---|
| high | 15 | 10 | 0.67 |
| medium | 4 | 1 | 0.25 |
| low | 3 | 3 | **1.00** |

Stability measures *sampling* robustness, not correctness, and here the two diverge.

- **Stable but wrong:** the false edges are systematic artefacts of the linear test, such as
  `config_push → db_latency_ms` and `traffic_spike → db_latency_ms` / `→ api_latency_ms`.
  They reappear in every resample.
- **Unstable but right:** the three low-stability edges are all true threshold effects:
  `memory_util → gc_pause_ms`, `api_latency_ms → error_rate` and `api_latency_ms → outage`.
  They are only detectable in subsamples that contain a strong incident.

Stability is therefore reported as one signal among several, not as a correctness score.

**Refutation** (DoWhy, 20 simulations per test, every directed edge):

| | Robust | Fragile | Inconclusive |
|---|---|---|---|
| True edges (14) | **14** | 0 | 0 |
| False edges (8) | 6 | 0 | **2** |

- **True edges:** no true edge was refuted.
- **False edges caught (2):** `traffic_spike → cpu_util` and `config_push → db_connections`
  come out *inconclusive*. With the discovered parents adjusted for, they have no
  detectable effect left (p = 0.57 and 0.36). Both are fully mediated.
- **False edges missed (6):** they survive because each carries a real, nonlinear, mediated
  effect that linear adjustment cannot screen off.

This matches the stated limit: refuters test robustness of an estimate, not the absence of
confounding or mediation.

**Effect intervals** (ensemble K = 5, 30 runs, 95 %, the 14 cases of §3.4):

| | Coverage of the true effect | Direction correct | Significant | Mean width |
|---|---|---|---|---|
| Parameter ensemble (default) | **7 / 14** | 11 / 14 | 9 / 14 | 0.35 |
| + bootstrap graphs (5 graphs) | 3 / 14 | 11 / 14 | — | 0.20 |

- **Wrong-direction cases:** none of the three wrong-direction cases (`do(db_connections=60)`,
  §3.6) is covered. Two of them are even "significant".
- **Collapsed intervals:** where the learned graph has no path from the lever (e.g.
  `do(cpu_util = 50)`), every member predicts exactly 0 and the interval collapses to [0, 0].
- **Overall:** the intervals capture parameter uncertainty *given the graph*, not error in the
  graph itself.
- **Bootstrap graphs make it worse.** They share the same systematic errors, so they add
  agreement rather than doubt: narrower intervals, lower coverage. The option is kept but
  not used by default.
- **What helps instead:** the honest remedy is the refutation and stability flags above,
  together with drift monitoring.

**Drift detection and re-learning** (4 shift streams + 4 control streams, 6 days each, 24
random incidents, switch at minute 4320):

| | Result |
|---|---|
| Shifts detected | **4 / 4** |
| False alarms on control streams | **0 / 4** |
| Change point estimate | exactly 4320 in 4 / 4 |
| Detection delay | 720 min (two 720-min windows with step 360) |
| Changed mechanism reported | `db_connections` in 4 / 4 (the node that gained a parent) |
| Re-learned graph adds `cpu_util → db_connections` | 4 / 4 |
| Re-learned graph drops `config_push → cache_hit_rate` | 4 / 4 |
| Graph F1 against the post-shift truth | stale 0.65 → re-learned **0.755** (0.65 / 0.83 / 0.75 / 0.79) |

Two limits:

- The cache change only shows during config pushes, so the residual test never flags
  `cache_hit_rate`. Re-learning still removes its stale edge, because discovery on the new
  regime no longer finds it.
- Detection takes 12 hours with these windows. Shorter windows react faster but are noisier.

## 6. Live API and dashboard (Phase 6)

Code: `backend/causaltwin/simulator/stream.py` (step-wise simulator),
`backend/causaltwin/api/live.py` (live session, REST and server-sent events) and `frontend/`
(dashboard).

### 6.1 Live twin session

A **session** is one running copy of the cluster that the dashboard drives:

- **Simulator:** a `StreamingSimulator`. It uses the same structural equations as §1 but
  advances one minute per `step()`.
  - **Determinism:** noise comes from a seeded generator, and events, regime shifts and
    interventions can be added while it runs. Given the seed, the sequence of commands
    determines the run.
  - **Forks:** `fork(seed)` copies the full state with a new noise stream. Forks give
    ground-truth answers ("what would really happen") without touching the live run.
- **Learned side:** the discovered graph and fitted structural model (§2–§3), learned once
  per settings key and cached by the process. Because the learned side never reads the
  simulator's internals, it works exactly as it would on real telemetry.
- **History:** every simulated minute so far. A session starts with a 1440-minute quiet
  pre-roll, so the charts have data and the drift detector has its reference period (§5.4).
- **Graph versions:** after re-learning, the session keeps the previous graph and reports
  which edges were added and which were removed.

**Background incidents.** These are optional (`background_rate` incidents per simulated day,
default 0 in the API and 4 in the dashboard). Before each minute a seeded draw may start a
random deploy, config push or traffic spike (magnitude 0.4–0.9). This keeps a streamed cluster
producing evidence about incident mechanisms, as the Phase 5 evaluation streams do.

**Re-learning with missing evidence.** Discovery drops variables that never vary in its data:

- an event that never fired;
- `outage` when there were no outages.

It then has no evidence about their edges either way. Such edges are therefore **retained**
from the previous graph and shown as such, not reported as removed.

This came from a dashboard test. A quiet stream after a regime shift first showed 15
"removed" edges, and 13 of them involved events or the outage. The re-learned model is refit
on the merged graph.

All commands on a session are serialised by a lock. Sessions are kept in a bounded
in-memory store.

### 6.2 API contract (`/api`)

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /levers` | | actionable levers: name, action, bounds, cost (§4.1) |
| `GET /regimes` | | available regime shifts with the edges they add and remove |
| `POST /live/session` | `seed`, `fast` (smaller training setup), `background_rate` | session id, state |
| `GET /live/{sid}` | `tail` (minutes of history, default 720) | state: time, regime, active and scheduled events, recent telemetry, graph |
| `POST /live/{sid}/step` | `n` minutes (1–1440) | the new rows and the updated state header |
| `GET /live/{sid}/stream` | `interval_ms`, `steps` per tick, `max_ticks` | **server-sent events**: one `tick` event per tick (new rows + header); `end` when done |
| `POST /live/{sid}/inject` | `kind` (`deploy`, `config_push`, `traffic_spike`), `magnitude`, `duration`, `delay` | the scheduled event |
| `POST /live/{sid}/regime` | `shift` (a name from `REGIME_SHIFTS`, or `null` for the base regime) | the regime change, effective from the current minute |
| `POST /live/{sid}/relearn` | `force`, `window` | drift scan since the last re-learn; on drift (or `force`), new graph + model with added / removed / retained edges |
| `POST /live/{sid}/whatif` | `interventions`, `horizon`, `n_runs`, `uncertainty`, `compare_truth` | learned `P(outage)` with/without `do()`, mean trajectories, optional interval (§5.2) and ground truth from forks |
| `POST /live/{sid}/recommend` | `target`, `horizon`, `compare_naive`, `judge`, `judge_runs` | causal recommendation (§4.2), naive XGBoost + SHAP recommendation (§4.3), optional Intervention Court verdicts from forks |

**Time semantics.** "Now" is the session's current minute `T`. A what-if or recommendation
acts over `[T, T + horizon)`, using only the history before `T`. That history is extended
with persistence (`known_at`, §4.1), so there is no look-ahead.

**Ground truth.** It is computed only when explicitly requested (`compare_truth`, `judge`):
the session simulator is forked with `judge_runs` seeds, and each fork is run forward with
and without the action. The run itself is never altered.

**Stream format.** `text/event-stream`. Each tick is:

```
event: tick
data: {"time": T, "rows": [...], "regime": ..., "events": [...]}
```

A final `event: end` closes the stream. Stepping the session through REST and streaming it
are equivalent: a stream tick is exactly a `step(n)`.

### 6.3 Dashboard layout and state flow

A single page (React + TypeScript + Vite + Tailwind), arranged top to bottom:

1. **Header:**
   - session status: time, regime, drift / re-learning status;
   - run controls: start a session, stream play / pause, step +10 / +60 minutes, speed.
2. **Left: telemetry.** Recharts line charts of `traffic_rps`, `cpu_util`, `db_connections`,
   `api_latency_ms`, `error_rate` and outage over the last 12 hours.
   - **Event bands:** shaded `deploy`, `config_push` and `traffic_spike` windows.
   - **Regime shifts:** vertical lines.
3. **Right: causal graph** (`@xyflow/react`).
   - **Layout:** a fixed layered layout from events to metrics to outage.
   - **Edge styling:** width and opacity scale with the edge's stability (window support).
     Low-stability edges are dashed.
   - **After re-learning:** added edges are green and removed edges are shown as faded red
     dashed "ghosts".
4. **Bottom: action panels.**
   - **Simulation and drift:** inject a deploy, config push or traffic spike (with a
     magnitude); trigger or revert the regime shift; re-learn now.
   - **What-if:** pick a lever and drag its `do()` slider within its feasible range, set a
     horizon, and toggle uncertainty. Shows `P(outage)` with and without the action (with
     interval) and the latency trajectories.
   - **Recommendation and Intervention Court:** a causal card (lever, setting, action, cost,
     risk before → after) next to the naive XGBoost + SHAP card. "Judge in simulator" adds
     the true outcome and verdict for both.

**State flow.**

- The page keeps the session id and a rolling buffer of the most recent 720 telemetry rows.
- Rows arrive either from the stream (`EventSource`) or from step responses. Both paths
  append to the same buffer.
- Every other panel calls its REST endpoint and stores its own result. After an injection,
  regime change or re-learn, the page refreshes the session header and graph from
  `GET /live/{sid}`.
- The stream is paused while a re-learn runs, because both hold the session lock.

### 6.4 Verification

Backend: `tests/test_live.py` covers the following:

- the streaming simulator: determinism, forks, events, regimes and interventions;
- every live route, including the SSE stream, which sends exactly `max_ticks` ticks and then
  `end`;
- fork-based ground truth, the forced and drift-triggered re-learn, and retained edges;
- seeded background incidents and the 404 / 422 errors.

The dashboard was driven end to end in a browser against the full (non-fast) pipeline, in
this order.

1. **Start a session.** Learning takes about 80 s the first time, and the learned side is
   cached afterwards.
2. **Stream and inject.** The telemetry streams, and an injected config push appears as an
   event band with outage shading.
3. **Recommend.** The causal recommendation grows the DB pool, and the court judges it
   *prevented* (true risk 83 % → 0 %).
4. **What-if.** `do(config_push = 0)` gives learned P(outage) 94 % → 9 %, against a true
   83 % → 0 %. The 95 % interval on the effect is [72 %, 98 %] and contains the true effect
   (83 %).
5. **Regime shift and re-learn.** After the shift, streaming at 60× and re-learning flags
   `db_connections`. The graph diff adds `cpu_util → db_connections` and drops
   `config_push → cache_hit_rate`.

**Issues fixed along the way:**

- the graph did not re-fit when its panel resized;
- after a pause, the stream overran by up to a few ticks, so the dashboard now re-syncs;
- the catalogs were not re-loaded after a backend restart;
- edges without evidence were reported as removed;
- the change-point bug described in §5.4.

## 7. Grounded explanation and scoreboard (Phase 7)

The explanation layer turns what the twin already computed into plain language. It never
decides anything: the causes come from the learned graph, the fix from the Intervention
Court, and every number from the session.

### 7.1 Narrative facts

`explain/facts.py` defines `NarrativeFacts`, built by `api/live.py` from the session only (no
model calls):

| Fact | Content |
|---|---|
| `time`, `clock`, `regime`, `graph_version` | the session's current minute and state |
| `active_events`, `recent_events` | events with explicit `elapsed_min`, `remaining_min` and `ended_min_ago` (recent = ended within 120 min) |
| `outage_now`, `outage_share_hour` | outage at the last minute and its share over the last 60 minutes |
| `metrics_now`, `metrics_normal`, `metrics_spread` | mean of the last 5 minutes, and the median and robust spread (1.4826 × MAD) of the 1440-minute quiet pre-roll |
| `abnormal` | metrics whose robust deviation is at least 3, most deviant first |
| `paths` | one learned path from each incident event to `outage`, preferring the longest one through off-normal metrics (so the story follows the observed mechanism) |
| `drift` | the last drift scan |
| `court` | the last court result, only if it ran after the incident started |

Derived quantities (elapsed minutes, deviations) are computed when the facts are built, so a
narrative never does arithmetic of its own.

### 7.2 Mock narrative (default)

`explain/narrative.py` fills fixed templates from the facts: a headline, a severity
(`critical` when in outage or at least 20 % of the last hour was down, `warning` for an
active event, recent outage or off-normal metric, else `ok`) and four sections: *What is
happening*, *Why (learned causal path)*, *Recommended fix* and *Model health*. It is
deterministic and needs no keys; it is what `NARRATION_MODE=mock` returns.

### 7.3 Grounding check

`explain/grounding.py` checks any narrative text against its facts:

- **Numbers.** Every number must equal a numeric fact, or a number written inside a fact
  string such as the court action, at the precision it is written (`16.2` matches 0.162 as a
  percentage within ±0.05). Clock times must equal a clock in the facts, and `vN` the graph
  version.
- **Variables.** Every variable or event name must be one the facts refer to: an event that
  happened, a node on a causal path, an off-normal metric, a changed mechanism, or a name in a
  court action.

The endpoint returns the result as `grounding: {grounded, numbers_checked,
unsupported_numbers, unsupported_terms}`. Tests check that the mock narrative is grounded in
every state (quiet, incident, after the court, recovered) and that invented numbers, clocks,
versions and variables are flagged.

### 7.4 Optional LLM rephrasing

With `NARRATION_MODE=llm` and `LLM_PROVIDER`, `LLM_API_KEY` and `LLM_MODEL` all set,
`explain/llm.py` sends the facts and the mock draft to a chat-completions endpoint
(`POST {LLM_PROVIDER}/chat/completions`, standard library only, temperature 0) with an
instruction to rephrase without adding numbers, causes, variables or recommendations.

The reply is used only if it keeps the same section titles and passes the grounding check.
Otherwise, or if the call fails, the response is the mock text with `mode: "mock"` and a
`fallback_reason`. So the LLM can change wording but never the facts, and the system works
identically with no key.

### 7.5 On-demand refutation and the edge inspector

`POST /live/{sid}/refute` runs the DoWhy refuters of §5.3 on one directed edge of the current
graph, on the data that graph was learned from (the discovery frame for graph v1, the data
since the last re-learn otherwise). It runs outside the session lock and is cached per graph
version and edge.

Every edge in the graph view carries:

- `confidence` and `confidence_basis`: the bootstrap band from `confidence_report.json` when
  the session is a full seed-42 session on graph v1 (the graph that report covers), otherwise
  the window support of the edge;
- `refutation`: the live result if one was run, else the report's verdict for that edge;
- `in_truth`: whether the edge is in the ground truth of the current regime.

The dashboard's edge inspector shows these, runs a refutation on demand, and marks whether
the edge lies on the causal path the narrative explains.

### 7.6 Scoreboard and provenance

`GET /scoreboard` returns headline metrics read only from the evaluation reports, each with
the file and field it came from, plus the session's live tallies when `sid` is given. A
missing report is listed under `missing`; its metrics are left out rather than replaced.

| Metric | Value | Source |
|---|---|---|
| Graph F1 | 0.70 | `model_report.json` · `discovery.f1` |
| What-if direction accuracy | 0.79 (11/14) | `model_report.json` · `whatif.direction_accuracy` |
| Prevention, causal vs naive | 100 % vs 61 % | `court_report.json` · `overall.*.prevention_rate` |
| Incidents | 36 / 40 evaluated, 4 `no_incident` | `court_report.json` · `evaluated_incidents` |
| Drift detected | 4 / 4, 0 false alarms | `confidence_report.json` · `drift.detected` |
| Graph F1 after a regime shift | 0.65 → 0.76 | `confidence_report.json` · `drift.mean_*_f1_after` |

`model_report.json` is new: `make eval-model` (`python -m causaltwin.model`) reproduces the
§2.6 graph score and the §3.6 what-if comparison with the same settings.

The dashboard labels every figure with its provenance: **Evaluated** (a report), **Live
backend** (the running session) or **Simulated · design placeholder** (the mock layer, whose
numbers come from the dashboard design and are not measurements). See `evaluation.md`.

### 7.7 API additions

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /live/{sid}/narrative` | | `mode`, `requested_mode`, `fallback_reason`, `headline`, `severity`, `sections`, `grounding`, `facts` |
| `POST /live/{sid}/refute` | `source`, `target`, `num_simulations` | DoWhy verdict, estimate and refuter results for that edge; 404 if it is not a directed edge of the current graph |
| `GET /scoreboard` | `sid` (optional) | `benchmark: {metrics[], missing[], court, confidence}`, `session` |

### 7.8 Verification

- **Backend:** `tests/test_explain.py` (facts helpers, deterministic grounded narrative,
  grounding failures, LLM rephrasing with a fake transport: accepted, rejected for invented
  numbers, changed sections, provider errors, no configuration) and `tests/test_insights.py`
  (endpoints, provenance of every scoreboard metric, report-less fallback).
- **Frontend:** Vitest tests for the insight labels and the mock data layer.
- **Browser, live mode, full model:** a config-push incident, then the court (causal "grow
  the DB pool" judged prevented, 43 % → 0 %; naive "scale out the API tier" a trap), then a
  narrative with 29 numbers traced to the facts, then refutations from the Results table and
  the edge inspector. No console errors.

## 8. Hardening and deployment (Phase 8)

### 8.1 Learned-model cache and warm-up

A full live session needs a discovered graph and a fitted model: about 37 s on a warm
machine and about 80 s on a cold start. That cost is paid once:

- **Memory:** one learned side per `(seed, fast)` for the life of the process.
- **Disk:** a pickle in `CACHE_DIR` (default `<repo>/.cache`), named by seed, size and a
  fingerprint of the package version and the source of `simulator`, `ingest`, `discovery`
  and `model`. Changing that code invalidates the cache, so a stale model is never served.
  A file that fails to load is deleted and the model relearned; files are written
  atomically. Loading takes about 0.1 s and gives identical rollouts.
- **Warm-up:** `WARMUP=full|fast|both` learns in a background thread at startup. Docker
  Compose sets `full`. `/api/health` reports each size as `idle`, `learning`, `ready` or
  `failed`, with the source (`memory`, `disk` or `learned`) and the time taken.
- **Locks:** each `(seed, fast)` has its own lock, so a fast session never waits behind a
  full one that is still learning.

### 8.2 API errors and validation

- **Unexpected errors** return JSON `{detail, error_id, type}` with status 500; the same
  id is in the server log, and internal messages are not exposed.
- **Seeds** must lie in `[0, 2^32 − 1]` on every route; outside that range is a 422
  instead of a numpy error.
- **Live what-ifs** are rejected with a 422 that says why when they:
  - set the outcome (`outage`);
  - repeat a variable;
  - use a value outside the variable's physical range (`simulator.DOMAINS`: events in
    [0, 1], percentages in [0, 100], rates in [0, 1], latencies and traffic ≥ 0).

### 8.3 Dashboard resilience

- **Requests** (`http.ts`) have per-call timeouts: 15 s for reads, 30 s for commands, and
  3–10 min for learning, the court, re-learning and refutation.
- **Retries:** reads retry twice with exponential backoff on network errors, timeouts and
  502 / 503 / 504. Commands are never re-sent, so an action is not applied twice.
- **Errors** are plain language: an unreachable API, a timeout, or the server's own
  validation message.
- **Stream:** the live stream reconnects up to three times with backoff. If the server no
  longer has the session (for example after an API restart), the dashboard returns to the
  start card and says so.
- **Error boundaries:** every page has one, so a rendering error stays in its panel.
- **Warm-up state:** the start card shows the server's model state ("warming up", "ready"
  or "failed").

### 8.4 Deployment

`docker-compose.yml` runs two containers:

- `api`: Python 3.12 slim, non-root, with a health check, the evaluation reports and a
  model-cache volume;
- `web`: the Vite build served by nginx on port 8080, proxying `/api` with buffering off
  so the live stream works.

The native workflow (`make api`, `make web`, mock mode) is unchanged. CI builds both images
and smoke-tests the running stack through the proxy.

### 8.5 Verification

- **Backend:** `tests/test_hardening.py`. It covers the disk cache (saved and reloaded,
  corrupt file discarded, cache disabled, fingerprint in the name), per-configuration
  locks, warm-up status, failed learning not cached, JSON errors with an id,
  out-of-range seeds and invalid what-ifs. A session-wide fixture points the cache at a
  temporary directory, so tests never use the developer's cache.
- **Frontend:** `src/http.test.ts`. It covers timeouts, retries for reads only, an
  unreachable API, flattened validation details, and lost-session detection.
