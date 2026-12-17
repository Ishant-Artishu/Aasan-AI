"""Resilience benchmark: Two Identical Weddings on training and unseen test scenarios (Sections 9, 17, 19)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.src.domain import DisruptionScenario, ResilienceContract, VenueConfig
from backend.src.optimization import ReserveStrategy, build_comparison_result, run_rapid_optimization
from backend.src.repositories import LocalEventRepository
from backend.src.resilience import evaluate_plan_against_scenarios
from backend.src.services.event_service import EventService


def main() -> None:
    datasets_dir = ROOT / "datasets"
    results_dir = ROOT / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    svc = EventService(LocalEventRepository(data_dir=results_dir / "_tmp"))
    guests = svc._parse_guests_csv((datasets_dir / "synthetic_guests.csv").read_text(encoding="utf-8"))
    venue = VenueConfig.model_validate(json.loads((datasets_dir / "venue.json").read_text(encoding="utf-8")))
    train_scenarios = [DisruptionScenario.model_validate(s) for s in json.loads((datasets_dir / "training_scenarios.json").read_text(encoding="utf-8"))]
    unseen_scenarios = [DisruptionScenario.model_validate(s) for s in json.loads((datasets_dir / "unseen_test_scenarios.json").read_text(encoding="utf-8"))]

    contract = ResilienceContract(
        eventId="RES-BENCH-400",
        maxUnexpectedFamilySize=6,
        additionalWheelchairPositions=2,
        heatedZoneFailuresTolerated=1,
        tableFailuresTolerated=1,
        maxExistingGuestRelocation=5,
        combinedDisruptionsEnabled=True,
    )

    print("Running RAPID candidate selection on training scenarios...")
    rapid_res = run_rapid_optimization(
        event_id="RES-BENCH-400",
        guests=guests,
        venue=venue,
        constraints=[],
        contract=contract,
        scenarios=train_scenarios,
        candidate_time_limit=6.0,
        scenario_time_limit=3.5,
    )

    conv_plan = rapid_res.conventionalPlan
    aasan_plan = rapid_res.selectedPlan
    conv_train = next(c.scenarioResults for c in rapid_res.candidates if c.plan.planId == conv_plan.planId)
    aasan_train = next(c.scenarioResults for c in rapid_res.candidates if c.plan.planId == aasan_plan.planId)
    train_comp = build_comparison_result("RES-BENCH-400", conv_plan, conv_train, aasan_plan, aasan_train, guests, venue)

    print("Evaluating both plans on UNSEEN held-out test scenarios...")
    conv_unseen = evaluate_plan_against_scenarios(
        conv_plan, unseen_scenarios, guests, venue, [], relocation_budget=contract.maxExistingGuestRelocation, solver_time_limit_seconds=3.5
    )
    aasan_unseen = evaluate_plan_against_scenarios(
        aasan_plan, unseen_scenarios, guests, venue, [], relocation_budget=contract.maxExistingGuestRelocation, solver_time_limit_seconds=3.5
    )
    unseen_comp = build_comparison_result("RES-BENCH-400", conv_plan, conv_unseen, aasan_plan, aasan_unseen, guests, venue)

    output = {
        "trainingComparison": train_comp.model_dump(exclude={"conventionalResults", "aasanResults"}),
        "unseenComparison": unseen_comp.model_dump(exclude={"conventionalResults", "aasanResults"}),
        "candidates": [
            {
                "strategyName": c.plan.strategyName,
                "preferenceCost": c.plan.preferenceCost,
                "resilienceScore": c.plan.resilienceScore,
                "verifiedCount": c.plan.verifiedCount,
                "worstCaseRelocation": c.plan.worstCaseRelocation,
                "meanRelocation": c.plan.meanRelocation,
                "runtimeMs": c.plan.runtimeMs,
            }
            for c in rapid_res.candidates
        ],
    }
    out_file = results_dir / "resilience_benchmark.json"
    out_file.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
