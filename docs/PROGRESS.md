# CausalTwin — Progress

| Phase | Scope | Status |
|---|---|---|
| 0 | Repo, tooling, backend/frontend scaffold, CI | ✅ Complete (2026-12-02) |
| 1 | System simulator + synthetic fault scenarios (ground-truth causal graphs) | ✅ Complete (2026-12-02) |
| 2 | Ingest + causal discovery (PCMCI+ / PC / Granger), graph evaluation | ✅ Complete (2026-12-02) — graph F1 0.70 |
| 3 | Graph fusion, stability and discovery API | Not started |
| 4 | Structural causal model fitting and what-if interventions | Not started |
| 5 | Minimal-fix recommendation + confidence scoring | Not started |
| 6 | Correlation / ML baselines and explanation layer | Not started |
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

## Notes

- Windows Smart App Control blocks native extensions in pandas 3.x and statsmodels 0.15 wheels,
  so `pandas<3` and `statsmodels<0.15` are pinned.
- Docker is deferred to Phase 8.
