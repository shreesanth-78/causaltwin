# CausalTwin

Causal digital twin that learns *why* systems fail: discovers causal graphs from time-series and events, simulates what-if interventions, and recommends the smallest fix.

SNH '26 AI Track (SNH-AI-01). See [docs/PROGRESS.md](docs/PROGRESS.md) for status.

## Stack

- **Backend:** Python 3.12, FastAPI, pandas/NumPy, tigramite, causal-learn, DoWhy, LightGBM/XGBoost, SHAP
- **Frontend:** React + TypeScript + Vite, Tailwind CSS, React Flow, Recharts

## Repository layout

```
backend/     causaltwin Python package + tests
frontend/    React UI
docs/        architecture, methodology, evaluation, demo script, progress
evaluation/  evaluation artifacts (Phase 7)
assets/      images and demo media
```

## Quick start

Requires Python 3.11/3.12, Node 20+, and GNU make.

```bash
cp .env.example .env
make setup      # creates the `casualtwin` venv and installs everything
make api        # terminal 1: http://127.0.0.1:8000/api/health
make web        # terminal 2: http://localhost:5173
```

Other targets: `make test`, `make lint`, and `make eval`. `make eval` runs the Intervention
Court and writes `evaluation/court_report.json` (≈ 3 min; deterministic). `make eval-confidence`
writes `evaluation/confidence_report.json` (≈ 7 min).

## Dashboard

`make api` and `make web`, then open http://localhost:5173 and **Start session**. Learning
takes about 1 min the first time; the "fast" option is quicker. The page has five parts:

- **Telemetry:** traffic, CPU, DB pool, latency and error rate, with event bands, outage
  shading and regime-shift markers. Use Play / Pause, speed and +10 / +60 min.
- **Learned causal graph:** edge width and opacity show stability. After re-learning, added
  edges are green, removed edges red dashed, and retained edges grey dotted.
- **Simulation & drift:** inject a bad deploy, config push or traffic spike; trigger or revert
  the regime shift; scan for drift and re-learn.
- **What-if · do():** pick a lever, set its value, and compare learned and true `P(outage)`,
  with an optional 95 % interval.
- **Recommendation · Intervention Court:** the smallest causal fix next to the naive
  XGBoost + SHAP fix, both judged in forks of the true simulator.

## API

Interactive docs at http://127.0.0.1:8000/docs once `make api` is running. Main routes
(all under `/api`, details in [docs/methodology.md](docs/methodology.md) §3.5):

| Route | Purpose |
|---|---|
| `GET /scenarios`, `GET /graph/truth` | simulator scenarios and the ground-truth causal graph |
| `POST /discovery`, `GET /discovery/{id}`, `GET /discovery/{id}/stability` | run and inspect lagged causal discovery |
| `POST /graph/fuse` | fuse several discoveries with per-edge stability |
| `POST /model`, `GET /model/{id}` | fit the learned structural model on a discovered graph |
| `POST /whatif` | `do()` simulation: outage probability with and without the intervention, optionally against ground truth |
| `POST /discovery/{id}/bootstrap`, `POST /discovery/{id}/refute` | edge stability bands and DoWhy refutation verdicts |
| `POST /drift` | drift monitor on a simulated stream (optional regime shift) with re-learning |
| `POST /live/session`, `GET /live/{sid}`, `POST /live/{sid}/step`, `GET /live/{sid}/stream` (SSE) | live twin session: state, stepping, streaming |
| `POST /live/{sid}/inject`, `/regime`, `/relearn`, `/whatif`, `/recommend` | incidents, regime shifts, re-learning, what-if and recommendations on the running cluster |
| `POST /recommend` | smallest fix at decision time (causal optimizer), optionally next to the naive XGBoost + SHAP baseline; ground-truth verdicts only when `judge: true` |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `NARRATION_MODE` | `mock` | `mock` (offline) or `llm` for natural-language explanations |
| `LLM_PROVIDER` | — | Provider name when `NARRATION_MODE=llm` |
| `LLM_API_KEY` | — | API key for that provider |
| `LLM_MODEL` | — | Model identifier |

## License

MIT — see [LICENSE](LICENSE).
