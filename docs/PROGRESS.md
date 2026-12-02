# CausalTwin — Progress

| Phase | Scope | Status |
|---|---|---|
| 0 | Repo, tooling, backend/frontend scaffold, CI | ✅ Complete (2026-12-02) |
| 1 | System simulator + synthetic fault scenarios (ground-truth causal graphs) | ✅ Complete (2026-12-02) |
| 2 | Ingest + causal discovery (PCMCI+ / PC / Granger), graph evaluation | ✅ Complete (2026-12-02) — graph F1 0.70 |
| 3 | Learned structural model, `do()` what-if, graph fusion/stability, API | ✅ Complete (2026-12-02) — what-if direction accuracy 0.79 |
| 4 | Recommendation engine + Correlation Trap (Intervention Court) | ✅ Complete (2026-12-02) — prevented 100 % vs naive 44 % |
| 5 | Confidence scoring and uncertainty | Not started |
| 6 | Explanation / narration layer | Not started |
| 7 | Evaluation harness (graph recovery, RCA accuracy, fix quality) | Not started |
| 8 | Containerization (Docker) and packaging | Not started |
| 9 | Demo polish, docs, final submission | Not started |

## Phase 0 checklist

- [x] Git repo, `main` branch, public GitHub repo with description and topics
- [x] Python 3.12 venv `casualtwin`, `causaltwin` package installed with dev extras
- [x] FastAPI app with `/api/health` and CORS for the Vite dev server
- [x] React + TypeScript + Vite + Tailwind frontend showing API health
- [x] Makefile (`setup`, `dev`, `api`, `web`, `test`, `lint`, `eval`)
- [x] GitHub Actions CI (ruff, pytest, oxlint, vite build)
- [x] CI green on PR, merged, tagged `phase-0-complete`

## Phase 1 checklist

- [x] Ground-truth SCM documented in `docs/methodology.md` (13 variables, lagged DAG,
      structural equations, outage rule, `do()` semantics, reference outage probabilities)
- [x] `simulator/graph.py` — variables, lagged edges, summary / mutilated graphs
- [x] `simulator/events.py` — events, built-in scenarios, seeded random scenarios
- [x] `simulator/scm.py` — vectorised, seeded simulator (`settings.random_seed`) with `do()` support
- [x] `simulator/interventions.py` — `do()`, Monte-Carlo outage probability, paired effects
- [x] Tests: determinism, structure, doc/code edge sync, do() severing + forward propagation,
      outage-probability changes under interventions
- [x] CI green on PR, merged, tagged `phase-1-complete`

## Phase 2 checklist

- [x] `ingest/` — `CausalFrame` (metrics / events / outcome roles), simulator, table and CSV
      adapters, resampling + gap handling, sliding windows, discovery preprocessing
- [x] `discovery/` — windowed PCMCI+ with event/outcome background knowledge, event-ancestry
      and lag-asymmetry orientation, optional event-regime segments
- [x] Baselines: lag-embedded PC (causal-learn) and lagged-regression F-tests
- [x] Evaluation: skeleton / directed / lag-resolved P-R-F1, orientation accuracy, SHD,
      `traffic_rps` confounder report
- [x] Methodology §2 (design, settings, metric definitions, measured results)
- [x] **Measured graph F1 (directed, summary graph, seed 42): 0.70** — precision 0.64,
      recall 0.78, SHD 12; mean over seeds 42/7/2026: 0.657 (PC 0.487, lagged regression 0.518).
      Confounder: no spurious sibling edges, no reversals, child recall 0.50.
- [x] CI green on PR, merged, tagged `phase-2-complete`

## Phase 3 checklist

- [x] `model/` — per-node structural equations on discovered parents (`gbm_linear` default,
      `gbm`, `linear`), self-lag refinement, residual noise, outcome classifier
- [x] Forward `do()` rollout with lag propagation, shared noise for paired comparisons,
      Monte-Carlo `P(outage)`
- [x] `discovery/fusion.py` — graph fusion with per-edge stability
- [x] `api/` — scenarios, ground-truth graph, discovery + stability, fusion, model fit,
      `do()` what-if with optional ground-truth comparison
- [x] Ground-truth comparison, 14 cases (methodology §3.6). **Learned model (Phase 2 graph,
      7-day history): direction accuracy 0.79 (11/14), MAE effect 0.334, MAE
      P(outage | do) 0.317, latency MAE 30 ms.** Oracle (true parents): direction 0.86, MAE
      effect 0.133, MAE P(outage | do) 0.070. All three wrong directions are
      `do(db_connections=60)`, traced to missing `db_connections → error_rate` in the
      discovered graph.
- [x] Graph fusion over seeds 42/7/2026 (unanimous edges): directed F1 0.733,
      precision 0.92, SHD 8 (single graphs: 0.63–0.70)
- [x] CI green on PR, merged, tagged `phase-3-complete`

## Phase 4 checklist

- [x] `recommend/levers.py` — actionable levers with feasibility bounds, actions and costs
- [x] `recommend/optimizer.py` — cheapest intervention with predicted risk ≤ target: batched
      grid + bisection, two-lever fallback, ranked alternatives
- [x] `baseline/` — XGBoost outage classifier + SHAP, "fix the top actionable feature"
- [x] `recommend/court.py` — seeded incidents, judgement in the true simulator, verdicts
      (prevented / mitigated / trap / ineffective / no_incident), per-scenario summaries
- [x] API `POST /recommend` (causal + naive, optional ground-truth verdicts); `make eval`
      runs the court
- [x] **Intervention Court, N = 10 seeds × 4 scenarios (36 real incidents): causal optimizer
      prevented 100 % with 0 % traps (mean true risk reduction 0.505); naive XGBoost + SHAP
      prevented 44 % with 56 % traps (0.268).** Naive scales CPU in every config push and
      warms an already-healthy cache in every bad deploy.
- [x] CI green on PR, merged, tagged `phase-4-complete`

## Notes

- Windows Smart App Control blocks native extensions in pandas 3.x and statsmodels 0.15 wheels,
  so `pandas<3` and `statsmodels<0.15` are pinned.
- Docker is deferred to Phase 8.
