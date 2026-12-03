# Evaluation

How CausalTwin is evaluated against the ground-truth simulator. Definitions are in
`methodology.md`; this page collects the measured results.

| Phase | What is measured | Where |
|---|---|---|
| 2 | Causal graph recovery (directed F1, SHD, confounder) | methodology §2.6 |
| 3 | Learned `do()` predictions vs. true intervention response | methodology §3.6 |
| 4 | Recommendations judged in the true simulator (Intervention Court) | below |
| 5 | Edge stability, refutation, interval coverage, drift detection | below; methodology §5.5 |
| 7 | Scoreboard provenance and the grounded narrative | below; methodology §7 |

## Intervention Court (Phase 4)

Design: `methodology.md` §4.4. Regenerate with `make eval`, which writes
`evaluation/court_report.json`. The report depends only on `settings.random_seed`: two
consecutive runs produce byte-identical files, and the result does not depend on the number
of worker processes.

### Protocol

1. **Incidents:** 4 scenarios × N = 10 seeds (42–51) = **40 incidents**. Each is a jittered
   copy of its template: magnitudes × U(0.8, 1), shifted ±60 min.
2. **Decision time:** `t_d = incident start + 5 min`. Both recommenders see only the observed
   telemetry (run 0) *before* `t_d`. Later rows are replaced by the last observed value, so
   when an incident ends and what happens next are hidden.
3. **Action:** each recommender proposes one intervention, applied over `[t_d, incident end)`.
4. **Judgement:** only after both recommendations are fixed, the ground-truth simulator runs
   the incident with no action and with each intervention (30 runs, same seed). The true
   `P(outage)` is measured over `[t_d, incident end)`.

**Isolation from ground truth.** The recommenders never receive the simulator's equations,
noise, hidden state or any intervention outcome. `recommend/optimizer.py` and `baseline/` do
not import the simulator. True outcomes are computed only by `court.judge` after the
decision, and by `POST /recommend` only when `judge = true` is requested. Tests
(`test_*_ignores_post_decision_telemetry`) check that scrambling all telemetry from `t_d`
onwards leaves both recommendations unchanged.

### Verdicts and `no_incident`

| Verdict | Condition (true risk over `[t_d, incident end)`, target 0.05) |
|---|---|
| prevented | with the action, true `P(outage)` ≤ 0.05 |
| mitigated | reduced by ≥ 50 % but still above 0.05 |
| trap | reduced by < 0.02 (no effect) or increased |
| ineffective | anything else |
| **no_incident** | **without any action** the true `P(outage)` is already ≤ 0.05 |

A `no_incident` incident has nothing to prevent, so any recommendation would count as
"prevented". It depends only on the no-action true risk, so it is the same for both methods.
These incidents are excluded from every rate and reported separately in the report: top-level
`total_incidents`, `evaluated_incidents` and `no_incident_count`, the same per scenario, and
`n` / `n_no_incident` per method.

In this run all four come from `bad_deploy` (seeds 43, 44, 46 and 51). With magnitudes scaled
down to 0.8–0.9, the memory leak never pushes GC pauses past the SLO.

| | Total | Evaluated | no_incident |
|---|---|---|---|
| All | **40** | **36** | **4** |
| bad_deploy | 10 | 6 | 4 |
| config_push | 10 | 10 | 0 |
| traffic_spike | 10 | 10 | 0 |
| compound | 10 | 10 | 0 |

### Overall (36 evaluated incidents)

| Method | Prevented | Trap | Mean true reduction | Root-cause lever | Mean cost |
|---|---|---|---|---|---|
| **Causal optimizer** | **100 %** | **0 %** | **0.516** | 44 % | 1.98 |
| Naive XGBoost + SHAP | 61 % | 39 % | 0.351 | 0 % | 1.79 |

No recommendation of either method was "mitigated" or "ineffective": every one either
prevented the outage or had no effect.

### By scenario

| Scenario | n | Causal: prevented / trap | Causal levers | Naive: prevented / trap | Naive levers |
|---|---|---|---|---|---|
| bad_deploy | 6 | 100 % / 0 % | `deploy` ×6 | 0 % / 100 % | `cache_hit_rate` ×6 |
| config_push | 10 | 100 % / 0 % | `db_connections` ×6, `config_push` ×4 | 20 % / 80 % | `cpu_util` ×8, `cache_hit_rate` ×2 |
| traffic_spike | 10 | 100 % / 0 % | `traffic_spike` ×6, `db_connections` ×4 | 100 % / 0 % | `cache_hit_rate` ×10 |
| compound | 10 | 100 % / 0 % | `db_connections` ×10 | 100 % / 0 % | `cache_hit_rate` ×10 |

Mean true risk without action, over `[t_d, incident end)`: 0.13 (bad deploy),
0.64 (config push), 0.73 (traffic spike), 0.41 (compound).

### Why the naive baseline falls into the trap

The SHAP ranking (mean |SHAP| on the incident minutes before `t_d`) has nearly the same
shape whatever the cause. For example, at seed 47:

| Incident | Top features (mean \|SHAP\|) | Chosen lever |
|---|---|---|
| bad_deploy | error_rate 5.73, cache_hit_rate 1.27, cpu_util 0.83, api_latency_ms 0.63 | cache_hit_rate |
| config_push | error_rate 7.69, cpu_util 0.82, cache_hit_rate 0.77, traffic_rps 0.75 | cpu_util |
| traffic_spike | error_rate 8.48, cache_hit_rate 1.25, db_latency_ms 0.63, api_latency_ms 0.62 | cache_hit_rate |
| compound | error_rate 5.59, cache_hit_rate 1.46, api_latency_ms 0.73, gc_pause_ms 0.45 | cache_hit_rate |

