"""Benchmark comparing Greedy, Conventional CP-SAT, and RAPID on the 400-guest wedding dataset."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.src.domain import Guest, ResilienceContract, VenueConfig
from backend.src.optimization import ReserveStrategy, run_rapid_optimization, solve_greedy_baseline, solve_with_strategy
from backend.src.services.event_service import EventService
from backend.src.repositories import LocalEventRepository


def main() -> None:
    datasets_dir = ROOT / "datasets"
    results_dir = ROOT / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    svc = EventService(LocalEventRepository(data_dir=results_dir / "_tmp"))
    guests = svc._parse_guests_csv((datasets_dir / "synthetic_guests.csv").read_text(encoding="utf-8"))
    venue = VenueConfig.model_validate(json.loads((datasets_dir / "venue.json").read_text(encoding="utf-8")))
    contract = ResilienceContract(eventId="BENCH-400", maxUnexpectedFamilySize=6, additionalWheelchairPositions=2, maxExistingGuestRelocation=5)

    print("Running Greedy Baseline (400 guests)...")
    greedy_plan = solve_greedy_baseline("BENCH-400", guests, venue)

    print("Running Conventional CP-SAT Baseline (400 guests)...")
    conv_plan = solve_with_strategy("BENCH-400", guests, venue, strategy=ReserveStrategy.COMFORT_FIRST, time_limit_seconds=8.0)

    print("Running RAPID Optimizer (400 guests)...")
    t0 = time.perf_counter()
    rapid_res = run_rapid_optimization(
        event_id="BENCH-400",
        guests=guests,
        venue=venue,
        constraints=[],
        contract=contract,
        candidate_time_limit=6.0,
        scenario_time_limit=3.0,
    )
    rapid_ms = int((time.perf_counter() - t0) * 1000)

    summary = {
        "dataset": {"guests": len(guests), "tables": len(venue.tables), "capacity": sum(t.capacity for t in venue.tables)},
        "greedy": {
            "status": greedy_plan.solverStatus.value,
            "validation": greedy_plan.validationStatus.value,
            "preferenceCost": greedy_plan.preferenceCost,
            "runtimeMs": greedy_plan.runtimeMs,
        },
        "conventionalCpSat": {
            "status": conv_plan.solverStatus.value,
            "validation": conv_plan.validationStatus.value,
            "preferenceCost": conv_plan.preferenceCost,
            "runtimeMs": conv_plan.runtimeMs,
        },
        "rapid": {
            "selectedStrategy": rapid_res.selectedPlan.strategyName,
            "status": rapid_res.selectedPlan.solverStatus.value,
            "validation": rapid_res.selectedPlan.validationStatus.value,
            "preferenceCost": rapid_res.selectedPlan.preferenceCost,
            "resilienceScore": rapid_res.selectedPlan.resilienceScore,
            "verifiedCount": rapid_res.selectedPlan.verifiedCount,
            "totalScenarios": rapid_res.selectedPlan.totalScenarios,
            "worstCaseRelocation": rapid_res.selectedPlan.worstCaseRelocation,
            "meanRelocation": rapid_res.selectedPlan.meanRelocation,
            "totalRuntimeMs": rapid_ms,
        },
    }
    out_file = results_dir / "baseline_benchmark.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Saved baseline benchmark to {out_file}")


if __name__ == "__main__":
    main()
