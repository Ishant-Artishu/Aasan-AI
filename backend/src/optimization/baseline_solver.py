"""Baseline solvers: greedy seating and conventional comfort-first CP-SAT (Section 7 & 19)."""

from __future__ import annotations

import time
import uuid

from ortools.sat.python import cp_model

from ..domain import (
    Constraint,
    Guest,
    RsvpStatus,
    SeatingPlan,
    SolverStatus,
    ValidationStatus,
    VenueConfig,
)
from ..validation.plan_validator import IndependentPlanValidator
from ..validation.seat_allocator import allocate_seats_deterministically
from .infeasibility import explain_infeasibility
from .model_builder import SeatingModelBuilder, map_cp_status
from .objective import ObjectiveWeights, compute_preference_cost
from .reserve_strategy import STRATEGY_LABELS, ReserveStrategy, apply_reserve_strategy


def solve_with_strategy(
    event_id: str,
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint] | None = None,
    strategy: ReserveStrategy = ReserveStrategy.COMFORT_FIRST,
    time_limit_seconds: float = 8.0,
    num_workers: int = 2,
    input_version: int = 1,
    plan_version: int = 1,
    weights: ObjectiveWeights | None = None,
    algorithm_label: str | None = None,
) -> SeatingPlan:
    """Solve initial seating with CP-SAT for a given reserve strategy and independently validate it."""
    start = time.perf_counter()
    builder = SeatingModelBuilder(weights=weights)
    built = builder.build(guests=guests, venue=venue, constraints=constraints)

    plan_id = f"PLAN-{uuid.uuid4().hex[:8].upper()}"
    label = algorithm_label or (
        "CONVENTIONAL_CP_SAT" if strategy == ReserveStrategy.COMFORT_FIRST else f"RAPID_{strategy.value}"
    )

    if built.early_infeasible_reason:
        reasons = explain_infeasibility(guests, venue, constraints)
        if built.early_infeasible_reason not in reasons:
            reasons.insert(0, built.early_infeasible_reason)
        return SeatingPlan(
            planId=plan_id,
            eventId=event_id,
            version=plan_version,
            inputVersion=input_version,
            algorithm=label,
            strategyName=STRATEGY_LABELS[strategy],
            solverStatus=SolverStatus.INFEASIBLE,
            validationStatus=ValidationStatus.FAILED,
            infeasibilityReasons=reasons,
            runtimeMs=int((time.perf_counter() - start) * 1000),
        )

    warm_zones_active = venue.active_warm_zones()
    obj_terms = apply_reserve_strategy(built, strategy, warm_zones_active)
    if obj_terms:
        built.model.Minimize(sum(obj_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_seconds
    solver.parameters.num_search_workers = num_workers
    solver.parameters.random_seed = 42

    raw_status = solver.Solve(built.model)
    status = map_cp_status(raw_status)
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    if status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
        reasons = explain_infeasibility(guests, venue, constraints) if status == SolverStatus.INFEASIBLE else [
            f"Solver stopped with status {status.value} within {time_limit_seconds}s budget."
        ]
        return SeatingPlan(
            planId=plan_id,
            eventId=event_id,
            version=plan_version,
            inputVersion=input_version,
            algorithm=label,
            strategyName=STRATEGY_LABELS[strategy],
            solverStatus=status,
            validationStatus=ValidationStatus.FAILED,
            infeasibilityReasons=reasons,
            runtimeMs=elapsed_ms,
        )

    assignments: dict[str, str] = {}
    for g in built.guests:
        for t in built.tables:
            var = built.x.get((g.guestId, t.tableId))
            if var is not None and solver.Value(var) == 1:
                assignments[g.guestId] = t.tableId
                break

    seat_allocations, table_reserve = allocate_seats_deterministically(
        assignments=assignments, guests=guests, venue=venue
    )
    pref_cost = compute_preference_cost(assignments, guests, venue, constraints, weights)

    validator = IndependentPlanValidator()
    report = validator.validate(
        assignments=assignments,
        seat_allocations=seat_allocations,
        guests=guests,
        venue=venue,
        constraints=constraints,
        expected_input_version=input_version,
        plan_input_version=input_version,
    )

    return SeatingPlan(
        planId=plan_id,
        eventId=event_id,
        version=plan_version,
        inputVersion=input_version,
        algorithm=label,
        strategyName=STRATEGY_LABELS[strategy],
        solverStatus=status,
        preferenceCost=pref_cost,
        assignments=assignments,
        seatAllocations=seat_allocations,
        tableReserve=table_reserve,
        validationStatus=ValidationStatus.PASSED if report.passed else ValidationStatus.FAILED,
        validationReport=report,
        runtimeMs=elapsed_ms,
    )


def solve_greedy_baseline(
    event_id: str,
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint] | None = None,
    input_version: int = 1,
) -> SeatingPlan:
    """Simple greedy seating baseline for benchmarking against CP-SAT and RAPID (Section 19)."""
    start = time.perf_counter()
    confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
    avail_tables = [t for t in venue.tables if t.available]
    occ: dict[str, int] = {t.tableId: 0 for t in avail_tables}
    wc_occ: dict[str, int] = {t.tableId: 0 for t in avail_tables}
    assignments: dict[str, str] = {}

    # Place locked guests first, then wheelchair, then remaining sorted by family
    ordered = sorted(
        confirmed,
        key=lambda g: (
            not g.locked,
            not g.accessibilityRequired,
            not g.mandatoryThermal,
            g.familyId,
            g.guestId,
        ),
    )

    # Build quick separation lookup
    sep: dict[str, set[str]] = {}
    for g in confirmed:
        sep[g.guestId] = set(g.mustNotSitWith)

    table_members: dict[str, set[str]] = {t.tableId: set() for t in avail_tables}
    failed = False

    for g in ordered:
        placed = False
        if g.locked and g.assignedTableId in occ:
            tid = g.assignedTableId
            assignments[g.guestId] = tid
            occ[tid] += 1
            if g.accessibilityRequired:
                wc_occ[tid] += 1
            table_members[tid].add(g.guestId)
            placed = True
        else:
            # Prefer tables that already hold family members, then warm/accessible
            def score_table(t: object) -> tuple[int, int, str]:
                t_obj = t
                same_fam = sum(1 for m in table_members[t_obj.tableId] if next((x.familyId for x in confirmed if x.guestId == m), None) == g.familyId)
                return (-same_fam, occ[t_obj.tableId], t_obj.tableId)

            for t in sorted(avail_tables, key=score_table):
                if occ[t.tableId] >= t.capacity:
                    continue
                if g.accessibilityRequired and wc_occ[t.tableId] >= t.accessiblePositions:
                    continue
                if any(m in sep.get(g.guestId, set()) for m in table_members[t.tableId]):
                    continue
                assignments[g.guestId] = t.tableId
                occ[t.tableId] += 1
                if g.accessibilityRequired:
                    wc_occ[t.tableId] += 1
                table_members[t.tableId].add(g.guestId)
                placed = True
                break
        if not placed:
            failed = True
            break

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    plan_id = f"PLAN-GREEDY-{uuid.uuid4().hex[:6].upper()}"
    if failed:
        return SeatingPlan(
            planId=plan_id,
            eventId=event_id,
            version=1,
            inputVersion=input_version,
            algorithm="GREEDY_BASELINE",
            strategyName="Greedy Sequential Baseline",
            solverStatus=SolverStatus.INFEASIBLE,
            validationStatus=ValidationStatus.FAILED,
            infeasibilityReasons=["Greedy heuristic failed to satisfy all constraints."],
            runtimeMs=elapsed_ms,
        )

    seat_allocations, table_reserve = allocate_seats_deterministically(assignments, guests, venue)
    pref_cost = compute_preference_cost(assignments, guests, venue, constraints)
    validator = IndependentPlanValidator()
    report = validator.validate(
        assignments=assignments,
        seat_allocations=seat_allocations,
        guests=guests,
        venue=venue,
        constraints=constraints,
        expected_input_version=input_version,
        plan_input_version=input_version,
    )
    return SeatingPlan(
        planId=plan_id,
        eventId=event_id,
        version=1,
        inputVersion=input_version,
        algorithm="GREEDY_BASELINE",
        strategyName="Greedy Sequential Baseline",
        solverStatus=SolverStatus.FEASIBLE,
        preferenceCost=pref_cost,
        assignments=assignments,
        seatAllocations=seat_allocations,
        tableReserve=table_reserve,
        validationStatus=ValidationStatus.PASSED if report.passed else ValidationStatus.FAILED,
        validationReport=report,
        runtimeMs=elapsed_ms,
    )