The classifier learns what *accompanies* outages, symptoms first. Moving the highest-ranked
actionable feature back to "normal" helps only when that feature also happens to lie on the
incident's causal path:

- **Wrong path:** warming the cache does nothing in a bad deploy (6/6 traps). Scaling CPU
  does nothing in a config push (8/10 traps).
- **Right by coincidence:** in the DB-bound incidents (traffic spike, compound), warming the
  cache is a genuine fix.

### Change from the first Phase 4 run (look-ahead removed)

The first run (PR #5) let both recommenders read the telemetry of the *whole* incident
window. They could see when the incident would end and what the metrics would do after the
decision, and they acted from the incident start. The cleanup audit replaced this with the
decision-time protocol above. Results under the old protocol, kept for reference:

| Protocol | Causal: prevented / trap | Naive: prevented / trap |
|---|---|---|
| Look-ahead (superseded) | 100 % / 0 % | 44 % / 56 % |
| **Decision time, t_d = start + 5 min (current)** | **100 % / 0 %** | **61 % / 39 %** |

Removing the look-ahead did not change the causal result.

The naive baseline improved, mostly in compound incidents. When it only sees the first
minutes, its SHAP ranking favours `cache_hit_rate`, which is a genuine fix there. With the
full window it had sometimes picked `cpu_util`.

The causal optimizer now more often chooses a small DB-pool change over reverting the config.
It uses the 15 minutes before `t_d` for current levels, where the pool is still far from
saturated, so the change is cheap. This is also why its root-cause rate fell from 61 % to 44 %.

## Confidence and drift (Phase 5)

Regenerate with `make eval-confidence`, which writes `evaluation/confidence_report.json`.
Design: `methodology.md` §5; full discussion: §5.5.

| Check | Result |
|---|---|
| Bootstrap stability (B = 20): precision of high / medium / low bands | 0.67 (n = 15) / 0.25 (n = 4) / 1.00 (n = 3) |
| Refutation: true edges robust | 14 / 14 |
| Refutation: false edges flagged (inconclusive) | 2 / 8 |
| Effect intervals (K = 5, 95 %): coverage of the true effect | 7 / 14 (50 %) |
| Effect intervals: direction correct / significant | 11 / 14 and 9 / 14 |
| Drift: shifts detected / false alarms | 4 / 4 and 0 / 4 |
| Drift: change point exact / changed node correct | 4 / 4 and 4 / 4 |
| Re-learning: graph F1 against post-shift truth | 0.65 → 0.755 |

**Reading the results.** The confidence layer reliably detects *changes*: drift and
re-learning work well. It is weaker at flagging *systematic* errors in a single learned graph.

- **Stability:** stable false edges and unstable true threshold edges both occur, so a high
  band does not mean an edge is correct.
- **Refutation:** refuters catch only fully mediated false edges.
- **Intervals:** they are conditional on the graph, so the three graph-induced errors from
  Phase 3 are not covered.

## Model report (Phases 2 and 3)

Regenerate with `make eval-model`, which writes `evaluation/model_report.json` (≈ 1.5 min;
deterministic for the seed). It reproduces the Phase 2 graph score and the Phase 3 what-if
comparison with their documented settings (seed 42, PCMCI+ on the benchmark frame,
`gbm_linear` fitted on 7 days, 14 cases × 50 runs).

| Check | Result |
|---|---|
| Graph F1 (directed, summary graph) | 0.70 (precision 0.64, recall 0.78) |
| What-if direction accuracy | 0.79 (11 / 14 cases) |

## Scoreboard and provenance (Phase 7)

The dashboard's Confidence & Results page reads `GET /api/scoreboard`, which takes every
headline number from the three reports above and names the file and field. Figures on the
dashboard fall into three groups, and each is labelled:

| Label | Source | Examples |
|---|---|---|
| **Evaluated** | `evaluation/*.json` via `/api/scoreboard` | graph F1 0.70; what-if direction 0.79; prevention 100 % vs 61 % over 36 / 40 incidents (4 `no_incident`); drift 4 / 4; graph F1 0.65 → 0.76 after re-learning |
| **Live backend** | the running session (`/api/live/*`) | telemetry, the learned graph, what-if, court verdicts, the grounded narrative, refutations |
| **Simulated · design placeholder** | `frontend/src/mock` | 147 incidents, 89 % vs 31 % success, graph F1 0.91, precision 0.94, recall 0.89, prediction error 0.038, what-if 71 % → 68 % / 12 % |

The design placeholders are illustrative numbers from the dashboard design, not
measurements. The landing page and the Overview show the evaluated figures whenever the API
is reachable, in both modes, and fall back to the labelled placeholders only when it is not.
The illustrative incident curves on the Overview and the mock what-if and recommendation
examples stay placeholders and are labelled as such.

The narrative has its own check: every number and variable it contains must trace back to
the session facts (methodology §7.3). The endpoint reports the result, and the dashboard
shows it next to the text.

## Reproducibility and quality gates

| Check | Command | Result |
|---|---|---|
| Model report | `make eval-model` | graph F1 0.70, what-if direction 0.79 |
| Intervention Court | `make eval` | 100 % vs 61 % prevented, 36 / 40 evaluated |
| Confidence and drift | `make eval-confidence` | drift 4 / 4, F1 0.65 → 0.76 |
| Backend tests and lint | `make test`, `make lint` | 201 pytest tests; ruff clean |
| Frontend tests, lint and build | `npm test`, `npm run lint`, `npm run build` | 18 Vitest tests; clean |
| Container stack | `docker compose up --build` | both images build; CI smoke-tests health, page and scoreboard through the proxy |

Each report depends only on `RANDOM_SEED`, so a rerun reproduces the committed files.
