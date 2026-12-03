# CausalTwin — Progress

| Phase | Scope | Status | Delivered in / notes |
|---|---|---|---|
| 0 | Repo, tooling, backend + frontend scaffold, CI | ✅ Complete (2026-12-02) | PR #1, tag `phase-0-complete` |
| 1 | Ground-truth simulator and incident scenarios | ✅ Complete (2026-12-02) | PR #2, `phase-1-complete` |
| 2 | Ingest + causal discovery + graph evaluation | ✅ Complete (2026-12-02): graph F1 0.70 | PR #3, `phase-2-complete`. **Ingest** (`ingest/`, planned as its own phase) and **discovery** (`discovery/`) were both delivered here |
| 3 | Learned structural model, `do()` what-if, graph fusion | ✅ Complete (2026-12-02): what-if direction accuracy 0.79 | PR #4, `phase-3-complete`. **Initial API routes** (scenarios, truth graph, discovery, stability, fusion, model, what-if) were delivered here |
| 4 | Recommendation engine and the Correlation Trap | ✅ Complete (2026-12-02): prevented 100 % vs naive 61 % | PR #5, `phase-4-complete` (`POST /recommend`, `make eval`); decision-time isolation, incident counts and faster court in the Phase 4 cleanup PR |
| 5 | Confidence & Drift | ✅ Complete (2026-12-02): drift 4/4 detected, 0 false alarms | PR #7, `phase-5-complete` |
| 6 | Streaming API & Dashboard | ✅ Complete (2026-12-02): live twin + dashboard, verified end to end | PR #8, `phase-6-complete` (`/api/live/*` REST + SSE, React dashboard); multi-page dashboard rebuilt from the design (PR #9) and live backend mode (PR #10) |
| 7 | Grounded Explanation & Scoreboard | ✅ Complete (2026-12-03): narrative grounded in session facts, scoreboard metrics with report provenance | PR #11, `phase-7-complete` (`/live/{sid}/narrative`, `/live/{sid}/refute`, `/scoreboard`, `make eval-model`) |
| 8 | Hardening, Docs & Deploy | ✅ Complete (2026-12-04): Docker stack, model cache and warm-up, API and dashboard hardening, final docs | PR #13, `phase-8-complete` (`docker compose up --build`, `docs/submission-checklist.md`) |
| 9 | Demo & Submission | Not started | |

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
- [x] Intervention Court, first run (PR #5): causal 100 % prevented, 0 % traps; naive 44 % /
      56 %. Both recommenders could read the whole incident window, which is superseded below.
- [x] CI green on PR, merged, tagged `phase-4-complete`

### Phase 4 cleanup

- [x] Audit: working tree clean; no scratch scripts in the repo; `evaluation/` holds only
      `court_report.json`. Merged phase branches identified for deletion.
- [x] **Isolation:** recommenders decide at `t_d = incident start + 5 min` from telemetry
      before `t_d` only (`optimizer.known_at`). No simulator state or outcomes are used;
      tests scramble post-decision telemetry and check the recommendations do not change.
      `POST /recommend` returns ground-truth verdicts only when `judge = true`.
- [x] `no_incident` defined precisely (methodology §4.4, evaluation.md). The report now
      carries `total_incidents` / `evaluated_incidents` / `no_incident_count`, overall and
      per scenario.
- [x] Faster court with identical results: bisection rounds batched across levers, plus
      incident-parallel workers (`--workers`, default 4). `make eval` takes ≈ 3 min, against
      ≈ 18 min of serial compute before. Two consecutive runs are byte-identical, and the
      result does not depend on the worker count (tested).
- [x] **Intervention Court, decision-time protocol (current): 40 incidents, 36 evaluated,
      4 `no_incident`. Causal optimizer prevented 100 % with 0 % traps (mean true reduction
      0.516); naive XGBoost + SHAP prevented 61 % with 39 % traps (0.351).** Naive warms an
      already-healthy cache in every bad deploy and mostly scales CPU in config pushes.

## Phase 5 checklist

- [x] `confidence/stability.py`: bootstrap edge stability over contiguous subsamples, with
      confidence bands and calibration against the truth
- [x] `confidence/intervals.py`: ensemble effect intervals (parameter uncertainty, optional
      bootstrap graphs), with `P(outage | do)` intervals and significance
- [x] `confidence/refute.py`: DoWhy placebo / random-common-cause / data-subset refutations,
      returning robust / fragile / inconclusive with reasons
- [x] `confidence/drift.py`: mechanism-residual drift detector (KS + robust median shift),
      change-point refinement, and re-learning of graph and model
- [x] Simulator: mid-run regime switches (`regimes=`), `truth_edges(params)`, and the
      `cache_bypass_cpu_db` topology shift. Default results are bit-identical.
- [x] API: `POST /discovery/{id}/bootstrap`, `POST /discovery/{id}/refute`, `POST /drift`;
      `POST /whatif` with `uncertainty: true`; `make eval-confidence`
- [x] **Results:**
  - Drift: 4/4 shifts detected with the exact change point and 0/4 false alarms.
    Re-learning adds `cpu_util → db_connections` and drops `config_push → cache_hit_rate`
    in 4/4 streams, and graph F1 on the new regime goes from 0.65 to 0.755.
  - Refutation: 14/14 true edges robust, 2/8 false edges flagged.
  - Intervals: 50 % coverage; misses all graph-induced errors.
  - Stability: high-band precision 0.67; low band all true (threshold edges).
- [x] CI green on PR, merged, tagged `phase-5-complete`

## Phase 6 checklist

- [x] `simulator/stream.py`: step-wise simulator with runtime events, regimes and
      interventions, plus seeded forks for ground truth
- [x] `api/live.py`: live sessions (cached learned side, quiet pre-roll, optional background
      incidents), REST and SSE: step, stream, inject, regime, relearn (drift scan; retained
      edges), what-if (interval and fork truth), recommend (naive comparison and court
      verdicts); `/levers`, `/regimes`
- [x] Dashboard (`frontend/`): telemetry charts with event / outage / regime overlays,
      `@xyflow/react` causal graph (stability styling, added / removed / retained edges),
      simulation and drift controls, what-if with sliders and interval, recommendation and
      Intervention Court cards
- [x] Verified end to end in a browser against the full pipeline (methodology §6.4)
- [x] Fixed `refine_change_point` for shifts at the reference boundary (§5.4);
      `confidence_report.json` regenerated (unchanged)
- [x] CI green on PR, merged, tagged `phase-6-complete`

## Phase 7 checklist

- [x] Integrated the stashed narrative / scoreboard / refutation work into the Phase 7 branch
- [x] `explain/`: typed narrative facts, deterministic mock narrative, grounding check
      (numbers and variables must trace to the facts), optional LLM rephrasing through the
      generic `LLM_*` settings with fallback to the mock text (methodology §7.1–7.4)
- [x] `POST /live/{sid}/refute` on demand; graph edges carry confidence, refutation and
      ground-truth membership (§7.5)
- [x] `make eval-model` writes `evaluation/model_report.json` (graph F1 0.70, what-if
      direction accuracy 0.79)
- [x] `GET /scoreboard`: evaluated metrics with report provenance, session tallies (§7.6)
- [x] Dashboard: evaluated benchmark, grounded narrative with mode and grounding badges,
      refutation table, click-to-inspect edge panel; figures labelled Evaluated / Live
      backend / design placeholder
- [x] Tests: backend (`test_explain.py`, `test_insights.py`) and frontend (Vitest, run in CI)
- [x] Docs: methodology §7, evaluation (model report, provenance), README
- [x] CI green on PR, merged, tagged `phase-7-complete`

## Phase 8 checklist

- [x] Docker: `backend/Dockerfile`, `frontend/Dockerfile` (nginx proxy for `/api` and the
      live stream), `docker-compose.yml`, `.dockerignore` files; `make docker-up` /
      `docker-down`; native `make api` / `make web` and mock mode unchanged
- [x] Learned-model disk cache keyed by a code fingerprint, per-configuration locks and
      optional background warm-up reported by `/api/health` (methodology §8.1)
- [x] API: JSON 500s with an error id; seed bounds; live what-ifs reject the outcome,
      repeated variables and out-of-range values (§8.2)
- [x] Dashboard: timeouts, retries for reads, readable errors, stream reconnects, lost
      sessions handled, per-page error boundaries, warm-up state on the start card (§8.3)
- [x] Regression tests: `test_hardening.py` (19), `http.test.ts` (8)
- [x] Docs: architecture rewritten, methodology §8, evaluation quality gates, README Docker
      option, submission checklist (`docs/submission-checklist.md`); MIT `LICENSE` present
- [x] CI: Docker job builds both images and smoke-tests the stack
- [x] CI green on PR, merged, tagged `phase-8-complete`

## Notes

- Windows Smart App Control blocks native extensions in pandas 3.x and statsmodels 0.15 wheels,
  so `pandas<3` and `statsmodels<0.15` are pinned.
- Docker landed in Phase 8 (`docker compose up --build`).
