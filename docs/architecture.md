# Architecture

CausalTwin is a Python service that learns and runs a causal model of a system, and a React
dashboard that drives it. Method details are in `methodology.md`; results in `evaluation.md`.

## System overview

```
                 ┌──────────────────────── backend/causaltwin ────────────────────────┐
 telemetry ─►    │ ingest ─► discovery ─► model ─► do() rollouts ─► recommend          │
 + events        │                 │          │                        │                │
                 │          confidence (stability, refutation, intervals, drift)        │
                 │                 │                                    │                │
                 │            explain (facts ─► narrative ─► grounding [─► LLM])        │
                 │                 │                                                     │
                 │   api: FastAPI routes · live sessions · learned-model cache · reports │
                 └─────────────────┬───────────────────────────────────────────────────┘
                                   │ REST + server-sent events (/api)
                 ┌─────────────────▼──────────────── frontend ─────────────────────────┐
                 │ React dashboard: live mode (backend session) or mock mode (src/mock) │
                 └──────────────────────────────────────────────────────────────────────┘
 ground truth:   simulator (seeded structural causal model) — used to generate data and
                 to judge recommendations, never read by the learner
```

## Backend modules (`backend/causaltwin/`)

| Module | Responsibility | Methodology |
|---|---|---|
| `simulator` | ground-truth cluster: causal graph, equations, incidents, `do()`, regime shifts, physical variable ranges (`DOMAINS`), step-wise streaming and forks | §1 |
| `ingest` | `CausalFrame`: time-aligned metrics, event indicators and outcome; windows and preprocessing | §2.1 |
| `discovery` | windowed PCMCI+ with event background knowledge, PC and lagged-regression baselines, graph evaluation, fusion | §2 |
| `model` | learned structural model: per-node mechanisms on discovered parents, batched `do()` rollouts, comparison with the truth; `python -m causaltwin.model` writes the model report | §3 |
| `recommend` | levers and costs, minimal-intervention optimizer, Intervention Court; `python -m causaltwin.recommend` writes the court report | §4 |
| `baseline` | naive XGBoost + SHAP recommender (the correlation trap) | §4.3 |
| `confidence` | bootstrap stability, ensemble effect intervals, DoWhy refutation, drift detection and re-learning; `python -m causaltwin.confidence` writes the confidence report | §5 |
| `explain` | narrative facts, deterministic narrative, grounding check, optional LLM rephrasing | §7 |
| `api` | FastAPI app (`main.py`), offline routes (`routes.py`, `schemas.py`, `store.py`), live sessions (`live.py`), learned-model cache and warm-up (`learned.py`), evaluation reports for the scoreboard (`reports.py`) | §3.5, §6, §7.6, §8 |

`config.py` reads every setting from the environment or `.env` (table below).

## Live session lifecycle

1. `POST /api/live/session` takes the **learned side** (graph and model) from
   `api/learned.py`: memory, then the disk cache, and otherwise it learns and saves it.
2. The session owns a `StreamingSimulator`, steps a quiet 1440-minute pre-roll (the drift
   reference), and keeps its telemetry, graph versions, court results and refutations.
3. Commands on a session (step, stream tick, inject, regime, re-learn, what-if, recommend)
   are serialised by the session's lock; slow refutations run outside it.
4. Sessions live in a bounded in-memory store (8). After an API restart a session is gone;
   the dashboard detects the 404 and returns to the start card.

## Frontend (`frontend/src/`)

| Part | Responsibility |
|---|---|
| `App.tsx`, `router.ts`, `components/Shell.tsx` | hash routing, sidebar, header with API health; every page inside an error boundary |
| `pages/` | one component per page; live-capable pages switch between mock and live data |
| `live/` | shared live session (`LiveProvider`, `SessionGate`), live what-if and Intervention Court |
| `useLive.ts` | session state, SSE stream with reconnects, commands |
| `api.ts`, `http.ts` | typed API client: per-call timeouts, retries for reads, readable errors |
| `mock/`, `content.ts`, `config.ts` | mock data layer, all copy, switches (`VITE_USE_MOCK`) and status config |
| `insights.ts`, `components/EdgeInspector.tsx` | refutation, confidence and grounding labels; the edge inspector |

## Running it

| Mode | Command | URLs |
|---|---|---|
| Native | `make api` and `make web` | API http://127.0.0.1:8000, dashboard http://localhost:5173 (Vite proxies `/api`) |
| Native, mock only | `VITE_USE_MOCK=true` in `frontend/.env.development.local`, then `make web` | dashboard only, no API |
| Docker | `docker compose up --build` (or `make docker-up`) | dashboard http://localhost:8080 (nginx proxies `/api`), API http://localhost:8000 |
| Public | dashboard on Vercel (`VITE_API_BASE` = the API origin), API on a free Render web service (`render.yaml`); see `deployment.md` | `https://<project>.vercel.app` |

**Docker images.**

- `backend/Dockerfile`: Python 3.12 slim, the package and its dependencies, the
  `evaluation/` reports, a non-root user and a health check on `/api/health`. It is built
  from the repository root.
- `frontend/Dockerfile`: a Node 24 build stage, then nginx. `nginx.conf.template` proxies
  `/api` to `API_UPSTREAM` with buffering off and 900 s timeouts, so the live stream and
  long requests work. The build argument `VITE_USE_MOCK=true` produces a mock-only image.
- `docker-compose.yml` runs both. The API learns the full model in the background at
  startup (`WARMUP=full`) and caches it in the `model-cache` volume. The dashboard starts
  once the API is healthy.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `RANDOM_SEED` | `42` | base seed for every stochastic component |
| `NARRATION_MODE` | `mock` | `mock` or `llm` (§7.4) |
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` | empty | chat-completions base URL, key and model for `llm` mode |
| `CACHE_ENABLED` | `true` | keep learned models on disk |
| `CACHE_DIR` | `<repo>/.cache` (`/data/cache` in Docker) | learned-model cache directory |
| `WARMUP` | `none` (`full` in Docker Compose) | learn `full`, `fast` or `both` in the background at startup |
| `EVALUATION_DIR` | `<repo>/evaluation` (`/app/evaluation` in Docker) | reports read by `/api/scoreboard` |
| `CORS_ORIGINS` | Vite dev URLs | allowed browser origins (JSON list) |
| `VITE_USE_MOCK` (frontend) | unset (live) | `true` for the offline mock data layer |
| `VITE_API_BASE` (frontend) | empty (same origin) | absolute API origin for a separately hosted API |
| `CORS_ORIGIN_REGEX` | empty | extra allowed origins as a regular expression |
| `PREBUILD_MODEL` (image build arg) | `full` | learn the model into the image: `full`, `fast`, `both` or `none` |

## Quality gates

CI runs on every pull request:

- **backend:** `ruff check`, `ruff format --check` and `pytest`;
- **frontend:** `npm run lint`, `npm test` (Vitest) and `npm run build`;
- **docker:** `docker compose config`, building both images, and a smoke test of the
  running stack through the dashboard's proxy (health, page and scoreboard).
