"""Google OR-Tools CP-SAT model builder for table-level seating optimization (Section 6)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

from ortools.sat.python import cp_model

from ..domain import Constraint, ConstraintType, Guest, RsvpStatus, SolverStatus, VenueConfig, VenueTable
from .objective import ObjectiveWeights


def map_cp_status(status: int) -> SolverStatus:
    """Map OR-Tools CP-SAT status code accurately without masking FEASIBLE as OPTIMAL."""
    if status == cp_model.OPTIMAL:
        return SolverStatus.OPTIMAL
    if status == cp_model.FEASIBLE:
        return SolverStatus.FEASIBLE
    if status == cp_model.INFEASIBLE:
        return SolverStatus.INFEASIBLE
    if status == cp_model.MODEL_INVALID:
        return SolverStatus.MODEL_INVALID
    return SolverStatus.UNKNOWN


@dataclass
class BuiltSeatingModel:
    """Container holding the CP-SAT model, decision variables, and indexed metadata."""

    model: cp_model.CpModel
    x: dict[tuple[str, str], cp_model.IntVar]
    occ: dict[str, cp_model.IntVar]
    spare: dict[str, cp_model.IntVar]
    wc_occ: dict[str, cp_model.IntVar]
    guests: list[Guest]
    tables: list[VenueTable]
    base_cost_terms: list[cp_model.LinearExpr]
    pref_cost_terms: list[cp_model.LinearExpr]
    early_infeasible_reason: Optional[str] = None


class SeatingModelBuilder:
    """Builds table-level CP-SAT models with eligibility pruning and hard/soft constraints."""

    def __init__(self, weights: ObjectiveWeights | None = None) -> None:
        self.weights = weights or ObjectiveWeights()

    def build(
        self,
        guests: list[Guest],
        venue: VenueConfig,
        constraints: list[Constraint] | None = None,
        previous_assignments: dict[str, str] | None = None,
        include_soft_terms: bool = True,
    ) -> BuiltSeatingModel:
        model = cp_model.CpModel()
        confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
        available_tables = [t for t in venue.tables if t.available]
        avail_ids = {t.tableId for t in available_tables}
        active_warm = venue.active_warm_zones()
        constraints = constraints or []

        if not available_tables and confirmed:
            return BuiltSeatingModel(
                model=model, x={}, occ={}, spare={}, wc_occ={},
                guests=confirmed, tables=[], base_cost_terms=[], pref_cost_terms=[],
                early_infeasible_reason="No available tables in venue.",
            )

        total_capacity = sum(t.capacity for t in available_tables)
        if len(confirmed) > total_capacity:
            return BuiltSeatingModel(
                model=model, x={}, occ={}, spare={}, wc_occ={},
                guests=confirmed, tables=available_tables, base_cost_terms=[], pref_cost_terms=[],
                early_infeasible_reason=(
                    f"Confirmed guests ({len(confirmed)}) exceed total available seating capacity ({total_capacity})."
                ),
            )

        wc_count = sum(1 for g in confirmed if g.accessibilityRequired)
        total_acc = sum(min(t.accessiblePositions, t.capacity) for t in available_tables)
        if wc_count > total_acc:
            return BuiltSeatingModel(
                model=model, x={}, occ={}, spare={}, wc_occ={},
                guests=confirmed, tables=available_tables, base_cost_terms=[], pref_cost_terms=[],
                early_infeasible_reason=(
                    f"Guests requiring wheelchair positions ({wc_count}) exceed available accessible positions ({total_acc})."
                ),
            )

        # Gather hard thermal guests from constraints too
        hard_thermal_guests: set[str] = {g.guestId for g in confirmed if g.mandatoryThermal}
        soft_thermal_guests: set[str] = set()
        for c in constraints:
            if c.type == ConstraintType.THERMAL and c.warmZoneRequired:
                for gid in c.guestIds:
                    if c.hard:
                        hard_thermal_guests.add(gid)
                    else:
                        soft_thermal_guests.add(gid)

        # Gather locked guests from Guest.locked or ConstraintType.LOCKED
        locked_target: dict[str, str] = {}
        for g in confirmed:
            if g.locked:
                if not g.assignedTableId or g.assignedTableId not in avail_ids:
                    return BuiltSeatingModel(
                        model=model, x={}, occ={}, spare={}, wc_occ={},
                        guests=confirmed, tables=available_tables,
                        base_cost_terms=[], pref_cost_terms=[],
                        early_infeasible_reason=f"Locked guest {g.guestId} cannot stay at unavailable/missing table {g.assignedTableId}.",
                    )
                locked_target[g.guestId] = g.assignedTableId
        for c in constraints:
            if c.hard and c.type == ConstraintType.LOCKED and c.tableId:
                for gid in c.guestIds:
                    if c.tableId not in avail_ids:
                        return BuiltSeatingModel(
                            model=model, x={}, occ={}, spare={}, wc_occ={},
                            guests=confirmed, tables=available_tables,
                            base_cost_terms=[], pref_cost_terms=[],
                            early_infeasible_reason=f"Locked constraint for {gid} targets unavailable table {c.tableId}.",
                        )
                    locked_target[gid] = c.tableId

        # Create binary decision variables x[g, t] with eligibility pruning
        x: dict[tuple[str, str], cp_model.IntVar] = {}
        for g in confirmed:
            eligible_tables: list[VenueTable] = []
            for t in available_tables:
                if g.guestId in locked_target and t.tableId != locked_target[g.guestId]:
                    continue
                if g.accessibilityRequired and t.accessiblePositions <= 0:
                    continue
                if g.guestId in hard_thermal_guests:
                    in_warm = t.warmZoneId is not None and t.warmZoneId in active_warm
                    if not in_warm or t.nearDraught:
                        continue
                eligible_tables.append(t)

            if not eligible_tables:
                return BuiltSeatingModel(
                    model=model, x={}, occ={}, spare={}, wc_occ={},
                    guests=confirmed, tables=available_tables,
                    base_cost_terms=[], pref_cost_terms=[],
                    early_infeasible_reason=f"Guest {g.guestId} ({g.name}) has 0 eligible tables.",
                )

            for t in eligible_tables:
                x[(g.guestId, t.tableId)] = model.NewBoolVar(f"x_{g.guestId}_{t.tableId}")

        # 1. Unique assignment: sum_t x[g, t] == 1
        for g in confirmed:
            vars_g = [x[(g.guestId, t.tableId)] for t in available_tables if (g.guestId, t.tableId) in x]
            model.AddExactlyOne(vars_g)

        # 2. Table capacity & 3. Accessible capacity
        occ: dict[str, cp_model.IntVar] = {}
        spare: dict[str, cp_model.IntVar] = {}
        wc_occ: dict[str, cp_model.IntVar] = {}
        for t in available_tables:
            t_vars = [x[(g.guestId, t.tableId)] for g in confirmed if (g.guestId, t.tableId) in x]
            occ_var = model.NewIntVar(0, t.capacity, f"occ_{t.tableId}")
            spare_var = model.NewIntVar(0, t.capacity, f"spare_{t.tableId}")
            model.Add(occ_var == sum(t_vars))
            model.Add(spare_var == t.capacity - occ_var)
            occ[t.tableId] = occ_var
            spare[t.tableId] = spare_var

            wc_vars = [
                x[(g.guestId, t.tableId)]
                for g in confirmed
                if g.accessibilityRequired and (g.guestId, t.tableId) in x
            ]
            wc_var = model.NewIntVar(0, min(t.accessiblePositions, t.capacity), f"wc_{t.tableId}")
            model.Add(wc_var == sum(wc_vars))
            wc_occ[t.tableId] = wc_var

        # 4. Mandatory separation pairs (hard)
        confirmed_ids = {g.guestId for g in confirmed}
        sep_pairs: set[tuple[str, str]] = set()
        for g in confirmed:
            for other in g.mustNotSitWith:
                if other in confirmed_ids and other != g.guestId:
                    sep_pairs.add((min(g.guestId, other), max(g.guestId, other)))
        for c in constraints:
            if c.hard and c.type == ConstraintType.SEPARATION and len(c.guestIds) >= 2:
                for i in range(len(c.guestIds)):
                    for j in range(i + 1, len(c.guestIds)):
                        a, b = c.guestIds[i], c.guestIds[j]
                        if a in confirmed_ids and b in confirmed_ids and a != b:
                            sep_pairs.add((min(a, b), max(a, b)))

        for a, b in sep_pairs:
            for t in available_tables:
                va = x.get((a, t.tableId))
                vb = x.get((b, t.tableId))
                if va is not None and vb is not None:
                    model.Add(va + vb <= 1)

        # 5. Mandatory caregiver + mandatory grouping pairs (hard)
        group_pairs: set[tuple[str, str]] = set()
        for g in confirmed:
            if g.caregiverId and g.caregiverId in confirmed_ids and g.caregiverId != g.guestId:
                group_pairs.add((min(g.guestId, g.caregiverId), max(g.guestId, g.caregiverId)))
            for other in g.mustSitWith:
                if other in confirmed_ids and other != g.guestId:
                    group_pairs.add((min(g.guestId, other), max(g.guestId, other)))
        for c in constraints:
            if c.hard and c.type in (ConstraintType.GROUPING, ConstraintType.CAREGIVER) and len(c.guestIds) >= 2:
                base = c.guestIds[0]
                for other in c.guestIds[1:]:
                    if base in confirmed_ids and other in confirmed_ids and base != other:
                        group_pairs.add((min(base, other), max(base, other)))

        for a, b in group_pairs:
            for t in available_tables:
                va = x.get((a, t.tableId))
                vb = x.get((b, t.tableId))
                if va is not None and vb is not None:
                    model.Add(va == vb)
                elif va is not None and vb is None:
                    model.Add(va == 0)
                elif vb is not None and va is None:
                    model.Add(vb == 0)

        # --- Soft constraint objective terms ---
        pref_terms: list[cp_model.LinearExpr] = []
        if not include_soft_terms:
            return BuiltSeatingModel(
                model=model,
                x=x,
                occ=occ,
                spare=spare,
                wc_occ=wc_occ,
                guests=confirmed,
                tables=available_tables,
                base_cost_terms=[],
                pref_cost_terms=[],
            )
        w = self.weights

        for g in confirmed:
            for t in available_tables:
                var = x.get((g.guestId, t.tableId))
                if var is None:
                    continue
                in_warm = t.warmZoneId is not None and t.warmZoneId in active_warm
                guest_cost = 0
                if (g.warmthPreference.value == "HIGH" or g.guestId in soft_thermal_guests) and not in_warm:
                    guest_cost += w.grandparentOutsideWarmZone
                if (g.warmthPreference.value == "HIGH" or g.isElder) and t.nearDraught:
                    guest_cost += w.nearDraughtSoftPenalty
                if g.isVip:
                    guest_cost += int(round(t.stageDistance)) * w.vipFarFromStage
                if g.preferredTableId and t.tableId != g.preferredTableId:
                    guest_cost += w.outsidePreferredTable
                if guest_cost > 0:
                    pref_terms.append(guest_cost * var)

        # Family separation soft penalty: minimize (tables used by family - 1)
        families: dict[str, list[Guest]] = defaultdict(list)
        for g in confirmed:
            families[g.familyId].append(g)

        for fid, mems in families.items():
            if len(mems) < 2:
                continue
            fam_table_vars: list[cp_model.IntVar] = []
            for t in available_tables:
                m_vars = [x[(m.guestId, t.tableId)] for m in mems if (m.guestId, t.tableId) in x]
                if not m_vars:
                    continue
                y = model.NewBoolVar(f"fam_{fid}_{t.tableId}")
                for mv in m_vars:
                    model.Add(mv <= y)
                model.Add(y <= sum(m_vars))
                fam_table_vars.append(y)
            if len(fam_table_vars) > 1:
                pref_terms.append(w.familySeparated * (sum(fam_table_vars) - 1))

        # Preferred companions separated
        seen_comp: set[tuple[str, str]] = set()
        for g in confirmed:
            for cid in g.preferredCompanions:
                if cid not in confirmed_ids or cid == g.guestId:
                    continue
                pair = (min(g.guestId, cid), max(g.guestId, cid))
                if pair in seen_comp:
                    continue
                seen_comp.add(pair)
                same_vars: list[cp_model.IntVar] = []
                for t in available_tables:
                    va = x.get((pair[0], t.tableId))
                    vb = x.get((pair[1], t.tableId))
                    if va is not None and vb is not None:
                        same_t = model.NewBoolVar(f"comp_{pair[0]}_{pair[1]}_{t.tableId}")
                        model.Add(same_t <= va)
                        model.Add(same_t <= vb)
                        model.Add(same_t >= va + vb - 1)
                        same_vars.append(same_t)
                if same_vars:
                    is_together = model.NewBoolVar(f"comp_tog_{pair[0]}_{pair[1]}")
                    model.Add(is_together == sum(same_vars))
                    pref_terms.append(w.preferredCompanionSeparated * (1 - is_together))

        # Soft custom constraints
        for idx, c in enumerate(constraints):
            if c.hard:
                continue
            if c.type == ConstraintType.PREFERENCE and c.tableId:
                for gid in c.guestIds:
                    var = x.get((gid, c.tableId))
                    if var is not None:
                        pref_terms.append(c.weight * (1 - var))

        # Uneven occupancy soft penalty
        if available_tables:
            avg_occ = round(len(confirmed) / len(available_tables))
            for t in available_tables:
                dev = model.NewIntVar(0, t.capacity, f"dev_{t.tableId}")
                model.Add(dev >= occ[t.tableId] - avg_occ)
                model.Add(dev >= avg_occ - occ[t.tableId])
                pref_terms.append(w.unevenOccupancy * dev)

        return BuiltSeatingModel(
            model=model,
            x=x,
            occ=occ,
            spare=spare,
            wc_occ=wc_occ,
            guests=confirmed,
            tables=available_tables,
            base_cost_terms=list(pref_terms),
            pref_cost_terms=pref_terms,
        )
