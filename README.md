# CausalTwin

**A causal digital twin for cloud systems: it learns *why* a service fails, tests fixes with
`do(X = x)` before anyone touches production, and recommends the smallest change that
actually prevents the outage.**

Built for **SNH '26 · AI Track · SNH-AI-01**.

---

## The problem

Operations teams already have plenty of models that *predict* failure. When latency climbs
and an outage looms, CPU, memory, cache misses, queue depth and retries all rise together,
and a predictive model can rank every one of them as a strong signal. That answers the wrong
question.

The question during an incident is not *"which variable correlates with the failure?"* but
*"if I change this variable, will the failure stop?"*. Those two questions have different
answers whenever:

- **Confounders** drive several metrics at once. A traffic surge raises both CPU and the
  outage risk, so CPU predicts outages perfectly, yet scaling CPU leaves the outage in place.
- **Effects are lagged.** A config push degrades the cache now and saturates the database
  pool minutes later; snapshot correlations mix causes and symptoms.
- **Incidents cascade.** Cache → DB pool → queue → latency → retries → outage: fixing the most
  visible symptom does not break the loop.
- **The system changes.** A new release or traffic pattern rewires dependencies, so yesterday's
  model gives today's wrong answer.

A fix chosen from correlations is at best wasted effort and at worst a harmful change made in
the middle of an outage. This is the gap between **"X is correlated with failure"** and
**"intervening on X prevents failure"**, and it is what SNH-AI-01 asks us to close.

## The idea: a causal digital twin

CausalTwin keeps a causal model of the system next to the system itself and answers
interventional questions against it:

1. **Ingest:** time-series metrics and discrete operational events (deploys, config pushes,
   traffic spikes) are aligned into one timeline.
2. **Discover:** PCMCI+ on sliding windows learns a **lagged causal graph**, using events as
   natural experiments that fix the direction of edges.
3. **Model:** each node gets a learned mechanism (gradient-boosted, linear-tree) from its
   causal parents, so the graph becomes a runnable structural model.
4. **Simulate:** `do(X = x)` cuts the edges into `X`, sets it, and rolls the mechanisms forward
   to estimate the outage probability with and without the change.
5. **Recommend:** a cost-aware search returns the **smallest intervention** that brings outage
   risk under target, next to the fix a conventional predictor (XGBoost + SHAP) would choose.
6. **Trust:** bootstrap edge stability, DoWhy refutation tests, ensemble uncertainty intervals,
   and drift detection with automatic re-learning when the system's structure shifts.
7. **Explain:** a narrative built only from structured facts about the session, checked so
   that every number and variable in it traces back to those facts.

Everything is evaluated against a **ground-truth simulator** of a microservices cluster whose
causal equations are known but hidden from the learner, so every claim can be checked.

## Why this approach stands out

- **It answers the interventional question directly.** Recommendations come from simulated
  `do()` outcomes, not feature importance.
- **It puts fixes on trial.** The *Intervention Court* replays the causal fix and the naive
  predictive fix on the same incidents in the true simulator and records whether each
  prevented the outage or was a correlation trap.
- **It looks for the smallest fix.** Every lever has a cost, and the optimizer prefers the
  cheapest action that meets the risk target over the most dramatic one.
- **It knows when it is wrong.** Edge stability, refutation and intervals are reported per
  edge and per estimate, and a drift detector re-learns the graph after a regime shift.
- **Its explanations cannot invent facts.** The narrative is template-built from session
  facts and passes a grounding check. An optional LLM may only rephrase it, and any reply
  that adds a number or variable is rejected in favour of the grounded text.
- **Its numbers are reproducible.** Every headline metric in the dashboard is read from an
  evaluation report and names the file and field it came from.

## Impact

- **No more correlation-driven fixes.** In the Intervention Court the naive predictive fix was
  a *trap* (no effect on the true outage) in 39 % of incidents; the causal fix in none.
- **Minimal effective change.** The causal recommendation prevented every evaluated incident
  at a mean cost of 1.98 cost units, and reduced true outage risk by 0.52 on average versus
  0.35 for the naive fix.
