"""Event, guest, venue, and constraint management service (Section 11)."""

from __future__ import annotations

import csv
import io
import json
import uuid
from pathlib import Path
from typing import Any, Optional

from ..domain import (
    Constraint,
    Event,
    Guest,
    ResilienceContract,
    RsvpStatus,
    VenueConfig,
    WarmthPreference,
)
from ..repositories import LocalEventRepository
from ..validation.input_validator import validate_event_inputs, validate_guests_csv_rows


class ValidationException(Exception):
    """Raised when input validation rejects a payload."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


class EventService:
    """Handles CRUD operations for wedding events, guests, venues, and constraints."""

    def __init__(self, repo: LocalEventRepository) -> None:
        self.repo = repo

    def create_event(self, event_name: str, event_date: str = "2026-12-20", is_demo: bool = False) -> Event:
        event_id = f"EVT-{uuid.uuid4().hex[:8].upper()}"
        ev = Event(eventId=event_id, eventName=event_name, eventDate=event_date, isDemo=is_demo)
        # Default empty/basic venue if none uploaded yet
        from datasets.generator import generate_venue  # type: ignore
        venue = VenueConfig.model_validate(generate_venue(num_tables=12, capacity_per_table=10, warm_tables=4, accessible_tables=4))
        return self.repo.create_event(ev, venue=venue)

    def create_or_reset_demo_event(self, event_id: str = "EVT-SHARMA-400") -> Event:
        """Load the reproducible 400-guest Sharma Wedding synthetic dataset (Section 5.1 & 17)."""
        repo_root = Path(__file__).resolve().parents[3]
        datasets_dir = repo_root / "datasets"
        csv_path = datasets_dir / "synthetic_guests.csv"
        venue_path = datasets_dir / "venue.json"

        if csv_path.exists() and venue_path.exists():
            guests = self._parse_guests_csv(csv_path.read_text(encoding="utf-8"))
            venue = VenueConfig.model_validate(json.loads(venue_path.read_text(encoding="utf-8")))
        else:
            from datasets.generator import generate_guests, generate_venue  # type: ignore

            raw_guests = generate_guests()
            guests = [Guest.model_validate(g) for g in raw_guests]
            venue = VenueConfig.model_validate(generate_venue())

        ev = Event(
            eventId=event_id,
            ownerId="demo-judge",
            eventName="The Sharma Wedding (400 Guests)",
            eventDate="2026-12-20",
            isDemo=True,
        )
        contract = ResilienceContract(
            contractId="CONTRACT-SHARMA-2026",
            eventId=event_id,
            maxUnexpectedFamilySize=6,
            additionalWheelchairPositions=2,
            heatedZoneFailuresTolerated=1,
            tableFailuresTolerated=1,
            maxExistingGuestRelocation=5,
            combinedDisruptionsEnabled=True,
        )
        return self.repo.create_event(ev, venue=venue, guests=guests, contract=contract)

    def import_guests_csv(self, event_id: str, csv_text: str, replace: bool = True) -> dict[str, Any]:
        reader = csv.DictReader(io.StringIO(csv_text))
        rows = list(reader)
        res = validate_guests_csv_rows(rows)
        if not res.valid:
            raise ValidationException(res.errors)

        imported = self._parse_guests_csv(csv_text)
        existing = [] if replace else self.repo.get_guests(event_id)
        merged = {g.guestId: g for g in existing}
        for g in imported:
            if not replace and g.guestId in merged:
                raise ValidationException([f"Duplicate guestId '{g.guestId}' already exists in event."])
            merged[g.guestId] = g

        final_guests = list(merged.values())
        venue = self.repo.get_venue(event_id)
        constraints = self.repo.get_constraints(event_id)
        v_res = validate_event_inputs(final_guests, venue, constraints)
        if not v_res.valid:
            raise ValidationException(v_res.errors)

        ev = self.repo.save_guests(event_id, final_guests, bump_input_version=True)
        return {"importedCount": len(imported), "totalGuests": len(final_guests), "eventVersion": ev.version, "warnings": v_res.warnings}

    def add_guests(self, event_id: str, new_guests: list[Guest]) -> tuple[Event, list[Guest]]:
        existing = self.repo.get_guests(event_id)
        existing_ids = {g.guestId for g in existing}
        for g in new_guests:
            if g.guestId in existing_ids:
                raise ValidationException([f"Duplicate guestId '{g.guestId}'."])
        combined = existing + new_guests
        venue = self.repo.get_venue(event_id)
        constraints = self.repo.get_constraints(event_id)
        v_res = validate_event_inputs(combined, venue, constraints)
        if not v_res.valid:
            raise ValidationException(v_res.errors)
        ev = self.repo.save_guests(event_id, combined, bump_input_version=True)
        return ev, new_guests

    def update_guest(self, event_id: str, guest_id: str, patch: dict[str, Any]) -> tuple[Event, Guest]:
        guests = self.repo.get_guests(event_id)
        target_idx = next((i for i, g in enumerate(guests) if g.guestId == guest_id), None)
        if target_idx is None:
            from ..repositories import NotFoundError
            raise NotFoundError(f"Guest '{guest_id}' not found.")
        updated = guests[target_idx].model_copy(update=patch)
        guests[target_idx] = updated

        venue = self.repo.get_venue(event_id)
        constraints = self.repo.get_constraints(event_id)
        v_res = validate_event_inputs(guests, venue, constraints)
        if not v_res.valid:
            raise ValidationException(v_res.errors)

        ev = self.repo.save_guests(event_id, guests, bump_input_version=True)
        return ev, updated

    def check_in_guest(self, event_id: str, guest_id: str, lock_seat: bool = True) -> tuple[Event, Guest]:
        guests = self.repo.get_guests(event_id)
        target_idx = next((i for i, g in enumerate(guests) if g.guestId == guest_id), None)
        if target_idx is None:
            from ..repositories import NotFoundError
            raise NotFoundError(f"Guest '{guest_id}' not found.")
        g = guests[target_idx]
        updated = g.model_copy(update={"checkedIn": True, "locked": lock_seat or g.locked})
        guests[target_idx] = updated
        ev = self.repo.save_guests(event_id, guests, bump_input_version=False)
        self.repo.append_audit(event_id, "GUEST_CHECK_IN", ev.version, {"guestId": guest_id, "locked": updated.locked})
        return ev, updated

    def update_venue(self, event_id: str, venue: VenueConfig) -> Event:
        guests = self.repo.get_guests(event_id)
        constraints = self.repo.get_constraints(event_id)
        v_res = validate_event_inputs(guests, venue, constraints)
        if not v_res.valid:
            raise ValidationException(v_res.errors)
        return self.repo.save_venue(event_id, venue, bump_input_version=True)

    def add_constraint(self, event_id: str, constraint: Constraint) -> tuple[Event, Constraint]:
        constraints = self.repo.get_constraints(event_id)
        constraints.append(constraint)
        guests = self.repo.get_guests(event_id)
        venue = self.repo.get_venue(event_id)
        v_res = validate_event_inputs(guests, venue, constraints)
        if not v_res.valid:
            raise ValidationException(v_res.errors)
        ev = self.repo.save_constraints(event_id, constraints, bump_input_version=True)
        return ev, constraint

    def delete_constraint(self, event_id: str, constraint_id: str) -> Event:
        constraints = self.repo.get_constraints(event_id)
        filtered = [c for c in constraints if c.constraintId != constraint_id]
        if len(filtered) == len(constraints):
            from ..repositories import NotFoundError
            raise NotFoundError(f"Constraint '{constraint_id}' not found.")
        return self.repo.save_constraints(event_id, filtered, bump_input_version=True)

    def _parse_guests_csv(self, csv_text: str) -> list[Guest]:
        reader = csv.DictReader(io.StringIO(csv_text))
        guests: list[Guest] = []

        def parse_bool(val: Optional[str]) -> bool:
            return str(val or "").strip().lower() in ("true", "1", "yes", "y")

        def parse_list(val: Optional[str]) -> list[str]:
            raw = str(val or "").strip()
            if not raw:
                return []
            return [x.strip() for x in raw.replace(",", ";").split(";") if x.strip()]

        for row in reader:
            warm_raw = (row.get("warmthPreference") or "NONE").strip().upper()
            if warm_raw not in ("HIGH", "MEDIUM", "LOW", "NONE"):
                warm_raw = "NONE"
            rsvp_raw = (row.get("rsvpStatus") or "CONFIRMED").strip().upper()
            if rsvp_raw not in ("CONFIRMED", "PENDING", "CANCELLED"):
                rsvp_raw = "CONFIRMED"
            guests.append(
                Guest(
                    guestId=row["guestId"].strip(),
                    name=row["name"].strip(),
                    familyId=(row.get("familyId") or "INDIVIDUAL").strip(),
                    rsvpStatus=RsvpStatus(rsvp_raw),
                    accessibilityRequired=parse_bool(row.get("accessibilityRequired")),
                    warmthPreference=WarmthPreference(warm_raw),
                    mandatoryThermal=parse_bool(row.get("mandatoryThermal")),
                    isVip=parse_bool(row.get("isVip")),
                    isElder=parse_bool(row.get("isElder")),
                    caregiverId=(row.get("caregiverId") or "").strip() or None,
                    mustSitWith=parse_list(row.get("mustSitWith")),
                    mustNotSitWith=parse_list(row.get("mustNotSitWith")),
                    preferredCompanions=parse_list(row.get("preferredCompanions")),
                    preferredTableId=(row.get("preferredTableId") or "").strip() or None,
                    checkedIn=parse_bool(row.get("checkedIn")),
                    locked=parse_bool(row.get("locked")),
                    notes=(row.get("notes") or "").strip() or None,
                )
            )
        return guests
