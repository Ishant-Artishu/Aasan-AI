"""Input validation for guests, CSV imports, venue config, and constraints (Section 19)."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..domain import Constraint, ConstraintType, Guest, RsvpStatus, VenueConfig


@dataclass
class InputValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_guests_csv_rows(rows: list[dict[str, str]]) -> InputValidationResult:
    """Validate raw CSV rows before creating Guest objects (rejects duplicate IDs, missing fields)."""
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        gid = (row.get("guestId") or "").strip()
        name = (row.get("name") or "").strip()
        if not gid:
            errors.append(f"Row {idx}: Missing guestId.")
            continue
        if gid in seen_ids:
            errors.append(f"Row {idx}: Duplicate guestId '{gid}'.")
        seen_ids.add(gid)
        if not name:
            errors.append(f"Row {idx}: Guest '{gid}' is missing name.")

    return InputValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)


def validate_event_inputs(
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint] | None = None,
) -> InputValidationResult:
    """Validate referential integrity of guests, tables, and constraints."""
    errors: list[str] = []
    warnings: list[str] = []

    guest_ids: set[str] = set()
    for g in guests:
        if g.guestId in guest_ids:
            errors.append(f"Duplicate guestId '{g.guestId}'.")
        guest_ids.add(g.guestId)

    table_ids: set[str] = set()
    for t in venue.tables:
        if t.tableId in table_ids:
            errors.append(f"Duplicate tableId '{t.tableId}'.")
        table_ids.add(t.tableId)
        if t.accessiblePositions > t.capacity:
            errors.append(f"Table '{t.tableId}' accessiblePositions ({t.accessiblePositions}) exceeds capacity ({t.capacity}).")

    # Reference checks on guests
    for g in guests:
        if g.caregiverId and g.caregiverId not in guest_ids:
            errors.append(f"Guest '{g.guestId}' references unknown caregiverId '{g.caregiverId}'.")
        if g.caregiverId == g.guestId:
            errors.append(f"Guest '{g.guestId}' cannot be their own caregiver.")
        for other in g.mustSitWith:
            if other not in guest_ids:
                errors.append(f"Guest '{g.guestId}' mustSitWith references unknown guest '{other}'.")
        for other in g.mustNotSitWith:
            if other not in guest_ids:
                errors.append(f"Guest '{g.guestId}' mustNotSitWith references unknown guest '{other}'.")
            if other == g.guestId:
                errors.append(f"Guest '{g.guestId}' cannot have self-separation constraint.")
        if g.preferredTableId and g.preferredTableId not in table_ids:
            errors.append(f"Guest '{g.guestId}' preferredTableId '{g.preferredTableId}' does not exist.")
        if g.locked and (not g.assignedTableId or g.assignedTableId not in table_ids):
            errors.append(f"Locked guest '{g.guestId}' references invalid assignedTableId '{g.assignedTableId}'.")

    # Reference checks on explicit constraints
    for c in constraints or []:
        for gid in c.guestIds:
            if gid not in guest_ids:
                errors.append(f"Constraint '{c.constraintId}' references unknown guest '{gid}'.")
        if c.tableId and c.tableId not in table_ids:
            errors.append(f"Constraint '{c.constraintId}' references unknown table '{c.tableId}'.")
        if c.type == ConstraintType.SEPARATION and len(set(c.guestIds)) < 2:
            errors.append(f"Separation constraint '{c.constraintId}' requires at least 2 distinct guests.")

    confirmed = [g for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED]
    avail_cap = sum(t.capacity for t in venue.tables if t.available)
    if len(confirmed) > avail_cap:
        warnings.append(f"Confirmed guests ({len(confirmed)}) exceed available venue capacity ({avail_cap}).")

    return InputValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)