- **Adapts to a changing system.** After a regime shift, drift was detected in every run with
  no false alarms, and re-learning raised graph F1 against the new truth from 0.65 to 0.76.
- **Explanations engineers can audit.** Every number in an incident narrative traces back to
  telemetry, events, the learned graph or the court's verdict, so on-call engineers can
  check a summary instead of trusting it.

## Results

All values are read from the reports in [`evaluation/`](evaluation) and can be regenerated
(see [Reproduce the evaluation](#6-reproduce-the-evaluation)). Definitions are in
[docs/evaluation.md](docs/evaluation.md).

| Metric | Value | Source |
|---|---|---|
| Causal graph recovery: directed F1 (precision / recall) | **0.70** (0.64 / 0.78) | `model_report.json` |
| What-if: direction of the intervention effect correct | **0.79** (11 / 14 cases) | `model_report.json` |
| Intervention Court: outage prevented, causal vs naive | **100 % vs 61 %** | `court_report.json` |
| Intervention Court: correlation traps, causal vs naive | **0 % vs 39 %** | `court_report.json` |
| Incidents | **40** (36 evaluated, 4 with no outage to prevent) | `court_report.json` |
| Drift: regime shifts detected / false alarms | **4 / 4**, **0** | `confidence_report.json` |
| Graph F1 after a regime shift: stale → re-learned | **0.65 → 0.76** | `confidence_report.json` |
| Refutation: true edges judged robust | **14 / 14** | `confidence_report.json` |

The naive baseline is a trap in every evaluated bad-deploy incident and in 80 % of config-push
incidents. It does well on traffic spikes and compound incidents, where the strongest
correlate happens to be on the causal path.

**Honest limits.** All evidence comes from a simulated cluster. Discovery can miss or
misorient edges (F1 0.70), unobserved confounders can still bias an edge, and the 95 % effect
intervals covered the true effect in 7 of 14 cases because they are conditional on the learned
graph. These limits are measured and shown, not hidden.

---

## For judges: how to run and test

Everything runs locally and needs no API keys. The evaluation is deterministic for a given
seed; a live session also depends on when you click.

### 1. Prerequisites

| Tool | Version |
|---|---|
| Python | 3.11 or 3.12 (`make setup` uses 3.12) |
| Node.js | 22.12 or newer (for Vite and Vitest) |
| GNU make | optional; plain commands are given below |
| Docker | optional; replaces all of the above (Docker Desktop or Engine with Compose v2) |

### 2. Set up

**Option A: Docker** (no Python or Node needed)

```bash
git clone https://github.com/shreesanth-78/causaltwin.git
cd causaltwin
docker compose up --build     # or: make docker-up
```

Open http://localhost:8080 (the API is also on http://localhost:8000). The API learns the
live-session model in the background on first start (about a minute) and keeps it in a
volume, so later starts are immediate. A mock-only dashboard image builds with
`VITE_USE_MOCK=true docker compose build web`.

**Option B: native**

```bash
git clone https://github.com/shreesanth-78/causaltwin.git
cd causaltwin
cp .env.example .env          # defaults: NARRATION_MODE=mock, no keys
make setup                    # creates the `casualtwin` venv, installs backend[dev] and frontend deps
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

</details>

### 3. Run the API and the dashboard

Use two terminals:

```bash
make api    # FastAPI on http://127.0.0.1:8000  (health: /api/health, docs: /docs)
make web    # dashboard on http://localhost:5173
```

Without make: in `backend/` run
`../casualtwin/Scripts/python -m uvicorn causaltwin.api.main:app --reload --port 8000`
(`../casualtwin/bin/python` on macOS / Linux), and in `frontend/` run `npm run dev`.

The dashboard has two data modes:

| Mode | How | What you see |
|---|---|---|
| **Live** (default) | run the dashboard as above with the API running | the learned model on a simulated cluster: stream telemetry, inject incidents, run `do()`, run the Intervention Court, read the grounded narrative, refute edges |
| **Mock** | create `frontend/.env.development.local` containing `VITE_USE_MOCK=true`, then restart `make web` | an offline walkthrough of the interface with illustrative figures; no API needed |

Every figure on the dashboard is labelled **Evaluated** (read from `evaluation/*.json`),
**Live backend** (the running session) or **Simulated · design placeholder** (mock figures,
not measurements). The header shows **API connected** only when `/api/health` responds.

### 4. A five-minute tour in live mode

1. Open http://localhost:5173 and click **Get Started**, then open **Live Telemetry** and
   **Start session**. The first start learns the graph and model (about 80 s; tick
   *Smaller model* for about 40 s, with less accurate fixes). It is cached afterwards.
2. Press **Resume** at **1×**, inject a **Config push**, and wait until the outage zone appears.
3. Open **Recommendation** and **Run Intervention Court**. Both recommenders see only data up
   to now; the court then judges each fix in forks of the true simulator. With the full model
   the causal fix (for example *grow the DB pool*) is typically **Prevented**, while the naive
   fix (for example *scale out the API tier*) is a **Trap**. Click **Apply** to open the fix in
   **What-If** and compare learned and true outage probability.
4. Open **Confidence & Results**: the evaluated benchmark with each metric's source file, the
   grounded narrative with its *Grounded · N numbers traced* badge, and a table where any
   edge can be refuted with DoWhy.
5. Open **Causal Graph** and click an edge to inspect its stability, refutation and whether it
   lies on the explained causal path. Then **Trigger regime shift**, switch **Live Telemetry**
   to **60×** for about 15 s, and back on **Causal Graph** click **Scan for drift & re-learn**
   to see the edges added and removed.

The same features are available over HTTP; browse http://127.0.0.1:8000/docs.

**Startup time.** Learned models are cached on disk (`.cache/`, or a Docker volume), so only
the very first session waits for learning. Set `WARMUP=full` in `.env` to learn in the
background as soon as the API starts; the start card shows when the model is ready.

### 5. Run the tests and linters

```bash
make test    # backend pytest (201 tests, about 2–3 min) and frontend Vitest (18 tests)
make lint    # ruff check + ruff format --check (backend) and oxlint (frontend)
```

Without make (use `../casualtwin/bin/python` on macOS / Linux):

```bash
cd backend && ../casualtwin/Scripts/python -m pytest -q
cd backend && ../casualtwin/Scripts/python -m ruff check . && ../casualtwin/Scripts/python -m ruff format --check .
cd frontend && npm test && npm run lint && npm run build
```

CI runs the same checks on every pull request.

### 6. Reproduce the evaluation

| Command | Writes | What it measures | Time |
|---|---|---|---|
| `make eval-model` | `evaluation/model_report.json` | graph F1 against the ground truth; what-if accuracy on 14 cases | ≈ 1.5 min |
| `make eval` | `evaluation/court_report.json` | Intervention Court on 40 seeded incidents (4 scenarios × 10 seeds), causal vs naive | ≈ 3 min |
| `make eval-confidence` | `evaluation/confidence_report.json` | edge stability, refutation, interval coverage, drift detection and re-learning | ≈ 7–16 min |

Each report depends only on `RANDOM_SEED` (default 42), so a rerun reproduces the committed
files. With the API running, `GET /api/scoreboard` returns the headline metrics with the
file and field each one came from.

### 7. Optional: LLM narration

Narration works fully offline (`NARRATION_MODE=mock`). To let an LLM rephrase the grounded
narrative, set in `.env`:

| Variable | Meaning |
|---|---|
| `NARRATION_MODE` | `llm` |
| `LLM_PROVIDER` | base URL of a chat-completions endpoint (`POST {url}/chat/completions`) |
| `LLM_API_KEY` | bearer key for that endpoint |
| `LLM_MODEL` | model name |

The reply is used only if it keeps the same sections and passes the grounding check;
otherwise the grounded text is returned with a `fallback_reason`. The LLM never chooses the
fix.

---

## Architecture

```
telemetry + events ──► ingest ──► causal discovery ──► structural model ──► do() simulation
                                   (PCMCI+, lags)      (per-node mechanisms)        │
                                                                                    ▼
      confidence & drift ◄── refutation / stability      recommendation ◄── Intervention Court
                                                         (smallest fix)     (vs naive XGBoost + SHAP)
                                         │
                                         ▼
                      grounded narrative ─► FastAPI (REST + SSE) ─► React dashboard
```

| Layer | Technology |
|---|---|
| Causal discovery and refutation | tigramite (PCMCI+), causal-learn, DoWhy |
| Mechanisms and baseline | LightGBM (linear trees), XGBoost + SHAP |
| API | FastAPI, Pydantic, server-sent events for live streaming |
| Dashboard | React, TypeScript, Vite, Tailwind CSS, React Flow, Recharts |
| Ground truth | seeded structural-causal simulator of a microservices cluster |

```
backend/causaltwin/
  simulator/   ground-truth cluster: causal equations, incidents, do(), regime shifts, streaming
  ingest/      time-aligned frame of metrics, events and outcome
  discovery/   windowed PCMCI+ with event knowledge, baselines, graph evaluation
  model/       learned structural model, do() rollouts, what-if evaluation
  recommend/   levers, minimal-intervention optimizer, Intervention Court
  baseline/    naive XGBoost + SHAP recommender
  confidence/  bootstrap stability, intervals, DoWhy refutation, drift detection
  explain/     narrative facts, grounded narrative, grounding check, optional LLM rephrasing
  api/         FastAPI routes, live sessions, evaluation reports
backend/tests/ pytest suites
frontend/      React dashboard (src/pages, src/live, src/mock)
evaluation/    committed evaluation reports
docs/          methodology, evaluation, architecture
```

## API

All routes are under `/api`; interactive docs at http://127.0.0.1:8000/docs.

| Route | Purpose |
|---|---|
| `GET /health` | service status and narration mode |
| `GET /scenarios`, `GET /graph/truth` | simulator scenarios and the ground-truth causal graph |
| `POST /discovery`, `GET /discovery/{id}`, `GET /discovery/{id}/stability` | run and inspect lagged causal discovery |
| `POST /graph/fuse` | fuse several discoveries with per-edge stability |
| `POST /model`, `GET /model/{id}` | fit the learned structural model on a discovered graph |
| `POST /whatif` | `do()` simulation with and without the intervention, optionally against ground truth |
| `POST /discovery/{id}/bootstrap`, `POST /discovery/{id}/refute` | edge stability bands and DoWhy refutation verdicts |
| `POST /drift` | drift monitor on a simulated stream (optional regime shift) with re-learning |
| `POST /recommend` | smallest fix at decision time, optionally next to the naive baseline; ground-truth verdicts only when `judge: true` |
| `GET /levers`, `GET /regimes` | actionable levers and available regime shifts |
| `POST /live/session`, `GET /live/{sid}`, `POST /live/{sid}/step`, `GET /live/{sid}/stream` | live twin session: state, stepping, server-sent-event stream |
| `POST /live/{sid}/inject`, `/regime`, `/relearn`, `/whatif`, `/recommend` | incidents, regime shifts, drift re-learning, what-if and the Intervention Court on the running cluster |
| `GET /live/{sid}/narrative`, `POST /live/{sid}/refute` | grounded narrative (mode and grounding check) and on-demand refutation of one edge |
| `GET /scoreboard` | evaluated headline metrics with their source report, plus a session's live results |

## Documentation

- [docs/methodology.md](docs/methodology.md): simulator, discovery, structural model,
  recommendation, confidence and drift, live API and dashboard, grounded explanation.
- [docs/evaluation.md](docs/evaluation.md): protocols and full results.
- [docs/architecture.md](docs/architecture.md): modules, session lifecycle, deployment and
  configuration.
- [docs/submission-checklist.md](docs/submission-checklist.md): challenge requirements mapped
  to evidence.
- [docs/deployment.md](docs/deployment.md): public deployment (dashboard on Vercel, API on a
  free Render web service).

## License

MIT, see [LICENSE](LICENSE).
