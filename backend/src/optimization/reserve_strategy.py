"""Adaptive Seating Reserve strategies (RAPID Phase 2, Section 7)."""

from __future__ import annotations

from enum import Enum

from ortools.sat.python import cp_model

from .model_builder import BuiltSeatingModel


class ReserveStrategy(str, Enum):
    COMFORT_FIRST = "A_COMFORT_FIRST"
    CONTIGUOUS_FAMILY = "B_CONTIGUOUS_FAMILY"
    ACCESSIBILITY_AWARE = "C_ACCESSIBILITY_AWARE"
    HEATED_ZONE = "D_HEATED_ZONE"
    BALANCED_CONTINGENCY = "E_BALANCED_CONTINGENCY"
    COMBINED_RESERVE = "F_COMBINED_RESERVE"


STRATEGY_LABELS: dict[ReserveStrategy, str] = {
    ReserveStrategy.COMFORT_FIRST: "Candidate A: Comfort-First Baseline",
    ReserveStrategy.CONTIGUOUS_FAMILY: "Candidate B: Contiguous Family Reserve",
    ReserveStrategy.ACCESSIBILITY_AWARE: "Candidate C: Accessibility-Aware Reserve",
    ReserveStrategy.HEATED_ZONE: "Candidate D: Heated-Zone Reserve",
    ReserveStrategy.BALANCED_CONTINGENCY: "Candidate E: Balanced Contingency Reserve",
    ReserveStrategy.COMBINED_RESERVE: "Candidate F: Combined Family, Warmth & Accessibility Reserve",
}


