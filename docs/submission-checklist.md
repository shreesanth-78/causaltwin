# Submission checklist (SNH '26 · AI Track · SNH-AI-01)

Each challenge requirement and expected output, with where it is implemented and how it was
verified. Items still to come are listed at the end.

## Official requirements

| Requirement | Implementation | Evidence |
|---|---|---|
| Ingest time-series and events | `ingest/` (`CausalFrame`), `simulator/stream.py` for live telemetry | `tests/test_ingest.py`; Live Telemetry page |
| Discover causal relations | `discovery/` (windowed PCMCI+ with lags and event knowledge) | graph F1 0.70 (`evaluation/model_report.json`); `tests/test_discovery.py`; Causal Graph page |
| Separate correlation from intervention | `do()` on the learned structural model vs the naive XGBoost + SHAP baseline, judged in the Intervention Court | causal 100 % vs naive 61 % prevented, 0 % vs 39 % traps (`evaluation/court_report.json`); The Problem and Recommendation pages |
| Simulate what-ifs | `model/` rollouts, `POST /whatif`, `POST /live/{sid}/whatif` | direction accuracy 0.79 (`model_report.json`); `tests/test_model.py`, `tests/test_live.py`; What-If page |
| Predict downstream effect | trajectories of latency, error rate and DB pool under `do()`, with 95 % intervals | `tests/test_confidence.py`; What-If page (learned vs true curves) |
| Recommend the smallest intervention | `recommend/optimizer.py` (cost-aware minimal search) | court report; `tests/test_recommend.py`; Recommendation page |

## Expected outputs

| Output | Where | Evidence |
|---|---|---|
| Causal reasoning engine | `backend/causaltwin/` (discovery, model, recommend, confidence, explain) | 201 backend tests |
| Dynamic causal graph | live graph with re-learning after drift, stability and refutation per edge | drift 4 / 4 detected, 0 false alarms; F1 0.65 → 0.76 after re-learning (`confidence_report.json`); edge inspector |
| What-if simulator | `do()` API and What-If page with learned vs true outcome | `model_report.json`; browser check (methodology §6.4, §7.8) |
| Recommendation engine | optimizer + Intervention Court, live and offline | `court_report.json`; Recommendation page |
| Confidence layer | bootstrap stability, DoWhy refutation, ensemble intervals, drift detection, grounded narrative | `confidence_report.json`; methodology §5, §7 |
| Demo dataset | seeded ground-truth simulator: scenarios, incidents, regime shifts | `simulator/`; `GET /api/scenarios`; `make eval*` regenerate every report |

## Engineering checklist

- [x] README with problem, approach, impact, results and a judges' run-and-test guide
- [x] MIT `LICENSE`
- [x] One-command local run (`make api` + `make web`) and an offline mock mode
- [x] Docker: `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `.dockerignore`
      files; images build and the stack passes a smoke test in CI
- [x] Tests: backend pytest (201) and frontend Vitest (18), all green in CI
- [x] Linters: ruff check and format (backend), oxlint (frontend), all clean in CI
- [x] Reproducible evaluation: `make eval-model`, `make eval`, `make eval-confidence`, each
      deterministic for the seed, with committed reports in `evaluation/`
- [x] Every dashboard figure labelled as evaluated, live or design placeholder
- [x] Narratives grounded in structured facts; LLM optional and validated
- [x] No secrets in the repository (`.env` is ignored; `.env.example` has no values)
- [x] Documentation: architecture, methodology, evaluation
- [x] Author, contact and repository link in the README (the landing footer shows only the challenge line)
- [x] Demo video: https://youtu.be/PsRo3Wnz2Ss (linked in the README)

## Still to come

- [ ] Step-by-step demo script (`docs/demo-script.md`)
- [ ] Final submission tag
