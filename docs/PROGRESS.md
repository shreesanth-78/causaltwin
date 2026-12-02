# CausalTwin — Progress

| Phase | Scope | Status |
|---|---|---|
| 0 | Repo, tooling, backend/frontend scaffold, CI | ✅ Complete (2026-12-02) |
| 1 | System simulator + synthetic fault scenarios (ground-truth causal graphs) | ✅ Complete (2026-12-02) |
| 2 | Data ingest: time-series + event logs, alignment, feature windows | Not started |
| 3 | Causal discovery (PCMCI / PC / Granger) and graph fusion | Not started |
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

## Notes

- Windows Smart App Control blocks native extensions in pandas 3.x and statsmodels 0.15 wheels,
  so `pandas<3` and `statsmodels<0.15` are pinned.
- Docker is deferred to Phase 8.
