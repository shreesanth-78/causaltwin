# CausalTwin frontend

React + TypeScript + Vite + Tailwind, with `@xyflow/react` and `recharts`. `npm run dev` serves on
http://localhost:5173 and proxies `/api` to the backend at http://127.0.0.1:8000.

## Pages

A landing page (`#/`) and a sidebar workspace with hash routes: Overview (Intervention Court),
The Problem, How It Works, Causal Graph, Live Telemetry, What-If, Recommendation, Confidence &
Results, Requirements, Architecture, Methods & Limits and Roadmap.

## Data

- **Mock mode.** Set `VITE_USE_MOCK=true` (for example in `.env.development.local`). Every figure
  then comes from `src/mock/` and is labelled "Simulated demo data".
- **Live mode.** Leave `VITE_USE_MOCK` unset (or `false`) and run `make api`. Live Telemetry,
  Causal Graph, What-If and Recommendation then start one shared backend session
  (`POST /api/live/session`) and use its SSE stream, inject / regime / relearn, what-if and
  recommend endpoints; those panels are labelled "Live backend". Overview, Confidence & Results
  and the explainer pages keep their mock figures, labelled "Simulated demo data".
- **API health.** The header polls `GET /api/health` and shows "API connected" only when it
  succeeds.

## Where things live

- `src/content.ts`: all copy.
- `src/config.ts`: switches, phase / requirement status and project placeholders.
- `src/mock/`: the mock data layer.
- `src/pages/`: one component per page; `src/components/`: shell and shared UI.

## Provenance and tests

Figures are labelled by where they come from: **Evaluated** (`/api/scoreboard`, read from
`evaluation/*.json`), **Live backend** (the running session) or **Simulated · design
placeholder** (`src/mock`). `npm test` runs the Vitest suites (insight labels, mock data layer).
