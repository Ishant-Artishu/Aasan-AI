# AASAN AI — Experimental Benchmarks & Results

All measurements below were executed locally on the deterministic 400-guest synthetic dataset (`datasets/synthetic_guests.csv`, `datasets/venue.json`: 400 confirmed guests, 42 tables, 420 total seats, 20 strategic reserve positions, 8 wheelchair guests with 8 caregivers, 50 warm-zone preference guests, 15 separation pairs) using `backend/.venv/Scripts/python.exe`.

## 1. Baseline Solver Comparison (`benchmarks/baseline_benchmark.py`)

| Solver | Status | Independent Validator (9 Checks) | Preference Cost | Resilience Score `R(x)` | Runtime |
| --- | --- | --- | --- | --- | --- |
| Greedy Heuristic | `FEASIBLE` | `FAILED` | 1,467 | — | 348 ms |
| Conventional CP-SAT | `FEASIBLE` | `PASSED` | 4,179 | — | 8,342 ms |
| **AASAN RAPID** (`Candidate D`) | `FEASIBLE` | `PASSED` | 5,599 | **81.82%** (9/11, worst=2, mean=1.0) | 53,833 ms |

## 2. Two Identical Weddings — Training Scenarios (`benchmarks/resilience_benchmark.py`)

Evaluated across 14 explicit disruptions (`S01`–`S14` in `datasets/training_scenarios.json`) with relocation budget `K = 5` and identical minimum-disruption recovery solver:

| Candidate Strategy | Verified | Resilience `R(x)` | Worst-Case Moves | Mean Moves | Preference Cost | Runtime |
| --- | --- | --- | --- | --- | --- | --- |
| **A: Comfort-First Baseline** | 8 / 14 | **57.14%** | 3 | 0.62 | 6,741 | 6,970 ms |
| B: Contiguous Family Reserve | 11 / 14 | 78.57% | 5 | 1.64 | 7,492 | 7,116 ms |
| C: Accessibility-Aware Reserve | 10 / 14 | 71.43% | 4 | 1.10 | 7,304 | 7,100 ms |
| D: Heated-Zone Reserve | 11 / 14 | 78.57% | 5 | 1.55 | 6,007 | 7,116 ms |
| **F: Combined Reserve (Selected)** | **11 / 14** | **78.57%** | **3** | **1.09** | **5,586** | **6,477 ms** |

## 3. Held-Out Unseen Scenarios (`datasets/unseen_test_scenarios.json`, 10 scenarios `U01`–`U10`)

| Plan | Verified | Resilience `R(x)` | Mean Guest Relocation | Worst-Case Relocation | Mandatory Violations |
| --- | --- | --- | --- | --- | --- |
| Conventional Comfort-First (`Candidate A`) | 7 / 10 | 70.0% | 1.29 | 3 | 0 |
| **AASAN RAPID (`Candidate F`)** | **7 / 10** | **70.0%** | **0.86** | **2** | **0** |

**Finding**: Without increasing venue capacity (420 seats in both plans), strategic spare capacity placement improved training scenario recovery from **57.14% to 78.57%** (+21.43 pp) and reduced mean guest relocations on unseen scenarios by **33.3%** (from 1.29 to 0.86), with **0** mandatory violations.