def apply_reserve_strategy(
    built: BuiltSeatingModel,
    strategy: ReserveStrategy,
    warm_zones_active: set[str],
) -> list[cp_model.LinearExpr]:
    """
    Add strategy-specific reserve shaping terms and structural reserve pockets
    without altering total venue capacity or hard safety/accessibility rules.
    """
    model = built.model
    tables = built.tables
    spare = built.spare
    wc_occ = built.wc_occ

    if not tables or strategy == ReserveStrategy.COMFORT_FIRST:
        return list(built.pref_cost_terms)

    # For reserve-first strategies, scale down uneven-occupancy preference penalty indirectly
    # by prioritizing reserve structure alongside family & warmth comfort.
    terms: list[cp_model.LinearExpr] = list(built.pref_cost_terms)

    total_cap = sum(t.capacity for t in tables)
    total_spare = total_cap - len(built.guests)
    if total_spare <= 1:
        return terms

    locked_tables = {g.assignedTableId for g in built.guests if g.locked and g.assignedTableId}
    wc_guests = sum(1 for g in built.guests if g.accessibilityRequired)
    total_acc_pos = sum(min(t.accessiblePositions, t.capacity) for t in tables)
    acc_slack = total_acc_pos - wc_guests

    def add_contiguous_family_terms(target_6_count: int = 2, target_4_count: int = 1, enforce_hard: bool = True) -> None:
        # Eligible tables for large contiguous pockets (prefer tables without locked guests)
        eligible_6 = [t for t in tables if t.capacity >= 6 and t.tableId not in locked_tables]
        eligible_4 = [t for t in tables if t.capacity >= 4 and t.tableId not in locked_tables]

        ge6_vars: list[cp_model.IntVar] = []
        for t in eligible_6:
            b6 = model.NewBoolVar(f"res_ge6_{t.tableId}")
            model.Add(spare[t.tableId] >= 6).OnlyEnforceIf(b6)
            model.Add(spare[t.tableId] <= 5).OnlyEnforceIf(b6.Not())
            ge6_vars.append(b6)

        ge4_vars: list[cp_model.IntVar] = []
        for t in eligible_4:
            b4 = model.NewBoolVar(f"res_ge4_{t.tableId}")
            model.Add(spare[t.tableId] >= 4).OnlyEnforceIf(b4)
            model.Add(spare[t.tableId] <= 3).OnlyEnforceIf(b4.Not())
            ge4_vars.append(b4)

        # Enforce hard reserve pockets only when plenty of total slack exists
        actual_6 = min(target_6_count, len(ge6_vars), max(0, (total_spare - 4) // 6))
        if enforce_hard and actual_6 >= 1 and ge6_vars:
            model.Add(sum(ge6_vars) >= actual_6)

        actual_4 = min(actual_6 + target_4_count, len(ge4_vars), max(0, (total_spare - 2) // 4))
        if enforce_hard and actual_4 >= 1 and ge4_vars:
            model.Add(sum(ge4_vars) >= actual_4)

        if ge6_vars:
            terms.append(-180 * sum(ge6_vars))
        if ge4_vars:
            terms.append(-80 * sum(ge4_vars))

    def add_accessibility_reserve_terms(enforce_hard: bool = True) -> None:
        acc_tables = [t for t in tables if t.accessiblePositions > 0 and t.capacity >= 2]
        if not acc_tables:
            return
        buf_vars: list[cp_model.IntVar] = []
        for t in acc_tables:
            wc_free = model.NewIntVar(0, t.accessiblePositions, f"wc_free_{t.tableId}")
            model.Add(wc_free == t.accessiblePositions - wc_occ[t.tableId])
            has_acc_buf = model.NewBoolVar(f"acc_buf_{t.tableId}")
            model.Add(spare[t.tableId] >= 2).OnlyEnforceIf(has_acc_buf)
            model.Add(wc_free >= 1).OnlyEnforceIf(has_acc_buf)
            buf_vars.append(has_acc_buf)
            terms.append(90 * (1 - has_acc_buf))

        if enforce_hard and acc_slack >= 2 and total_spare >= 6 and len(buf_vars) >= 2:
            model.Add(sum(buf_vars) >= min(2, acc_slack))

    def add_heated_zone_reserve_terms(enforce_hard: bool = True) -> None:
        zone_tables: dict[str, list[str]] = {}
        for t in tables:
            if t.warmZoneId and t.warmZoneId in warm_zones_active:
                zone_tables.setdefault(t.warmZoneId, []).append(t.tableId)
        if not zone_tables:
            return
        warm_cap = sum(len(tids) * 10 for tids in zone_tables.values())
        warm_needed = sum(1 for g in built.guests if g.warmthPreference.value == "HIGH" or g.mandatoryThermal)
        warm_slack = warm_cap - warm_needed

        for zid, tids in zone_tables.items():
            zone_spare = sum(spare[tid] for tid in tids)
            if enforce_hard and warm_slack >= len(zone_tables) * 3 and total_spare >= 8:
                model.Add(zone_spare >= 2)
            shortfall = model.NewIntVar(0, 6, f"warm_shortfall_{zid}")
            model.Add(shortfall >= 4 - zone_spare)
            terms.append(140 * shortfall)

    def add_balanced_contingency_terms() -> None:
        for t in tables:
            has_one = model.NewBoolVar(f"bal_sp1_{t.tableId}")
            model.Add(spare[t.tableId] >= 1).OnlyEnforceIf(has_one)
            model.Add(spare[t.tableId] == 0).OnlyEnforceIf(has_one.Not())
            terms.append(85 * (1 - has_one))

    if strategy == ReserveStrategy.CONTIGUOUS_FAMILY:
        add_contiguous_family_terms(target_6_count=2, target_4_count=1, enforce_hard=True)
    elif strategy == ReserveStrategy.ACCESSIBILITY_AWARE:
        add_accessibility_reserve_terms(enforce_hard=True)
    elif strategy == ReserveStrategy.HEATED_ZONE:
        add_heated_zone_reserve_terms(enforce_hard=True)
    elif strategy == ReserveStrategy.BALANCED_CONTINGENCY:
        add_balanced_contingency_terms()
    elif strategy == ReserveStrategy.COMBINED_RESERVE:
        add_contiguous_family_terms(target_6_count=1, target_4_count=1, enforce_hard=True)
        add_accessibility_reserve_terms(enforce_hard=True)
        add_heated_zone_reserve_terms(enforce_hard=True)

    return terms
