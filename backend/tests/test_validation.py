"""Backend unit tests for independent validation & input validation (Section 19)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.src.domain import (
    Constraint,
    ConstraintType,
    Guest,
    SeatAllocation,
    SeatStatus,
    VenueConfig,
    VenueTable,
)
from backend.src.optimization.infeasibility import explain_infeasibility
from backend.src.validation import (
    IndependentPlanValidator,
    allocate_seats_deterministically,
    validate_event_inputs,
    validate_guests_csv_rows,
)


def make_simple_venue() -> VenueConfig:
    return VenueConfig(
        tables=[
            VenueTable(tableId="T01", capacity=4, accessiblePositions=1, warmZoneId="H1"),
            VenueTable(tableId="T02", capacity=4, accessiblePositions=0, warmZoneId=None),
        ]
    )


def test_guest_assigned_twice_rejected() -> None:
    venue = make_simple_venue()
    guests = [Guest(guestId="G001", name="Asha"), Guest(guestId="G002", name="Ravi")]
    bad_seats = {
        "T01": [
            SeatAllocation(tableId="T01", seatIndex=0, guestId="G001", status=SeatStatus.ASSIGNED),
            SeatAllocation(tableId="T01", seatIndex=1, guestId="G001", status=SeatStatus.ASSIGNED),
        ],
        "T02": [
            SeatAllocation(tableId="T02", seatIndex=0, guestId="G002", status=SeatStatus.ASSIGNED),
        ],
    }
    report = IndependentPlanValidator().validate({"G001": "T01", "G002": "T02"}, bad_seats, guests, venue)
    assert not report.passed
    assert any("multiple seats" in e for e in report.errors)


def test_table_exceeds_capacity_rejected() -> None:
    venue = VenueConfig(tables=[VenueTable(tableId="T01", capacity=2)])
    guests = [
        Guest(guestId="G001", name="One"),
        Guest(guestId="G002", name="Two"),
        Guest(guestId="G003", name="Three"),
    ]
    assignments = {"G001": "T01", "G002": "T01", "G003": "T01"}
    report = IndependentPlanValidator().validate(assignments, None, guests, venue)
    assert not report.passed
    assert any("T01: 3 > 2" in e for e in report.errors)


def test_incompatible_guests_share_table_rejected() -> None:
    venue = make_simple_venue()
    guests = [
        Guest(guestId="G001", name="Sharma", mustNotSitWith=["G002"]),
        Guest(guestId="G002", name="Verma", mustNotSitWith=["G001"]),
    ]
    assignments = {"G001": "T01", "G002": "T01"}
    seats, _ = allocate_seats_deterministically(assignments, guests, venue)
    report = IndependentPlanValidator().validate(assignments, seats, guests, venue)
    assert not report.passed
    assert any("both at T01" in e for e in report.errors)


def test_wheelchair_guest_lacks_eligible_position_rejected() -> None:
    venue = make_simple_venue()
    guests = [Guest(guestId="G001", name="Dada", accessibilityRequired=True)]
    assignments = {"G001": "T02"}  # T02 has accessiblePositions=0
    seats, _ = allocate_seats_deterministically(assignments, guests, venue)
    report = IndependentPlanValidator().validate(assignments, seats, guests, venue)
    assert not report.passed
    assert any("wheelchair" in e.lower() or "non-accessible" in e.lower() for e in report.errors)


def test_locked_guest_reassigned_rejected() -> None:
    venue = make_simple_venue()
    guests = [Guest(guestId="G001", name="Locked Guest", locked=True, assignedTableId="T01")]
    assignments = {"G001": "T02"}
    seats, _ = allocate_seats_deterministically(assignments, guests, venue)
    report = IndependentPlanValidator().validate(
        assignments, seats, guests, venue, locked_baseline={"G001": "T01"}
    )
    assert not report.passed
    assert any("Locked guest G001 moved" in e for e in report.errors)


def test_invalid_guest_reference_rejected() -> None:
    venue = make_simple_venue()
    guests = [Guest(guestId="G001", name="A", caregiverId="G999")]
    res = validate_event_inputs(guests, venue)
    assert not res.valid
    assert any("unknown caregiverId" in e for e in res.errors)


def test_duplicate_csv_guest_id_rejected() -> None:
    rows = [
        {"guestId": "G001", "name": "Rajesh"},
        {"guestId": "G001", "name": "Duplicate"},
    ]
    res = validate_guests_csv_rows(rows)
    assert not res.valid
    assert any("Duplicate guestId" in e for e in res.errors)


def test_contradictory_hard_constraints_detected() -> None:
    venue = make_simple_venue()
    guests = [
        Guest(guestId="G001", name="A", mustSitWith=["G002"], mustNotSitWith=["G002"]),
        Guest(guestId="G002", name="B"),
    ]
    reasons = explain_infeasibility(guests, venue)
    assert any("Contradictory hard constraints" in r for r in reasons)
