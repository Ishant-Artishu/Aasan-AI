"""Independent seating verification engine (Section 18).

Never relies solely on the solver's returned assignments. Every candidate, published plan,
and recovery outcome must pass all 9 independent verification checks before publication.
"""

from __future__ import annotations

from collections import defaultdict

from ..domain import (
    Constraint,
    ConstraintType,
    Guest,
    RsvpStatus,
    SeatAllocation,
    ValidationCheck,
    ValidationReport,
    VenueConfig,
)


class IndependentPlanValidator:
    """Independently verifies all 9 hard seating invariants (Section 18)."""

    def validate(
        self,
        assignments: dict[str, str],
        seat_allocations: dict[str, list[SeatAllocation]] | None,
        guests: list[Guest],
        venue: VenueConfig,
        constraints: list[Constraint] | None = None,
        expected_input_version: int = 1,
        plan_input_version: int = 1,
        locked_baseline: dict[str, str] | None = None,
    ) -> ValidationReport:
        checks: list[ValidationCheck] = []
        errors: list[str] = []

        confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
        confirmed_by_id = {g.guestId: g for g in confirmed}
        tables_by_id = {t.tableId: t for t in venue.tables}
        constraints = constraints or []

        # 1. Every confirmed guest assigned exactly once
        missing = [g.guestId for g in confirmed if g.guestId not in assignments]
        extra = [gid for gid in assignments if gid not in confirmed_by_id]
        invalid_tables = [
            f"{gid}->{tid}" for gid, tid in assignments.items() if tid not in tables_by_id
        ]
        c1_ok = not missing and not extra and not invalid_tables
        c1_msg = "OK" if c1_ok else f"Missing={len(missing)}, Extra={len(extra)}, InvalidTable={invalid_tables[:5]}"
        checks.append(ValidationCheck(rule="Every confirmed guest assigned exactly once", passed=c1_ok, details=c1_msg))
        if not c1_ok:
            errors.append(f"Unique assignment failed: {c1_msg}")

        # 2. No occupied position assigned twice (seat-level check)
        c2_ok = True
        c2_details: list[str] = []
        if seat_allocations:
            seen_guests_in_seats: set[str] = set()
            for tid, seats in seat_allocations.items():
                seen_indices: set[int] = set()
                for s in seats:
                    if s.seatIndex in seen_indices:
                        c2_ok = False
                        c2_details.append(f"Duplicate seat index {s.seatIndex} at {tid}")
                    seen_indices.add(s.seatIndex)
                    if s.guestId:
                        if s.guestId in seen_guests_in_seats:
                            c2_ok = False
                            c2_details.append(f"Guest {s.guestId} placed in multiple seats")
                        seen_guests_in_seats.add(s.guestId)
            # Ensure seat allocations match table assignments
            for gid, tid in assignments.items():
                seats = seat_allocations.get(tid, [])
                if not any(s.guestId == gid for s in seats):
                    c2_ok = False
                    c2_details.append(f"Guest {gid} missing from seat_allocations of {tid}")
        checks.append(
            ValidationCheck(
                rule="No occupied position assigned twice",
                passed=c2_ok,
                details="OK" if c2_ok else "; ".join(c2_details[:5]),
            )
        )
        if not c2_ok:
            errors.extend(c2_details[:5])

        # 3. Capacity respected
        table_members: dict[str, list[Guest]] = defaultdict(list)
        for gid, tid in assignments.items():
            if gid in confirmed_by_id:
                table_members[tid].append(confirmed_by_id[gid])

        cap_violations: list[str] = []
        for tid, mems in table_members.items():
            t = tables_by_id.get(tid)
            if t and len(mems) > t.capacity:
                cap_violations.append(f"{tid}: {len(mems)} > {t.capacity}")
        c3_ok = not cap_violations
        checks.append(
            ValidationCheck(
                rule="Capacity respected",
                passed=c3_ok,
                details="OK" if c3_ok else "; ".join(cap_violations[:5]),
            )
        )
        if not c3_ok:
            errors.extend(cap_violations[:5])

        # 4. Accessible guest requirements met (table + seat level)
        acc_violations: list[str] = []
        for tid, mems in table_members.items():
            t = tables_by_id.get(tid)
            wc_guests = [m for m in mems if m.accessibilityRequired]
            if t and len(wc_guests) > t.accessiblePositions:
                acc_violations.append(f"{tid}: {len(wc_guests)} wheelchair guests > {t.accessiblePositions} positions")
        if seat_allocations:
            for tid, seats in seat_allocations.items():
                for s in seats:
                    if s.guestId and s.guestId in confirmed_by_id:
                        if confirmed_by_id[s.guestId].accessibilityRequired and not s.isAccessibleSeat:
                            acc_violations.append(f"Guest {s.guestId} seated on non-accessible seat {tid}#{s.seatIndex}")
        c4_ok = not acc_violations
        checks.append(
            ValidationCheck(
                rule="Accessible guest requirements met",
                passed=c4_ok,
                details="OK" if c4_ok else "; ".join(acc_violations[:5]),
            )
        )
        if not c4_ok:
            errors.extend(acc_violations[:5])

        # 5. Required caregiver & mandatory grouping assignments respected
        care_violations: list[str] = []
        for g in confirmed:
            if g.caregiverId and g.caregiverId in confirmed_by_id:
                if assignments.get(g.guestId) != assignments.get(g.caregiverId):
                    care_violations.append(
                        f"{g.guestId} ({assignments.get(g.guestId)}) != caregiver {g.caregiverId} ({assignments.get(g.caregiverId)})"
                    )
            for other in g.mustSitWith:
                if other in confirmed_by_id and assignments.get(g.guestId) != assignments.get(other):
                    care_violations.append(f"{g.guestId} must sit with {other}")
        for c in constraints:
            if c.hard and c.type in (ConstraintType.CAREGIVER, ConstraintType.GROUPING) and len(c.guestIds) >= 2:
                tids = {assignments.get(gid) for gid in c.guestIds if gid in confirmed_by_id}
                if len(tids) > 1:
                    care_violations.append(f"Constraint {c.constraintId} split across {sorted(str(x) for x in tids)}")
        c5_ok = not care_violations
        checks.append(
            ValidationCheck(
                rule="Required caregiver assignments respected",
                passed=c5_ok,
                details="OK" if c5_ok else "; ".join(care_violations[:5]),
            )
        )
        if not c5_ok:
            errors.extend(care_violations[:5])

        # 6. Mandatory incompatible guests separated
        sep_violations: list[str] = []
        for g in confirmed:
            for other in g.mustNotSitWith:
                if other in confirmed_by_id and assignments.get(g.guestId) == assignments.get(other):
                    sep_violations.append(f"{g.guestId} and {other} both at {assignments.get(g.guestId)}")
        for c in constraints:
            if c.hard and c.type == ConstraintType.SEPARATION and len(c.guestIds) >= 2:
                for i in range(len(c.guestIds)):
                    for j in range(i + 1, len(c.guestIds)):
                        a, b = c.guestIds[i], c.guestIds[j]
                        if a in confirmed_by_id and b in confirmed_by_id and assignments.get(a) == assignments.get(b):
                            sep_violations.append(f"Constraint {c.constraintId}: {a} & {b} share {assignments.get(a)}")
        c6_ok = not sep_violations
        checks.append(
            ValidationCheck(
                rule="Mandatory incompatible guests separated",
                passed=c6_ok,
                details="OK" if c6_ok else "; ".join(sep_violations[:5]),
            )
        )
        if not c6_ok:
            errors.extend(sep_violations[:5])

        # 7. Unavailable tables unused (plus mandatory thermal check)
        unavail_violations: list[str] = []
        active_warm = venue.active_warm_zones()
        for tid, mems in table_members.items():
            t = tables_by_id.get(tid)
            if t and not t.available and mems:
                unavail_violations.append(f"Unavailable table {tid} has {len(mems)} guests")
            if t:
                in_warm = t.warmZoneId is not None and t.warmZoneId in active_warm
                for m in mems:
                    if m.mandatoryThermal and (not in_warm or t.nearDraught):
                        unavail_violations.append(f"Mandatory thermal guest {m.guestId} placed at {tid} (warm={in_warm}, draught={t.nearDraught})")
        c7_ok = not unavail_violations
        checks.append(
            ValidationCheck(
                rule="Unavailable tables unused",
                passed=c7_ok,
                details="OK" if c7_ok else "; ".join(unavail_violations[:5]),
            )
        )
        if not c7_ok:
            errors.extend(unavail_violations[:5])

        # 8. Locked assignments preserved
        lock_violations: list[str] = []
        for g in confirmed:
            if g.locked:
                expected_tid = (locked_baseline or {}).get(g.guestId) or g.assignedTableId
                if expected_tid and assignments.get(g.guestId) != expected_tid:
                    lock_violations.append(
                        f"Locked guest {g.guestId} moved from {expected_tid} to {assignments.get(g.guestId)}"
                    )
        c8_ok = not lock_violations
        checks.append(
            ValidationCheck(
                rule="Locked assignments preserved",
                passed=c8_ok,
                details="OK" if c8_ok else "; ".join(lock_violations[:5]),
            )
        )
        if not c8_ok:
            errors.extend(lock_violations[:5])

        # 9. Plan input version current
        c9_ok = plan_input_version == expected_input_version
        c9_msg = "OK" if c9_ok else f"Plan inputVersion={plan_input_version} != current={expected_input_version}"
        checks.append(ValidationCheck(rule="Plan input version current", passed=c9_ok, details=c9_msg))
        if not c9_ok:
            errors.append(c9_msg)

        passed = all(c.passed for c in checks)
        return ValidationReport(
            passed=passed,
            checks=checks,
            violationCount=len(errors),
            errors=errors,
        )
