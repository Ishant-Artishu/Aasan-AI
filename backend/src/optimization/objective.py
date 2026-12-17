"""Configurable soft constraint weights and preference cost evaluation (Section 6.3)."""

from __future__ import annotations

from pydantic import BaseModel

from ..domain import Constraint, ConstraintType, Guest, VenueConfig


class ObjectiveWeights(BaseModel):
    """Configurable penalty weights for soft constraints."""

    grandparentOutsideWarmZone: int = 30
    familySeparated: int = 20
    preferredCompanionSeparated: int = 15
    vipFarFromStage: int = 10
    outsidePreferredTable: int = 5
    unevenOccupancy: int = 2
    nearDraughtSoftPenalty: int = 25


def compute_preference_cost(
    assignments: dict[str, str],
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint] | None = None,
    weights: ObjectiveWeights | None = None,
) -> int:
    """Compute exact deterministic preference cost for a given table assignment map."""
    w = weights or ObjectiveWeights()
    tables_by_id = {t.tableId: t for t in venue.tables}
    active_warm_zones = venue.active_warm_zones()
    guests_by_id = {g.guestId: g for g in guests if g.guestId in assignments}

    cost = 0

    # 1. Per-guest penalties
    table_counts: dict[str, int] = {t.tableId: 0 for t in venue.tables if t.available}
    family_tables: dict[str, set[str]] = {}

    for gid, g in guests_by_id.items():
        tid = assignments[gid]
        table = tables_by_id.get(tid)
        if not table:
            continue
        table_counts[tid] = table_counts.get(tid, 0) + 1
        family_tables.setdefault(g.familyId, set()).add(tid)

        in_warm = table.warmZoneId is not None and table.warmZoneId in active_warm_zones
        if g.warmthPreference.value == "HIGH" and not in_warm:
            cost += w.grandparentOutsideWarmZone
        if (g.warmthPreference.value == "HIGH" or g.isElder) and table.nearDraught:
            cost += w.nearDraughtSoftPenalty
        if g.isVip:
            cost += int(round(table.stageDistance)) * w.vipFarFromStage
        if g.preferredTableId and tid != g.preferredTableId:
            cost += w.outsidePreferredTable

    # 2. Family separation penalties
    for _fid, tids in family_tables.items():
        if len(tids) > 1:
            cost += (len(tids) - 1) * w.familySeparated

    # 3. Preferred companions separated
    seen_comp: set[tuple[str, str]] = set()
    for gid, g in guests_by_id.items():
        for cid in g.preferredCompanions:
            if cid not in assignments:
                continue
            pair = (min(gid, cid), max(gid, cid))
            if pair in seen_comp:
                continue
            seen_comp.add(pair)
            if assignments[gid] != assignments[cid]:
                cost += w.preferredCompanionSeparated

    # 4. Soft custom constraints
    for c in constraints or []:
        if c.hard:
            continue
        if c.type == ConstraintType.PREFERENCE and c.tableId and c.guestIds:
            for gid in c.guestIds:
                if gid in assignments and assignments[gid] != c.tableId:
                    cost += c.weight
        elif c.type == ConstraintType.GROUPING and len(c.guestIds) >= 2:
            tids = {assignments[gid] for gid in c.guestIds if gid in assignments}
            if len(tids) > 1:
                cost += (len(tids) - 1) * c.weight
        elif c.type == ConstraintType.THERMAL and c.warmZoneRequired:
            for gid in c.guestIds:
                tid = assignments.get(gid)
                t = tables_by_id.get(tid) if tid else None
                if t and (t.warmZoneId not in active_warm_zones):
                    cost += c.weight

    # 5. Uneven table occupancy (sum of deviations from mean occupancy)
    if table_counts:
        avg = sum(table_counts.values()) / len(table_counts)
        for cnt in table_counts.values():
            cost += int(round(abs(cnt - avg) * w.unevenOccupancy))

    return cost
