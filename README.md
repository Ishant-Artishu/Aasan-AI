# AASAN AI — Resilience-First Intelligent Event Seating Platform

> **Designed for certainty. Prepared for chaos.**
> Optimize empty seats as well as occupied ones, and verify how much disruption a seating plan can withstand before the first guest arrives.

This repository implements the complete **AASAN AI** platform (optimization engine, RAPID algorithm, independent verification engine, Seating Resilience Contract, Two Identical Weddings comparative simulator, Live Wedding Control, Resilience Certificate, Hinglish/Hindi/English AI Wedding Coordinator, FastAPI REST API, React + Konva frontend, synthetic datasets, and reproducible benchmarks) for local execution without AWS deployment dependencies.

## Repository Structure

```text
AASAN/
├── backend/
│   ├── src/
│   │   ├── ai/            # Hinglish/Hindi/English AI Wedding Coordinator + guardrails
│   │   ├── api/           # FastAPI REST endpoints (async HTTP 202 jobs, optimistic locking)
│   │   ├── domain/        # Pydantic models (Guest, VenueConfig, Constraint, SeatingPlan, Certificate)
│   │   ├── optimization/  # OR-Tools CP-SAT model builder, RAPID, Reserve Strategies A-F, Recovery, Infeasibility
│   │   ├── repositories/  # Local JSON persistence with event.version optimistic locking
│   │   ├── resilience/    # Contract scenario generator, parallel simulator, scorer, certificate builder
│   │   ├── services/      # Event CRUD, CSV import, async RAPID/simulation orchestration, live recovery
│   │   └── validation/    # Deterministic seat allocator, input validator, 9-check independent validator
│   ├── tests/             # Pytest unit, optimization, validation, AI, and FastAPI integration tests
│   ├── requirements.txt
│   └── run_server.py
├── frontend/
│   ├── src/
│   │   ├── components/    # React Konva VenueCanvas, AI Coordinator Drawer, EventShell, UI primitives
│   │   ├── pages/         # LandingPage, Dashboard, GuestManager, VenueDesigner, ResilienceLab, LiveControl, Certificate
│   │   ├── services/      # Typed REST API client
│   │   ├── stores/        # Zustand UI state
│   │   └── __tests__/     # Vitest component tests
│   └── package.json
├── datasets/              # Deterministic synthetic 400-guest, 100-guest, 20-guest datasets & scenarios
├── benchmarks/            # Greedy vs CP-SAT vs RAPID & Two Identical Weddings benchmark scripts
└── docs/                  # ARCHITECTURE.md, RAPID_ALGORITHM.md, API_SPEC.md, EXPERIMENTS.md
```

## Quick Start (Local Development)

### 1. Backend (Python + FastAPI + Google OR-Tools CP-SAT)
```bash
cd backend
# Activate the virtual environment (Windows)
.venv\Scripts\activate
python run_server.py
```
The backend API listens on `http://127.0.0.1:8000` (interactive OpenAPI docs at `http://127.0.0.1:8000/docs`).

### 2. Frontend (React + TypeScript + Vite + React Konva)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and click **Try a 400-Guest Wedding** to load the synthetic Sharma Wedding demonstration immediately.

## Running Tests & Benchmarks

- **Backend tests (Pytest — 18 tests)**:
  ```bash
  backend\.venv\Scripts\python.exe -m pytest backend\tests -v
  ```
- **Frontend build & unit tests (Vitest — 2 tests)**:
  ```bash
  cd frontend
  npm run build
  npm test
  ```
- **400-Guest Benchmarks**:
  ```bash
  backend\.venv\Scripts\python.exe benchmarks\baseline_benchmark.py
  backend\.venv\Scripts\python.exe benchmarks\resilience_benchmark.py
  ```

See [EXPERIMENTS.md](docs/EXPERIMENTS.md) for measured benchmark results.
