# Architecture

_Stub — filled in as phases land._

- `backend/causaltwin/` — Python package
  - `simulator` — synthetic system + fault injection with known causal ground truth
    (`graph.py` DAG, `events.py` scenarios, `scm.py` equations + simulator,
    `interventions.py` `do()` and outage probabilities; spec in `methodology.md` §1)
  - `ingest` — `CausalFrame`: time-aligned metrics, event indicators and outcome from the
    simulator or tables/CSV; windows and discovery preprocessing (`methodology.md` §2.1)
  - `discovery` — windowed PCMCI+ with event background knowledge, PC and lagged-regression
    baselines, evaluation against ground truth (`methodology.md` §2.3–2.6)
  - `model` — learned structural model: per-node equations on discovered parents, forward
    `do()` rollouts, comparison with the simulator (`methodology.md` §3)
  - `recommend` — levers, minimal-intervention optimizer, Intervention Court (`methodology.md` §4)
  - `confidence`: bootstrap edge stability, effect intervals, DoWhy refutations, drift
    detection and re-learning (`methodology.md` §5)
  - `baseline` — naive XGBoost + SHAP recommender (the Correlation Trap)
  - `explain`: narrative facts, deterministic narrative, grounding check and optional LLM
    rephrasing (`NARRATION_MODE=mock|llm`, `methodology.md` §7)
  - `api` — FastAPI HTTP layer: routes, Pydantic schemas, in-memory store (`methodology.md` §3.5);
    `live.py` sessions (§6), `reports.py` evaluation reports for the scoreboard (§7.6)
- `backend/causaltwin/simulator/stream.py`: step-wise simulator behind live sessions
- `frontend/`: React + TypeScript + Vite + Tailwind dashboard (`useLive` hook for
  session / stream state; telemetry, causal graph, simulation, what-if and
  recommendation panels), talking to `/api/live/*` (`methodology.md` §6)
