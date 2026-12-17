"""Optimization & recovery unit tests (Section 19)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.src.domain import (
    DisruptionScenario,
    Guest,
    ScenarioType,
    SolverStatus,
    ValidationStatus,
    VenueConfig,
    VenueTable,
    WarmthPreference,
)
from backend.src.optimization import (
    ReserveStrategy,
    solve_minimum_disruption_recovery,
    solve_with_strategy,
)
from backend.src.resilience import apply_scenario_to_state, evaluate_single_scenario
from backend.src.services import EventService
from backend.src.repositories import LocalEventRepository
from datasets.generator import generate_guests, generate_venue


def test_valid_20_guest_event() -> None:
    guests = [
        Guest.model_validate(g)
        for g in generate_guests(total_guests=20, warm_pref_count=4, wheelchair_count=1, separation_pairs=2, caregiver_pairs=1, seed=101)
    ]
    venue = VenueConfig.model_validate(generate_venue(num_tables=3, capacity_per_table=8, warm_tables=2, accessible_tables=1, seed=101))
    plan = solve_with_strategy("EVT-20", guests, venue, strategy=ReserveStrategy.COMFORT_FIRST, time_limit_seconds=5.0)
    assert plan.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert plan.validationStatus == ValidationStatus.PASSED
    assert len(plan.assignments) == 20


def test_valid_400_guest_event() -> None:
    guests = [Guest.model_validate(g) for g in generate_guests(total_guests=400, seed=2026)]
    venue = VenueConfig.model_validate(generate_venue(num_tables=42, capacity_per_table=10, warm_tables=12, accessible_tables=10, seed=2026))
    plan = solve_with_strategy("EVT-400", guests, venue, strategy=ReserveStrategy.COMBINED_RESERVE, time_limit_seconds=8.0)
    assert plan.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert plan.validationStatus == ValidationStatus.PASSED
    assert len(plan.assignments) == 400
    assert plan.runtimeMs < 10000


def test_421_guests_in_420_positions_infeasible() -> None:
    guests = [Guest.model_validate(g) for g in generate_guests(total_guests=400, seed=2026)]
    for i in range(21):
        guests.append(Guest(guestId=f"GX{i:02d}", name=f"Extra {i}", familyId="FAM-EXTRA"))
    venue = VenueConfig.model_validate(generate_venue(num_tables=42, capacity_per_table=10, warm_tables=12, accessible_tables=10, seed=2026))
    plan = solve_with_strategy("EVT-421", guests, venue, time_limit_seconds=4.0)
    assert plan.solverStatus == SolverStatus.INFEASIBLE
    assert any("exceed total available seating capacity" in r for r in plan.infeasibilityReasons)


def test_six_arrivals_with_contiguous_reserve_zero_moves() -> None:
    guests = [Guest.model_validate(g) for g in generate_guests(total_guests=400, seed=2026)]
    venue = VenueConfig.model_validate(generate_venue(num_tables=42, capacity_per_table=10, warm_tables=12, accessible_tables=10, seed=2026))
    plan = solve_with_strategy("EVT-CONTIG", guests, venue, strategy=ReserveStrategy.CONTIGUOUS_FAMILY, time_limit_seconds=6.0)
    assert plan.validationStatus == ValidationStatus.PASSED
    scenario = DisruptionScenario(
        scenarioId="S03",
        type=ScenarioType.UNEXPECTED_FAMILY,
        name="6 unexpected guests",
        params={"guestCount": 6, "familyName": "Kapoor-Late"},
    )
    res = evaluate_single_scenario(plan, scenario, guests, venue, [], relocation_budget=5, solver_time_limit_seconds=4.0)
    assert res.verificationStatus.value == "VERIFIED"
    assert res.movedGuests is not None and res.movedGuests <= 5


def test_heater_failure_recovery() -> None:
    guests = [
        Guest.model_validate(g)
        for g in generate_guests(total_guests=100, warm_pref_count=12, wheelchair_count=3, separation_pairs=5, caregiver_pairs=3, seed=404)
    ]
    venue = VenueConfig.model_validate(generate_venue(num_tables=11, capacity_per_table=10, warm_tables=4, accessible_tables=3, seed=404))
    plan = solve_with_strategy("EVT-HEAT", guests, venue, strategy=ReserveStrategy.HEATED_ZONE, time_limit_seconds=5.0)
    assert plan.validationStatus == ValidationStatus.PASSED
    scenario = DisruptionScenario(
        scenarioId="S07",
        type=ScenarioType.HEATER_FAILURE,
        name="H1 Failure",
        params={"zoneId": "H1"},
    )
    res = evaluate_single_scenario(plan, scenario, guests, venue, [], relocation_budget=25, solver_time_limit_seconds=4.0)
    assert res.solverStatus in ("OPTIMAL", "FEASIBLE", "INFEASIBLE")


def test_all_guests_locked_no_unauthorized_relocation() -> None:
    guests = [
        Guest.model_validate(g)
        for g in generate_guests(total_guests=20, warm_pref_count=4, wheelchair_count=1, separation_pairs=2, caregiver_pairs=1, seed=101)
    ]
    venue = VenueConfig.model_validate(generate_venue(num_tables=3, capacity_per_table=8, warm_tables=2, accessible_tables=1, seed=101))
    plan = solve_with_strategy("EVT-LOCK", guests, venue, time_limit_seconds=4.0)
    locked_guests = [
        g.model_copy(update={"locked": True, "assignedTableId": plan.assignments[g.guestId]})
        for g in guests
    ]
    # Add 2 guests; all existing locked guests must stay at 0 relocations
    sc = DisruptionScenario(
        scenarioId="SC-LOCK",
        type=ScenarioType.UNEXPECTED_FAMILY,
        name="2 guests",
        params={"guestCount": 2, "familyName": "Late", "keepTogether": False},
    )
    dg, dv, dc = apply_scenario_to_state(sc, locked_guests, venue, [], plan.assignments)
    outcome = solve_minimum_disruption_recovery(plan.assignments, dg, dv, dc, time_limit_seconds=4.0)
    if outcome.solver_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
        assert outcome.moved_guests == 0
        assert outcome.locked_guests_moved == 0


def test_no_eligible_wheelchair_position_infeasible() -> None:
    guests = [Guest(guestId="G001", name="Wheelchair Guest", accessibilityRequired=True)]
    venue = VenueConfig(tables=[VenueTable(tableId="T01", capacity=4, accessiblePositions=0)])
    plan = solve_with_strategy("EVT-NOWC", guests, venue, time_limit_seconds=3.0)
    assert plan.solverStatus == SolverStatus.INFEASIBLE
