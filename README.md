# CausalTwin

**A causal digital twin for cloud systems. It learns *why* a microservices cluster fails, tests
fixes with `do(X = x)` before anyone touches production, and recommends the smallest change that
actually prevents the outage.**

SNH '26 · AI Track · **SNH-AI-01**

| | |
|---|---|
| **Live dashboard** | **https://causaltwin-clul.vercel.app** |
| **Demo video** | https://youtu.be/PsRo3Wnz2Ss |
| **Hosted API** | https://causaltwin-api.onrender.com (FastAPI; health: [`/api/health`](https://causaltwin-api.onrender.com/api/health), docs: [`/docs`](https://causaltwin-api.onrender.com/docs)) |
| **Repository** | https://github.com/shreesanth-78/causaltwin |
| **Run it yourself** | `docker compose up --build`, or `make api` + `make web` ([guide](#guide-for-judges-how-to-run-and-test)) |

---

## Contents

1. [Live deployment](#live-deployment)
2. [The problem](#the-problem)
3. [The solution: a causal digital twin](#the-solution-a-causal-digital-twin)
4. [How it works, end to end](#how-it-works-end-to-end)
5. [Architecture](#architecture)
6. [Tech stack](#tech-stack)
7. [Impact](#impact)
8. [Evaluation results](#evaluation-results)
9. [Limitations](#limitations)
10. [Guide for judges: how to run and test](#guide-for-judges-how-to-run-and-test)
11. [API reference](#api-reference)
12. [Documentation](#documentation)
13. [Author and contact](#author-and-contact)

---

## Live deployment

Open **https://causaltwin-clul.vercel.app** on any device. No sign-in or setup is needed.

- **Split hosting.** The React dashboard is a static site on **Vercel**. It calls the FastAPI
  backend on a free **Render** web service (`render.yaml`) across origins, using
  `VITE_API_BASE`. The API image already contains the learned model and its interval ensemble,
  so a woken server does not relearn.
- **Cold start.** Render's free tier sleeps after 15 minutes without traffic. The first request
  after that wakes it in about **1–2 minutes**. Meanwhile the header shows
  *Server waking up…* and the dashboard reconnects by itself, so there is no need to reload.
  The landing page shows labelled placeholders until the API answers, then switches to the
  evaluated figures.
- **Small server.** The free instance has 0.1 CPU and 512 MB of memory, so the hosted dashboard
  asks for fewer simulation runs than a local install does, and heavy actions take a while:
  the Intervention Court takes about 2 minutes, and a what-if with an interval takes up to
  about 2.5 minutes. A hint appears while they run.
- **Live court vs benchmark.** The headline **100 % vs 61 %** comes from the benchmark
  court: 40 seeded incidents, each decided 5 minutes after it starts and judged over the rest
  of its window. A live court on an incident you inject by hand is a single, unscripted run.
  It judges the next 60 minutes from the moment you click, and its verdicts can differ. When
  it is run deep into an established outage, the causal pick can also be judged a *trap*. The
  dashboard shows that verdict as it is. See [Limitations](#limitations).
- **Shared sessions.** Live sessions are kept in memory on one shared instance. A restart or
  redeploy clears them, and the dashboard then returns to the start card.

Local and Docker runs are covered in the [guide for judges](#guide-for-judges-how-to-run-and-test).

## The problem

Operations teams already have plenty of models that *predict* failure. When latency climbs
and an outage looms, CPU, memory, cache misses, DB-pool use, latency and errors all rise
together, and a predictive model can rank every one of them as a strong signal. That answers
the wrong question.

During an incident the question is not *"which metric correlates with the failure?"* but
*"if I change this metric, will the failure stop?"*. The two questions have different answers
whenever:

- **Confounders drive several metrics at once.** A traffic surge (`traffic_rps`) raises both CPU
  and outage risk, so CPU predicts outages well, yet scaling out CPU leaves the outage in place.
- **Effects are lagged.** A config push degrades the cache hit rate now and saturates the
  database pool minutes later, so snapshot correlations mix causes with symptoms.
- **Incidents cascade.** Cache hit rate → DB pool → DB latency → API latency → error rate →
  outage. Latency and errors are heavy-tailed during a cascade, and treating the most visible
  symptom does not break the chain.
- **The system changes.** A new release or traffic pattern rewires dependencies, so yesterday's
  model gives today's wrong answer.

A fix chosen from correlations is at best wasted effort and at worst a harmful change made in
the middle of an outage. SNH-AI-01 asks to close the gap between **"metric X correlates with
failure"** and **"intervening with `do(X = x)` prevents failure, at minimal cost"**.

## The solution: a causal digital twin

CausalTwin keeps a causal model of the system next to the system itself and answers
interventional questions against it:

- **Causal discovery** learns a *lagged* causal graph from metrics and operational events.
- **Structural what-if rollouts** turn that graph into a runnable model: `do(X = x)` sets a
  variable and simulates the outage probability with and without the change.
- **A minimal-cost optimizer** finds the cheapest intervention that brings outage risk under
  the target.
- **The Intervention Court** puts that fix on trial against the fix a conventional predictive
  model would choose, on the same incidents, in a ground-truth simulator.
- **Confidence checks** report how far to trust each part: bootstrap edge stability, DoWhy
  refutation, ensemble intervals, and drift detection with automatic re-learning.
- **A grounded narrative** explains the incident using only facts traced to the session, so it
  cannot invent numbers.

Everything is measured against a **ground-truth simulator** of a microservices cluster. Its
causal equations are known to the evaluator but hidden from the learner, so every claim can be
checked.

## How it works, end to end

| # | Stage | What happens | Code |
|---|---|---|---|
| 1 | **Ground truth and ingestion** | A seeded structural-causal simulator produces per-minute metrics (`traffic_rps`, `cpu_util`, `memory_util`, `gc_pause_ms`, `cache_hit_rate`, `db_connections`, `db_latency_ms`, `api_latency_ms`, `error_rate`), discrete events (`deploy`, `config_push`, `traffic_spike`) and the `outage` outcome. Supports incidents, `do()` and regime shifts. These are aligned into one `CausalFrame` with a role for each column: metric, event or outcome. | `simulator/`, `ingest/` |
| 2 | **Lagged causal discovery** | **PCMCI+** (tigramite) on sliding windows learns a lagged graph. Background knowledge comes from the column roles: events are exogenous, the outcome is a sink, and time only flows forward. Events act as natural experiments that fix edge directions. PC (causal-learn) and Granger-style lagged regression are built in as baselines. | `discovery/` |
| 3 | **Structural model and `do()`** | Each non-event node gets a mechanism fitted on its discovered parents. The default is `gbm_linear`, LightGBM with a linear model in each leaf, so it can extrapolate. Self-lag pruning drops a node's own past when its causal parents already explain it on held-out data. `do(X = x)` cuts the edges into `X`, fixes it, and rolls all mechanisms forward to give `P(outage)` with and without the change. | `model/` |
| 4 | **Minimal-cost recommendation** | Every actionable lever has feasibility bounds and a cost. A grid search with bisection finds the cheapest intervention whose predicted risk is at or below the target (5 % by default). It uses only the telemetry observed before the decision. | `recommend/` |
| 5 | **Intervention Court** | The causal fix is set against a **naive baseline**: an XGBoost outage classifier with SHAP that fixes the top-attributed feature. Both are judged in forks of the true simulator as *prevented*, *mitigated*, *ineffective* or *trap*. | `recommend/court.py`, `baseline/` |
| 6 | **Confidence and drift** | Bootstrap edge stability, DoWhy refutation of each edge, and ensemble intervals for effect sizes. A drift detector compares each node's one-step residuals with a reference using a KS test and a MAD-scaled median shift. On drift it locates the change point and re-learns the graph. | `confidence/` |
| 7 | **Grounded narrative** | A template narrative is built from structured session facts, and a grounding check traces every number and variable in it back to those facts. `NARRATION_MODE=mock` is the offline default. With `NARRATION_MODE=llm` and the `LLM_*` settings, an LLM may only *rephrase* it, and any reply that fails the grounding check is replaced by the grounded text. | `explain/` |
| 8 | **API and dashboard** | FastAPI serves REST endpoints and a server-sent-events (SSE) telemetry stream. A multi-page React/Vite dashboard covers live telemetry, the causal graph, what-if, recommendation and court, confidence and results, and methods. Every figure is labelled **Evaluated**, **Live backend** or **Simulated · design placeholder**. | `api/`, `frontend/` |

## Architecture

```
 metrics + events ──► CausalFrame ──► lagged causal discovery ──► structural model ──► do() rollouts
 (simulator / ingest)                  (PCMCI+, event roles)       (gbm_linear,             │
                                                                     self-lag pruning)       ▼
   drift detection ◄── refutation / stability / intervals     minimal-cost fix ◄── Intervention Court
   + re-learning                                              (causal optimizer)   (vs XGBoost + SHAP)
                                         │
                                         ▼
              grounded narrative ──► FastAPI (REST + SSE) ──► React / Vite dashboard
```

**Deployment.**

```
 browser ──► Vercel (static dashboard, VITE_API_BASE) ──HTTPS, CORS──► Render (FastAPI in Docker,
                                                                       prebuilt model cache)
 local:   docker compose  →  nginx dashboard :8080  ──/api proxy──►  API :8000
```

**Repository layout.**

```
backend/causaltwin/
  simulator/   ground-truth cluster: causal equations, incidents, do(), regime shifts, streaming
  ingest/      CausalFrame: time-aligned metrics, events and outcome with column roles
  discovery/   windowed PCMCI+ with event knowledge, PC / lagged-regression baselines, graph evaluation
  model/       learned structural model, do() rollouts, what-if evaluation
  recommend/   levers, minimal-intervention optimizer, Intervention Court
  baseline/    naive XGBoost + SHAP recommender
  confidence/  bootstrap stability, ensemble intervals, DoWhy refutation, drift detection
  explain/     narrative facts, grounded narrative, grounding check, optional LLM rephrasing
  api/         FastAPI app, live sessions, learned-model cache, evaluation reports
backend/tests/ pytest suites
frontend/      React dashboard (src/pages, src/live, src/mock)
evaluation/    committed evaluation reports (model, court, confidence)
docs/          methodology, evaluation, architecture, deployment
render.yaml    Render blueprint for the hosted API
```

## Tech stack

| Area | Technologies |
|---|---|
| **Backend** | Python 3.11–3.12, FastAPI, Pydantic, Uvicorn, LightGBM, XGBoost + SHAP, Tigramite (PCMCI+), causal-learn, DoWhy, NumPy, SciPy, pandas, scikit-learn, statsmodels, NetworkX |
| **Backend quality** | pytest, ruff (lint and format) |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, `@xyflow/react` (graph), Recharts |
| **Frontend quality** | Vitest, oxlint, `tsc` type checking |
| **Deployment and ops** | Docker, Docker Compose, nginx, Render (API), Vercel (dashboard), GitHub Actions CI (lint, tests, image build, smoke test) |

## Impact

- **Stops correlation-driven fixes.** In the Intervention Court the naive predictive fix was a
  *trap* in **39 %** of evaluated incidents, meaning it had no effect on the true outage. The
  causal fix was a trap in none.
- **Minimal effective change.** The causal recommendation prevented every evaluated incident at
  a mean cost of **1.98** cost units. It cut true outage risk by **0.52** on average, against
  **0.35** for the naive fix.
- **Adapts when the system changes.** After a regime shift, drift was detected in **4 of 4** runs
  with **0** false alarms, and re-learning raised graph F1 against the new truth from **0.65 to
  0.76**.
- **Explanations engineers can audit.** Every number in an incident narrative traces back to
  telemetry, events, the learned graph or a court verdict. On-call engineers can check a
  summary instead of having to trust it.

## Evaluation results

All values are read from the committed reports in [`evaluation/`](evaluation), and every one
can be regenerated ([reproduce the evaluation](#e-reproduce-the-evaluation)). Definitions and
full tables are in [docs/evaluation.md](docs/evaluation.md).

| Metric | Value | Source |
|---|---|---|
| Causal graph recovery, directed F1 (precision / recall), seed 42 | **0.70** (0.64 / 0.78) | `model_report.json` |
| Directed F1, mean over seeds 42 / 7 / 2026 | **0.657** (0.70 / 0.62 / 0.65) | [docs/methodology.md](docs/methodology.md) |
| What-if: direction of the intervention effect correct | **0.79** (11 / 14 cases) | `model_report.json` |
| Intervention Court: outage prevented, causal vs naive | **100 % vs 61 %** | `court_report.json` |
| Intervention Court: correlation traps, causal vs naive | **0 % vs 39 %** | `court_report.json` |
| Incidents (4 scenarios × 10 seeds) | **40**: 36 evaluated, 4 `no_incident` | `court_report.json` |
| Drift: regime shifts detected / false alarms | **4 / 4**, **0** | `confidence_report.json` |
| Graph F1 after a regime shift: stale → re-learned | **0.65 → 0.76** | `confidence_report.json` |
| Refutation: true edges judged robust | **14 / 14** | `confidence_report.json` |

By scenario, the naive baseline is a trap in every evaluated bad-deploy incident and in 80 % of
config-push incidents. It does well on traffic spikes and compound incidents, where its
strongest correlate happens to lie on the causal path. With the API running,
`GET /api/scoreboard` returns these headline metrics, each with the report file and field it
came from.

## Limitations

- **Simulated evidence.** All results come from a simulated cluster with known ground truth, which
  is what makes them checkable. They are not measurements from a production system.
- **Imperfect discovery.** Graph F1 is 0.70 (0.657 across three seeds), so edges can be missed
  or misoriented. Unobserved confounders can still bias an edge, and DoWhy also judged 6 of the
  8 false edges robust, so refutation is a check, not proof.
- **Graph-conditioned intervals.** The 95 % effect intervals covered the true effect in 7 of
  14 cases, because they reflect uncertainty *given* the learned graph, not uncertainty about
  the graph itself.
- **Live courts vary.** The benchmark court decides 5 minutes after an incident starts. A live
  court on a hand-injected incident runs whenever you click, with fewer simulation runs on the
  hosted server. In those runs the learned mechanisms are used outside the states they were
  trained on, and the optimizer can pick a lever whose predicted gain comes from that
  extrapolation, which the court then judges a trap. Running the court within the first few
  simulated minutes of an incident is closest to the benchmark protocol.
- **Free hosting.** The public API has cold starts, a slow CPU and in-memory sessions (see
  [Live deployment](#live-deployment)). A local or Docker run has none of these limits.

## Guide for judges: how to run and test

Everything runs without API keys. The evaluation is deterministic for a given seed. A live
session also depends on when you click.

### A. Use the live deployment (no install)

1. Open **https://causaltwin-clul.vercel.app**. If the API is asleep, wait 1–2 minutes for
   *Server waking up…* to change to **API connected**.
2. **Landing page:** check the evaluated figures (40 incidents, 100 % vs 61 %, F1 0.70). They
   carry an **Evaluated** badge and are read from the API's reports.
3. Click **Get Started**, open **Live Telemetry** and press **Start session**. On the hosted
   API the model is prebuilt, so this takes seconds.
4. Press **Resume** and inject a **Config push**. The telemetry streams over SSE, and the
   incident and outage zone appear on the chart.
5. Open **Recommendation** and press **Run Intervention Court**. It takes about 2 minutes on the
   free server. Compare the causal and naive picks and their verdicts from the true simulator,
   then press **Apply** to open the fix in **What-If**.
6. In **What-If**, tick the 95 % interval and the comparison with the true simulator, and
   compare learned and true `P(outage)`.
7. Open **Confidence & Results** for the evaluated benchmark with source files, the grounded
   narrative (*Grounded · N numbers traced*) and per-edge DoWhy refutation.
8. Open **Causal Graph** and click an edge to inspect its stability and refutation. Then press
   **Trigger regime shift**, run **Live Telemetry** at 60× for about 15 s, and press
   **Scan for drift & re-learn**.

### B. Run locally (native)

| Tool | Version |
|---|---|
| Python | 3.11 or 3.12 (`make setup` uses 3.12) |
| Node.js | 22.12 or newer |
| GNU make | optional; plain commands are given below |

```bash
git clone https://github.com/shreesanth-78/causaltwin.git
cd causaltwin
cp .env.example .env          # defaults: NARRATION_MODE=mock, no keys needed
make setup                    # creates the `casualtwin` venv, installs backend[dev] and frontend deps
```

Then, in two terminals:

```bash
make api    # FastAPI on http://127.0.0.1:8000  (health: /api/health, docs: /docs)
make web    # dashboard on http://localhost:5173
```

<details>
<summary>Without make</summary>

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
py -3.12 -m venv casualtwin
.\casualtwin\Scripts\python -m pip install -e "backend[dev]"
cd frontend; npm install; cd ..
```

macOS / Linux:

```bash
cp .env.example .env
python3.12 -m venv casualtwin
casualtwin/bin/python -m pip install -e "backend[dev]"
(cd frontend && npm install)
```

To run: in `backend/`, run
`../casualtwin/Scripts/python -m uvicorn causaltwin.api.main:app --reload --port 8000`
(`../casualtwin/bin/python` on macOS / Linux), and in `frontend/` run `npm run dev`.

</details>

Dashboard data modes:

| Mode | How | What you see |
|---|---|---|
| **Live** (default) | `make web` with the local API running | the learned model on a simulated cluster: everything in the walkthrough above |
| **Mock** | put `VITE_USE_MOCK=true` in `frontend/.env.development.local`, then restart `make web` | an offline walkthrough of the interface with labelled illustrative figures; no API needed |
| **Hosted API** | put `VITE_API_BASE=https://causaltwin-api.onrender.com` in `frontend/.env.development.local`, then restart `make web` | the local dashboard talking to the public API |

The first local session learns the graph and model, which takes about 80 s; tick *Smaller
model* for about 40 s with less accurate fixes. The result is cached in `.cache/`. Setting
`WARMUP=full` in `.env` learns it in the background as soon as the API starts.

### C. Run with Docker

```bash
git clone https://github.com/shreesanth-78/causaltwin.git
cd causaltwin
docker compose up --build     # or: make docker-up
```

Open http://localhost:8080. The API is also on http://localhost:8000, and nginx proxies
`/api` to it. The image prebuilds the learned model, and the `model-cache` volume keeps it
across restarts. `docker compose down` (or `make docker-down`) stops the stack. To build a
mock-only dashboard image, run `VITE_USE_MOCK=true docker compose build web`.

### D. Run the tests and checks

```bash
make test    # backend pytest (204 tests, about 3–6 min) and frontend Vitest (22 tests)
make lint    # ruff check + ruff format --check (backend) and oxlint (frontend)
```

Or directly (use `casualtwin/bin/...` on macOS / Linux):

```bash
casualtwin/Scripts/ruff check backend
casualtwin/Scripts/ruff format --check backend
cd backend && ../casualtwin/Scripts/python -m pytest -q
cd frontend && npm run lint && npm test && npm run build
```

GitHub Actions runs the same checks on every pull request, then builds both Docker images and
smoke-tests the API through the dashboard proxy.

### E. Reproduce the evaluation

| Command | Writes | What it measures | Time |
|---|---|---|---|
| `make eval-model` | `evaluation/model_report.json` | graph F1 against the ground truth; what-if accuracy on 14 cases | ≈ 1.5 min |
| `make eval` | `evaluation/court_report.json` | Intervention Court on 40 seeded incidents, causal vs naive | ≈ 3 min |
| `make eval-confidence` | `evaluation/confidence_report.json` | edge stability, refutation, interval coverage, drift detection and re-learning | ≈ 7–16 min |

Each report depends only on `RANDOM_SEED` (default 42), so a rerun reproduces the committed
files.

### F. Optional: LLM narration

Narration works fully offline (`NARRATION_MODE=mock`). To let an LLM rephrase the grounded
narrative, set the following in `.env`:

| Variable | Meaning |
|---|---|
| `NARRATION_MODE` | `llm` |
| `LLM_PROVIDER` | base URL of a chat-completions endpoint (`POST {url}/chat/completions`) |
| `LLM_API_KEY` | bearer key for that endpoint |
| `LLM_MODEL` | model name |

The reply is used only if it keeps the same sections and passes the grounding check.
Otherwise the grounded text is returned with a `fallback_reason`. The LLM never chooses the
fix.

## API reference

All routes are under `/api`. Interactive docs are at `/docs`, for example
http://127.0.0.1:8000/docs locally or https://causaltwin-api.onrender.com/docs.

| Route | Purpose |
|---|---|
| `GET /health` | service status, narration mode and model readiness |
| `GET /scenarios`, `GET /graph/truth` | simulator scenarios and the ground-truth causal graph |
| `POST /discovery`, `GET /discovery/{id}`, `GET /discovery/{id}/stability` | run and inspect lagged causal discovery |
| `POST /graph/fuse` | fuse several discoveries with per-edge stability |
| `POST /model`, `GET /model/{id}` | fit the learned structural model on a discovered graph |
| `POST /whatif` | `do()` simulation with and without the intervention, optionally against ground truth |
| `POST /discovery/{id}/bootstrap`, `POST /discovery/{id}/refute` | edge stability bands and DoWhy refutation verdicts |
| `POST /drift` | drift monitor on a simulated stream (optional regime shift) with re-learning |
| `POST /recommend` | smallest fix at decision time, optionally next to the naive baseline; ground-truth verdicts only when `judge: true` |
| `GET /levers`, `GET /regimes` | actionable levers and available regime shifts |
| `POST /live/session`, `GET /live/{sid}`, `POST /live/{sid}/step`, `GET /live/{sid}/stream` | live twin session: state, stepping and the SSE telemetry stream |
| `POST /live/{sid}/inject`, `/regime`, `/relearn`, `/whatif`, `/recommend` | incidents, regime shifts, drift re-learning, what-if and the Intervention Court on the running cluster |
| `GET /live/{sid}/narrative`, `POST /live/{sid}/refute` | grounded narrative (mode and grounding check) and on-demand refutation of one edge |
| `GET /scoreboard` | evaluated headline metrics with their source report, plus a session's live results |

## Documentation

- [docs/methodology.md](docs/methodology.md): simulator, discovery, structural model,
  recommendation, confidence and drift, live API and dashboard, grounded explanation.
- [docs/evaluation.md](docs/evaluation.md): protocols and full results.
- [docs/architecture.md](docs/architecture.md): modules, session lifecycle and configuration.
- [docs/deployment.md](docs/deployment.md): the public deployment (Render API + Vercel
  dashboard) and its free-tier behaviour.
- [docs/submission-checklist.md](docs/submission-checklist.md): challenge requirements mapped
  to evidence.

## Author and contact

**Shree Santh B**

- Email: shreesanth78official@gmail.com
- GitHub: [shreesanth-78](https://github.com/shreesanth-78)
- Repository: https://github.com/shreesanth-78/causaltwin

## License

MIT, see [LICENSE](LICENSE).
