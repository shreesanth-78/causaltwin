# CausalTwin developer commands.
# Run `make api` and `make web` in two separate terminals for local development.

ifeq ($(OS),Windows_NT)
PY := $(subst /,\,$(CURDIR))\casualtwin\Scripts\python.exe
BOOTSTRAP_PY := py -3.12
else
PY := $(CURDIR)/casualtwin/bin/python
BOOTSTRAP_PY := python3.12
endif

.PHONY: help setup dev api web test lint eval eval-confidence eval-model docker-up docker-down

help:
	@echo "setup  - create venv 'casualtwin', install backend[dev] and frontend deps"
	@echo "api    - run FastAPI backend on http://127.0.0.1:8000 (reload)"
	@echo "web    - run Vite frontend on http://localhost:5173"
	@echo "dev    - print how to run api + web together"
	@echo "test   - run backend (pytest) and frontend (Vitest) tests"
	@echo "lint   - run ruff (backend) and oxlint (frontend)"
	@echo "eval   - run the Intervention Court (N=10 seeded incidents per scenario)"
	@echo "eval-confidence - stability, refutation, interval coverage and drift report"
	@echo "eval-model - discovery graph F1 and what-if accuracy report"
	@echo "docker-up - build and run API + dashboard in Docker (http://localhost:8080)"
	@echo "docker-down - stop the Docker stack (the model cache volume is kept)"

setup:
	$(BOOTSTRAP_PY) -m venv casualtwin
	"$(PY)" -m pip install --upgrade pip
	"$(PY)" -m pip install -e "backend[dev]"
	cd frontend && npm install

dev:
	@echo "Run these in two terminals:"
	@echo "  make api"
	@echo "  make web"

api:
	cd backend && "$(PY)" -m uvicorn causaltwin.api.main:app --reload --host 127.0.0.1 --port 8000

web:
	cd frontend && npm run dev

test:
	cd backend && "$(PY)" -m pytest -q
	cd frontend && npm test

lint:
	cd backend && "$(PY)" -m ruff check . && "$(PY)" -m ruff format --check .
	cd frontend && npm run lint

eval:
	cd backend && "$(PY)" -m causaltwin.recommend --seeds 10 --out ../evaluation/court_report.json

eval-confidence:
	cd backend && "$(PY)" -m causaltwin.confidence --out ../evaluation/confidence_report.json

eval-model:
	cd backend && "$(PY)" -m causaltwin.model --out ../evaluation/model_report.json

docker-up:
	docker compose up --build

docker-down:
	docker compose down
