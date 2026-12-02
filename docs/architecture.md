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
  - `model` — structural causal model fitting and interventions
  - `recommend` — smallest-fix search
  - `confidence` — uncertainty / confidence scoring
  - `baseline` — correlation and ML baselines for comparison
  - `explain` — narration of findings (`NARRATION_MODE=mock|llm`)
  - `api` — FastAPI HTTP layer
- `frontend/` — React + Vite UI (causal graph view, what-if panel, charts)
