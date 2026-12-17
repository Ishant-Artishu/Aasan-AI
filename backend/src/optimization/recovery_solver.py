"""Minimum-disruption recovery solver (RAPID Phase 4, Section 7)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

from ortools.sat.python import cp_model

from ..domain import (
    Constraint,
    Guest,
    RelocationDetail,
    RsvpStatus,
    SolverStatus,
    VenueConfig,
)
from .infeasibility import explain_infeasibility
from .model_builder import SeatingModelBuilder, map_cp_status
from .objective import ObjectiveWeights


@dataclass
class RecoveryOutcome:
    """Result of minimum-disruption lexicographic recovery."""

    solver_status: SolverStatus
    assignments: dict[str, str]
    moved_guests: Optional[int]
    new_guests_accommodated: int
    locked_guests_moved: int
    relocations: list[RelocationDetail]
    execution_time_ms: int
    failure_reason: Optional[str] = None
    overflow_suggestion: Optional[str] = None


def solve_minimum_disruption_recovery(
    baseline_assignments: dict[str, str],
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint] | None = None,
    time_limit_seconds: float = 4.0,
    num_workers: int = 1,
    weights: ObjectiveWeights | None = None,
) -> RecoveryOutcome:
    """
    Lexicographic minimum-disruption repair (Section 7 Phase 4):
      Priority 1: Preserve all hard constraints
      Priority 2: Accommodate all required confirmed guests
      Priority 3: Preserve locked assignments (already enforced as hard constraint)
      Priority 4: Minimize M = sum_{g in G_existing} (1 - x[g, t_old])
      Priority 5: Minimize optional preference degradation subject to M <= M_best
    """
    start = time.perf_counter()
    confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
    existing_ids = {g.guestId for g in confirmed if g.guestId in baseline_assignments}
    new_guest_ids = {g.guestId for g in confirmed if g.guestId not in baseline_assignments}

    # Ensure locked guests retain their baseline table if not already set on Guest
    guests_for_model: list[Guest] = []
    for g in guests:
        if g.locked and not g.assignedTableId and g.guestId in baseline_assignments:
            guests_for_model.append(g.model_copy(update={"assignedTableId": baseline_assignments[g.guestId]}))
        else:
            guests_for_model.append(g)

    builder = SeatingModelBuilder(weights=weights)
    built = builder.build(
        guests=guests_for_model,
        venue=venue,
        constraints=constraints,
        previous_assignments=baseline_assignments,
        include_soft_terms=False,
    )

    if built.early_infeasible_reason:
        reasons = explain_infeasibility(guests_for_model, venue, constraints)
        overflow = _build_overflow_suggestion(guests_for_model, venue, len(new_guest_ids))
        return RecoveryOutcome(
            solver_status=SolverStatus.INFEASIBLE,
            assignments={},
            moved_guests=None,
            new_guests_accommodated=0,
            locked_guests_moved=0,
            relocations=[],
            execution_time_ms=int((time.perf_counter() - start) * 1000),
            failure_reason=built.early_infeasible_reason or "; ".join(reasons),
            overflow_suggestion=overflow,
        )

    # Warm-start hints from baseline_assignments so CP-SAT starts near M=0!
    for (gid, tid), var in built.x.items():
        if gid in existing_ids:
            built.model.AddHint(var, 1 if baseline_assignments.get(gid) == tid else 0)

    # Build relocation expression M = sum_{g in existing} (1 - x[g, t_old])
    move_terms: list[cp_model.LinearExpr] = []
    for g in built.guests:
        if g.guestId in existing_ids:
            old_t = baseline_assignments[g.guestId]
            var_old = built.x.get((g.guestId, old_t))
            if var_old is not None:
                move_terms.append(1 - var_old)
            else:
                # Old table became unavailable or ineligible -> mandatory move
                move_terms.append(1)

    m_expr = sum(move_terms) if move_terms else 0

    # Stage 1: Strictly minimize relocations M (lexicographic primary objective)
    stage1_budget = max(0.5, time_limit_seconds * 0.7)
    built.model.Minimize(m_expr)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = stage1_budget
    solver.parameters.num_search_workers = num_workers
    solver.parameters.random_seed = 42

    raw_status = solver.Solve(built.model)
    status = map_cp_status(raw_status)

    if status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        reasons = (
            explain_infeasibility(guests_for_model, venue, constraints)
            if status == SolverStatus.INFEASIBLE
            else [f"Recovery solver timed out ({status.value}) within {time_limit_seconds}s budget."]
        )
        overflow = _build_overflow_suggestion(guests_for_model, venue, len(new_guest_ids)) if status == SolverStatus.INFEASIBLE else None
        return RecoveryOutcome(
            solver_status=status,
            assignments={},
            moved_guests=None,
            new_guests_accommodated=0,
            locked_guests_moved=0,
            relocations=[],
            execution_time_ms=elapsed_ms,
            failure_reason="; ".join(reasons),
            overflow_suggestion=overflow,
        )

    best_moves = int(round(solver.ObjectiveValue()))

    # Extract stage 1 solution as fallback
    best_assignments: dict[str, str] = {}
    for g in built.guests:
        for t in built.tables:
            var = built.x.get((g.guestId, t.tableId))
            if var is not None and solver.Value(var) == 1:
                best_assignments[g.guestId] = t.tableId
                break

    # Stage 2: Subject to M <= best_moves, minimize preference degradation (only when budget remains)
    remaining_time = time_limit_seconds - (time.perf_counter() - start)
    if remaining_time > 0.45 and new_guest_ids:
        built2 = builder.build(
            guests=guests_for_model,
            venue=venue,
            constraints=constraints,
            previous_assignments=baseline_assignments,
            include_soft_terms=True,
        )
        if not built2.early_infeasible_reason and built2.pref_cost_terms:
            move_terms2: list[cp_model.LinearExpr] = []
            for g in built2.guests:
                if g.guestId in existing_ids:
                    old_t = baseline_assignments[g.guestId]
                    v_old = built2.x.get((g.guestId, old_t))
                    move_terms2.append(1 - v_old if v_old is not None else 1)
            if move_terms2:
                built2.model.Add(sum(move_terms2) <= best_moves)
            built2.model.Minimize(sum(built2.pref_cost_terms))
            for (gid, tid), var in built2.x.items():
                built2.model.AddHint(var, 1 if best_assignments.get(gid) == tid else 0)
            solver2 = cp_model.CpSolver()
            solver2.parameters.max_time_in_seconds = remaining_time
            solver2.parameters.num_search_workers = num_workers
            solver2.parameters.random_seed = 42
            raw_status2 = solver2.Solve(built2.model)
            status2 = map_cp_status(raw_status2)
            if status2 in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
                refined: dict[str, str] = {}
                for g in built2.guests:
                    for t in built2.tables:
                        var = built2.x.get((g.guestId, t.tableId))
                        if var is not None and solver2.Value(var) == 1:
                            refined[g.guestId] = t.tableId
                            break
                if len(refined) == len(built2.guests):
                    best_assignments = refined
                    status = SolverStatus.OPTIMAL if (status == SolverStatus.OPTIMAL and status2 == SolverStatus.OPTIMAL) else SolverStatus.FEASIBLE

    # Compute exact relocation details
    guests_by_id = {g.guestId: g for g in built.guests}
    relocations: list[RelocationDetail] = []
    locked_moved = 0
    for gid in sorted(existing_ids):
        old_t = baseline_assignments[gid]
        new_t = best_assignments.get(gid)
        if new_t and new_t != old_t:
            g_obj = guests_by_id[gid]
            if g_obj.locked:
                locked_moved += 1
            relocations.append(
                RelocationDetail(
                    guestId=gid,
                    guestName=g_obj.name,
                    familyId=g_obj.familyId,
                    fromTableId=old_t,
                    toTableId=new_t,
                )
            )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return RecoveryOutcome(
        solver_status=status,
        assignments=best_assignments,
        moved_guests=len(relocations),
        new_guests_accommodated=len(new_guest_ids),
        locked_guests_moved=locked_moved,
        relocations=relocations,
        execution_time_ms=elapsed_ms,
    )


def _build_overflow_suggestion(guests: list[Guest], venue: VenueConfig, new_guest_count: int) -> str:
    confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
    avail_cap = sum(t.capacity for t in venue.tables if t.available)
    deficit = max(0, len(confirmed) - avail_cap)
    if deficit > 0:
        return (
            f"Overflow fallback (not counted as successful accommodation): "
            f"Add an emergency overflow table of {deficit} seats or place {deficit} arriving guest(s) on standby."
        )
    return (
        "Overflow fallback (not counted as successful accommodation): "
        "Place unseated arriving guests in temporary lounge overflow or request organizer override of soft/locked rules."
    )
