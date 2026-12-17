# AASAN AI — System Architecture (Local Full-Stack Edition)

## Overview
AASAN AI is a resilience-first intelligent event seating platform built for the **Shaadi Seating Solver** problem: seating 400 guests across 42 banquet tables (420 effective positions, 20 strategic spare seats) while respecting winter warmth zones, draught avoidance, wheelchair accessibility, mandatory caregivers, and guest separations—and preparing for last-minute disruptions before the first guest arrives.

## Layered Architecture

1. **Product Layer (`frontend/`)**:
   - **React 18 + TypeScript + Vite + Tailwind CSS**
   - **React Konva (`VenueCanvas.tsx`)**: Interactive top-down banquet floorplan with drag-to-reposition tables, warm zones, heaters, entrances (draught exposure), accessible walkways, and color-coded individual seats.
   - **TanStack Query + Zustand**: Polls asynchronous optimization and simulation jobs (`HTTP 202 Accepted -> GET /jobs/{jobId}`).
   - **Recharts**: Side-by-side relocation comparison charts in the Resilience Laboratory.

2. **Intelligence & Optimization Layer (`backend/src/optimization/`)**:
   - **Google OR-Tools CP-SAT (`model_builder.py`)**: Table-level binary decision variables `x[g, t]` with eligibility pruning, hard constraints (capacity, accessibility, caregiver/grouping, separation, locked assignments, mandatory thermal), and configurable soft constraint weights (`objective.py`).
   - **Adaptive Seating Reserve (`reserve_strategy.py`)**: Shapes spare seat distribution across tables without increasing total venue capacity (Strategies A–F).
   - **Minimum-Disruption Recovery (`recovery_solver.py`)**: Two-stage lexicographic CP-SAT repair minimizing existing guest relocations `M` first, then optional preference degradation.
   - **Infeasibility Diagnostics (`infeasibility.py`)**: Explains structural bottlenecks when no feasible assignment exists.

3. **Resilience & Verification Layer (`backend/src/resilience/`, `backend/src/validation/`)**:
   - **Scenario Generator & Parallel Simulator (`scenario_generator.py`, `simulator.py`)**: Generates explicit disruptions from the organizer's `ResilienceContract` and runs recovery evaluations concurrently via `ThreadPoolExecutor`.
   - **Deterministic Seat Allocator (`seat_allocator.py`)**: Maps table assignments to individual seats, placing wheelchair guests on accessible positions with adjacent caregivers.
   - **Independent Plan Validator (`plan_validator.py`)**: Never trusts solver output blindly; independently verifies all 9 invariants before allowing plan publication.
   - **Resilience Certificate (`certificate.py`)**: Version-bound verification report that automatically flags `OUTDATED` if `inputVersion` changes.

4. **AI Coordinator Layer (`backend/src/ai/`)**:
   - **Hinglish / Hindi / English Interpreter (`coordinator.py`)**: Translates informal organizer notes into Pydantic-validated action proposals with guest disambiguation and strict guardrails (requires organizer confirmation, never overrides mandatory accessibility, never fabricates solver metrics).

5. **Persistence & REST API Layer (`backend/src/repositories/`, `backend/src/services/`, `backend/src/api/`)**:
   - **FastAPI REST API**: Implements event, guest, CSV import, venue, constraint, async job, contract, simulation, comparison, live recovery, certificate, and AI endpoints.
   - **Local Repository with Optimistic Locking**: Persists event bundles locally in `backend/data/` and enforces `event.version == expected_version` on plan publications and live recovery commits (`HTTP 409 Conflict` on stale writes).
