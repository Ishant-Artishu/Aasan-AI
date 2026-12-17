"""Infeasibility diagnostics and explanation engine (F19)."""

from __future__ import annotations

from collections import defaultdict

from ..domain import Constraint, ConstraintType, Guest, RsvpStatus, VenueConfig


def explain_infeasibility(
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint] | None = None,
) -> list[str]:
    """Identify structural reasons why a seating configuration cannot be satisfied."""
    reasons: list[str] = []
    confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
    confirmed_ids = {g.guestId for g in confirmed}
    available_tables = [t for t in venue.tables if t.available]
    tables_by_id = {t.tableId: t for t in venue.tables}
    avail_by_id = {t.tableId: t for t in available_tables}

    total_capacity = sum(t.capacity for t in available_tables)
    if len(confirmed) > total_capacity:
        reasons.append(
            f"Confirmed guests ({len(confirmed)}) exceed total available seating capacity ({total_capacity})."
        )

    wheelchair_guests = [g for g in confirmed if g.accessibilityRequired]
    total_accessible = sum(min(t.accessiblePositions, t.capacity) for t in available_tables)
    if len(wheelchair_guests) > total_accessible:
        reasons.append(
            f"Guests requiring wheelchair positions ({len(wheelchair_guests)}) exceed available accessible positions ({total_accessible})."
        )

    active_warm = venue.active_warm_zones()
    mandatory_warm_guests = [g for g in confirmed if g.mandatoryThermal]
    warm_capacity = sum(
        t.capacity for t in available_tables if t.warmZoneId and t.warmZoneId in active_warm
    )
    if len(mandatory_warm_guests) > warm_capacity:
        reasons.append(
            f"Guests with mandatory thermal requirements ({len(mandatory_warm_guests)}) exceed active warm-zone capacity ({warm_capacity})."
        )

    # Check locked assignments
    for g in confirmed:
        if g.locked:
            if not g.assignedTableId or g.assignedTableId not in tables_by_id:
                reasons.append(f"Locked guest {g.guestId} ({g.name}) has no valid assigned table.")
            elif g.assignedTableId not in avail_by_id:
                reasons.append(
                    f"Locked guest {g.guestId} ({g.name}) is locked to unavailable table {g.assignedTableId}."
                )
            elif g.accessibilityRequired and avail_by_id[g.assignedTableId].accessiblePositions <= 0:
                reasons.append(
                    f"Locked wheelchair guest {g.guestId} ({g.name}) is locked to table {g.assignedTableId} which has 0 wheelchair positions."
                )

    # Check locked capacity overflow per table
    locked_per_table: dict[str, int] = defaultdict(int)
    locked_wc_per_table: dict[str, int] = defaultdict(int)
    for g in confirmed:
        if g.locked and g.assignedTableId in avail_by_id:
            locked_per_table[g.assignedTableId] += 1
            if g.accessibilityRequired:
                locked_wc_per_table[g.assignedTableId] += 1

    for tid, cnt in locked_per_table.items():
        cap = avail_by_id[tid].capacity
        if cnt > cap:
            reasons.append(f"Table {tid} has {cnt} locked guests exceeding capacity {cap}.")
        wc_cap = avail_by_id[tid].accessiblePositions
        if locked_wc_per_table[tid] > wc_cap:
            reasons.append(
                f"Table {tid} has {locked_wc_per_table[tid]} locked wheelchair guests exceeding accessible positions {wc_cap}."
            )

    # Build hard grouping union-find and separation checks
    parent = {gid: gid for gid in confirmed_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

    for g in confirmed:
        if g.caregiverId and g.caregiverId in confirmed_ids:
            union(g.guestId, g.caregiverId)
        for other in g.mustSitWith:
            if other in confirmed_ids:
                union(g.guestId, other)

    sep_pairs: set[tuple[str, str]] = set()
    for g in confirmed:
        for other in g.mustNotSitWith:
            if other in confirmed_ids:
                sep_pairs.add((min(g.guestId, other), max(g.guestId, other)))

    for c in constraints or []:
        if not c.hard:
            continue
        if c.type in (ConstraintType.GROUPING, ConstraintType.CAREGIVER) and len(c.guestIds) >= 2:
            base = c.guestIds[0]
            for other in c.guestIds[1:]:
                union(base, other)
        elif c.type == ConstraintType.SEPARATION and len(c.guestIds) >= 2:
            for i in range(len(c.guestIds)):
                for j in range(i + 1, len(c.guestIds)):
                    a, b = c.guestIds[i], c.guestIds[j]
                    if a in confirmed_ids and b in confirmed_ids:
                        sep_pairs.add((min(a, b), max(a, b)))

    # Contradictory grouping + separation
    for a, b in sep_pairs:
        if find(a) == find(b):
            reasons.append(
                f"Contradictory hard constraints: guests {a} and {b} are required both to sit together and to be separated."
            )

    # Group size > max table capacity or conflicting locked tables in same group
    groups: dict[str, list[Guest]] = defaultdict(list)
    for g in confirmed:
        groups[find(g.guestId)].append(g)
    max_table_cap = max((t.capacity for t in available_tables), default=0)
    for _root, mems in groups.items():
        if len(mems) > max_table_cap:
            ids = ", ".join(m.guestId for m in mems[:5])
            reasons.append(
                f"Mandatory group ({ids}...) has {len(mems)} guests, exceeding largest table capacity ({max_table_cap})."
            )
        locked_tables = {m.assignedTableId for m in mems if m.locked and m.assignedTableId}
        if len(locked_tables) > 1:
            reasons.append(
                f"Mandatory group contains guests locked to different tables ({', '.join(sorted(locked_tables))})."
            )

    # Check if caregiver-linked wheelchair guests can fit in accessible tables
    if available_tables:
        max_acc = max((t.accessiblePositions for t in available_tables), default=0)
        for _root, mems in groups.items():
            wc_in_group = sum(1 for m in mems if m.accessibilityRequired)
            if wc_in_group > max_acc:
                reasons.append(
                    f"Mandatory group requires {wc_in_group} wheelchair positions at one table, exceeding max table accessible positions ({max_acc})."
                )

    if not reasons:
        reasons.append(
            "Combined capacity, accessibility, thermal, separation, and locked constraints leave no feasible table assignment."
        )
    return reasons
