"""Deterministic individual seat allocation within each table (Section 6.1)."""

from __future__ import annotations

from collections import defaultdict

from ..domain import Guest, RsvpStatus, SeatAllocation, SeatStatus, VenueConfig


def allocate_seats_deterministically(
    assignments: dict[str, str],
    guests: list[Guest],
    venue: VenueConfig,
) -> tuple[dict[str, list[SeatAllocation]], dict[str, int]]:
    """
    Convert table-level assignments x[g, t] into deterministic seat-level allocations.
    Places wheelchair guests onto accessible seats first, caregivers onto adjacent seats,
    and labels remaining seats as RESERVED (when strategic spare capacity exists) or AVAILABLE.
    """
    guests_by_id = {g.guestId: g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED}
    active_warm = venue.active_warm_zones()

    table_guests: dict[str, list[Guest]] = defaultdict(list)
    for gid, tid in assignments.items():
        if gid in guests_by_id:
            table_guests[tid].append(guests_by_id[gid])

    seat_allocations: dict[str, list[SeatAllocation]] = {}
    table_reserve: dict[str, int] = {}

    for t in venue.tables:
        acc_indices = set(t.accessibleSeatIndices[: min(t.accessiblePositions, t.capacity)])
        if not acc_indices and t.accessiblePositions > 0:
            acc_indices = set(range(min(t.accessiblePositions, t.capacity)))

        is_warm = t.warmZoneId is not None and t.warmZoneId in active_warm

        if not t.available:
            seat_allocations[t.tableId] = [
                SeatAllocation(
                    tableId=t.tableId,
                    seatIndex=idx,
                    isAccessibleSeat=(idx in acc_indices),
                    isWarmZone=is_warm,
                    isDraughtZone=t.nearDraught,
                    status=SeatStatus.UNAVAILABLE,
                )
                for idx in range(t.capacity)
            ]
            table_reserve[t.tableId] = 0
            continue

        assigned_list = sorted(
            table_guests.get(t.tableId, []),
            key=lambda g: (not g.accessibilityRequired, not g.locked, g.familyId, g.guestId),
        )

        # Initialize empty seats
        seats: list[SeatAllocation] = [
            SeatAllocation(
                tableId=t.tableId,
                seatIndex=idx,
                isAccessibleSeat=(idx in acc_indices),
                isWarmZone=is_warm,
                isDraughtZone=t.nearDraught,
                status=SeatStatus.AVAILABLE,
            )
            for idx in range(t.capacity)
        ]

        placed_ids: set[str] = set()
        acc_queue = sorted(acc_indices)
        std_queue = [i for i in range(t.capacity) if i not in acc_indices]

        def assign_to_seat(guest: Guest, idx: int) -> None:
            seats[idx].guestId = guest.guestId
            seats[idx].guestName = guest.name
            seats[idx].familyId = guest.familyId
            seats[idx].locked = guest.locked
            seats[idx].status = SeatStatus.LOCKED if guest.locked else SeatStatus.ASSIGNED
            placed_ids.add(guest.guestId)

        # 1. Place wheelchair guests onto accessible seats, and try to place their caregiver next to them
        for g in assigned_list:
            if g.guestId in placed_ids or not g.accessibilityRequired:
                continue
            if acc_queue:
                seat_idx = acc_queue.pop(0)
            elif std_queue:
                seat_idx = std_queue.pop(0)
            else:
                continue
            assign_to_seat(g, seat_idx)

            # Place caregiver adjacently if at the same table
            if g.caregiverId:
                cg = next((x for x in assigned_list if x.guestId == g.caregiverId and x.guestId not in placed_ids), None)
                if cg is not None:
                    # Prefer non-accessible seat adjacent to seat_idx
                    adj_candidates = [i for i in std_queue if abs(i - seat_idx) == 1]
                    if adj_candidates:
                        cg_idx = adj_candidates[0]
                        std_queue.remove(cg_idx)
                    elif std_queue:
                        cg_idx = std_queue.pop(0)
                    elif acc_queue:
                        cg_idx = acc_queue.pop(0)
                    else:
                        cg_idx = -1
                    if cg_idx >= 0:
                        assign_to_seat(cg, cg_idx)

        # 2. Place remaining guests into standard seats first, preserving accessible seats as reserve when possible
        for g in assigned_list:
            if g.guestId in placed_ids:
                continue
            if std_queue:
                seat_idx = std_queue.pop(0)
            elif acc_queue:
                seat_idx = acc_queue.pop(0)
            else:
                break
            assign_to_seat(g, seat_idx)

        # 3. Mark spare seats as RESERVED (gold) or WHEELCHAIR_RESERVED (green)
        spare_count = 0
        for s in seats:
            if s.guestId is None:
                spare_count += 1
                s.status = SeatStatus.WHEELCHAIR_RESERVED if s.isAccessibleSeat else SeatStatus.RESERVED

        seat_allocations[t.tableId] = seats
        table_reserve[t.tableId] = spare_count

    return seat_allocations, table_reserve
