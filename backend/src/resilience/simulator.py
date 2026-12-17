"""Parallel scenario simulation runner and independent verification (Sections 7, 15, 18)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Optional

from ..domain import (
    Constraint,
    DisruptionScenario,
    Guest,
    ScenarioResult,
    SeatingPlan,
    SolverStatus,
    VenueConfig,
    VerificationStatus,
)
from ..optimization.objective import ObjectiveWeights
from ..optimization.recovery_solver import solve_minimum_disruption_recovery
from ..validation.plan_validator import IndependentPlanValidator
from ..validation.seat_allocator import allocate_seats_deterministically
from .scenario_generator import apply_scenario_to_state


def evaluate_single_scenario(
    plan: SeatingPlan,
    scenario: DisruptionScenario,
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint],
    relocation_budget: int = 5,
    solver_time_limit_seconds: float = 4.0,
    input_version: int = 1,
    weights: ObjectiveWeights | None = None,
) -> ScenarioResult:
    """Evaluate one disruption scenario on a candidate seating plan with independent validation."""
    disrupted_guests, disrupted_venue, disrupted_constraints = apply_scenario_to_state(
        scenario=scenario,
        guests=guests,
        venue=venue,
        constraints=constraints,
        baseline_assignments=plan.assignments,
    )

    outcome = solve_minimum_disruption_recovery(
        baseline_assignments=plan.assignments,
        guests=disrupted_guests,
        venue=disrupted_venue,
        constraints=disrupted_constraints,
        time_limit_seconds=solver_time_limit_seconds,
        num_workers=1,
        weights=weights,
    )

    # Timeout / unresolved -> UNVERIFIED (never classified as FAILED / mathematically impossible)
    if outcome.solver_status in (SolverStatus.UNKNOWN, SolverStatus.MODEL_INVALID):
        return ScenarioResult(
            scenarioId=scenario.scenarioId,
            scenarioName=scenario.name,
            scenarioType=scenario.type,
            candidateId=plan.planId,
            solverStatus=outcome.solver_status.value,
            verificationStatus=VerificationStatus.UNVERIFIED,
            movedGuests=None,
            newGuestsAccommodated=0,
            lockedGuestsMoved=0,
            hardConstraintViolations=0,
            executionTimeMs=outcome.execution_time_ms,
            withinBudget=False,
            failureReason=outcome.failure_reason or "Solver timeout before proving feasibility.",
        )

    if outcome.solver_status == SolverStatus.INFEASIBLE:
        return ScenarioResult(
            scenarioId=scenario.scenarioId,
            scenarioName=scenario.name,
            scenarioType=scenario.type,
            candidateId=plan.planId,
            solverStatus=outcome.solver_status.value,
            verificationStatus=VerificationStatus.FAILED,
            movedGuests=None,
            newGuestsAccommodated=0,
            lockedGuestsMoved=0,
            hardConstraintViolations=0,
            executionTimeMs=outcome.execution_time_ms,
            withinBudget=False,
            failureReason=outcome.failure_reason or "Recovery proven infeasible.",
            overflowSuggestion=outcome.overflow_suggestion,
        )

    # Independently validate the recovered plan
    seat_allocations, _ = allocate_seats_deterministically(
        assignments=outcome.assignments,
        guests=disrupted_guests,
        venue=disrupted_venue,
    )
    locked_baseline = {
        g.guestId: plan.assignments[g.guestId]
        for g in disrupted_guests
        if g.locked and g.guestId in plan.assignments
    }
    validator = IndependentPlanValidator()
    report = validator.validate(
        assignments=outcome.assignments,
        seat_allocations=seat_allocations,
        guests=disrupted_guests,
        venue=disrupted_venue,
        constraints=disrupted_constraints,
        expected_input_version=input_version,
        plan_input_version=input_version,
        locked_baseline=locked_baseline,
    )

    moved = outcome.moved_guests if outcome.moved_guests is not None else 0
    within_budget = moved <= relocation_budget
    verified = report.passed and within_budget

    failure_reason = None
    if not report.passed:
        failure_reason = "; ".join(report.errors)
    elif not within_budget:
        failure_reason = f"Required {moved} guest relocations, exceeding contract budget K={relocation_budget}."

    return ScenarioResult(
        scenarioId=scenario.scenarioId,
        scenarioName=scenario.name,
        scenarioType=scenario.type,
        candidateId=plan.planId,
        solverStatus=outcome.solver_status.value,
        verificationStatus=VerificationStatus.VERIFIED if verified else VerificationStatus.FAILED,
        movedGuests=moved,
        newGuestsAccommodated=outcome.new_guests_accommodated,
        lockedGuestsMoved=outcome.locked_guests_moved,
        hardConstraintViolations=report.violationCount,
        executionTimeMs=outcome.execution_time_ms,
        withinBudget=within_budget,
        relocations=outcome.relocations,
        newAssignments=outcome.assignments,
        failureReason=failure_reason,
    )


def evaluate_plan_against_scenarios(
    plan: SeatingPlan,
    scenarios: list[DisruptionScenario],
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint],
    relocation_budget: int = 5,
    solver_time_limit_seconds: float = 4.0,
    max_workers: int = 6,
    input_version: int = 1,
    weights: ObjectiveWeights | None = None,
    on_scenario_done: Optional[Callable[[ScenarioResult], None]] = None,
) -> list[ScenarioResult]:
    """Run all scenarios in parallel using ThreadPoolExecutor (local Step Functions Map equivalent)."""
    results_by_idx: dict[int, ScenarioResult] = {}
    worker_count = max(1, min(max_workers, len(scenarios)))

    with ThreadPoolExecutor(max_workers=worker_count) as pool:
        future_map = {
            pool.submit(
                evaluate_single_scenario,
                plan,
                sc,
                guests,
                venue,
                constraints,
                relocation_budget,
                solver_time_limit_seconds,
                input_version,
                weights,
            ): idx
            for idx, sc in enumerate(scenarios)
        }
        for fut in as_completed(future_map):
            idx = future_map[fut]
            res = fut.result()
            results_by_idx[idx] = res
            if on_scenario_done is not None:
                on_scenario_done(res)

    return [results_by_idx[i] for i in range(len(scenarios))]
