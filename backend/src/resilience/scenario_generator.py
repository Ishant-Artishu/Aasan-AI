"""Scenario generation from Resilience Contract and pure state perturbation (Sections 7, 8)."""

from __future__ import annotations

import copy
from typing import Any

from ..domain import (
    Constraint,
    ConstraintType,
    DisruptionScenario,
    Guest,
    ResilienceContract,
    RsvpStatus,
    ScenarioType,
    VenueConfig,
    WarmthPreference,
)


def generate_scenarios_from_contract(
    contract: ResilienceContract,
    venue: VenueConfig,
    guests: list[Guest],
) -> list[DisruptionScenario]:
    """Generate explicit deterministic disruption scenarios from the organizer's ResilienceContract."""
    scenarios: list[DisruptionScenario] = []

    # Unexpected family sizes from 2 up to maxUnexpectedFamilySize (step 2, always include max)
    sizes = list(range(2, contract.maxUnexpectedFamilySize + 1, 2))
    if contract.maxUnexpectedFamilySize not in sizes:
        sizes.append(contract.maxUnexpectedFamilySize)
    for idx, sz in enumerate(sizes, start=1):
        scenarios.append(
            DisruptionScenario(
                scenarioId=f"C_FAM_{idx:02d}",
                type=ScenarioType.UNEXPECTED_FAMILY,
                name=f"Unexpected family of {sz}",
                description=f"Last-minute family of {sz} confirmed guests arrives",
                params={"guestCount": sz, "familyName": f"LateFamily-{sz}"},
            )
        )

    # Additional wheelchair positions
    for wc in range(1, contract.additionalWheelchairPositions + 1):
        scenarios.append(
            DisruptionScenario(
                scenarioId=f"C_WC_{wc:02d}",
                type=ScenarioType.ADDITIONAL_WHEELCHAIR,
                name=f"{wc} additional wheelchair guest{'s' if wc > 1 else ''}",
                description=f"{wc} additional guest(s) require accessible wheelchair position + caregiver",
                params={"wheelchairCount": wc, "withCaregiver": True},
            )
        )

    # Heated-zone failures
    zone_ids = [z.zoneId for z in venue.warmZones if z.active]
    if not zone_ids:
        zone_ids = sorted({t.warmZoneId for t in venue.tables if t.warmZoneId})
    for idx in range(min(contract.heatedZoneFailuresTolerated, len(zone_ids))):
        zid = zone_ids[idx]
        scenarios.append(
            DisruptionScenario(
                scenarioId=f"C_HEAT_{idx + 1:02d}",
                type=ScenarioType.HEATER_FAILURE,
                name=f"Heater failure ({zid})",
                description=f"Warm zone {zid} becomes unavailable",
                params={"zoneId": zid},
            )
        )

    # Table unavailability (pick representative front and mid-hall tables)
    avail_tables = [t.tableId for t in venue.tables if t.available]
    sample_indices = [0, len(avail_tables) // 2] if len(avail_tables) > 2 else [0]
    for k in range(min(contract.tableFailuresTolerated, len(sample_indices))):
        tid = avail_tables[sample_indices[k]]
        scenarios.append(
            DisruptionScenario(
                scenarioId=f"C_TBL_{k + 1:02d}",
                type=ScenarioType.TABLE_UNAVAILABLE,
                name=f"Table {tid} unavailable",
                description=f"Table {tid} removed from service",
                params={"tableId": tid},
            )
        )

    # Family cancellation & new separation
    scenarios.append(
        DisruptionScenario(
            scenarioId="C_CANCEL_01",
            type=ScenarioType.FAMILY_CANCELLATION,
            name="Family cancellation (4-5 guests)",
            description="A confirmed family cancels at the last minute",
            params={"cancelCount": 5},
        )
    )
    scenarios.append(
        DisruptionScenario(
            scenarioId="C_SEP_01",
            type=ScenarioType.NEW_SEPARATION,
            name="New separation constraint",
            description="Two previously compatible guests must be separated",
            params={"pairOffset": 0},
        )
    )

    # Combined disruptions if enabled
    if contract.combinedDisruptionsEnabled and zone_ids and avail_tables:
        half_fam = max(2, contract.maxUnexpectedFamilySize // 2)
        scenarios.append(
            DisruptionScenario(
                scenarioId="C_COMB_01",
                type=ScenarioType.COMBINED,
                name=f"Combined: {half_fam} extra guests + {zone_ids[0]} failure",
                description=f"Simultaneous arrival of {half_fam} guests and warm zone {zone_ids[0]} outage",
                subScenarios=[
                    DisruptionScenario(
                        scenarioId="C_COMB_01a",
                        type=ScenarioType.UNEXPECTED_FAMILY,
                        name=f"{half_fam} extra guests",
                        params={"guestCount": half_fam, "familyName": "CombinedLate"},
                    ),
                    DisruptionScenario(
                        scenarioId="C_COMB_01b",
                        type=ScenarioType.HEATER_FAILURE,
                        name=f"{zone_ids[0]} failure",
                        params={"zoneId": zone_ids[0]},
                    ),
                ],
            )
        )
        if contract.additionalWheelchairPositions >= 1:
            scenarios.append(
                DisruptionScenario(
                    scenarioId="C_COMB_02",
                    type=ScenarioType.COMBINED,
                    name=f"Combined: 1 wheelchair + {avail_tables[0]} unavailable",
                    description=f"New wheelchair guest arrives while {avail_tables[0]} becomes unavailable",
                    subScenarios=[
                        DisruptionScenario(
                            scenarioId="C_COMB_02a",
                            type=ScenarioType.ADDITIONAL_WHEELCHAIR,
                            name="1 wheelchair guest",
                            params={"wheelchairCount": 1, "withCaregiver": True},
                        ),
                        DisruptionScenario(
                            scenarioId="C_COMB_02b",
                            type=ScenarioType.TABLE_UNAVAILABLE,
                            name=f"{avail_tables[0]} unavailable",
                            params={"tableId": avail_tables[0]},
                        ),
                    ],
                )
            )

    return scenarios


def apply_scenario_to_state(
    scenario: DisruptionScenario,
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint],
    baseline_assignments: dict[str, str] | None = None,
) -> tuple[list[Guest], VenueConfig, list[Constraint]]:
    """Return deep-copied, disrupted (guests, venue, constraints) without mutating inputs."""
    new_guests = [g.model_copy(deep=True) for g in guests]
    new_venue = venue.model_copy(deep=True)
    new_constraints = [c.model_copy(deep=True) for c in constraints]

    _apply_single(scenario, new_guests, new_venue, new_constraints, baseline_assignments or {})
    return new_guests, new_venue, new_constraints


def _apply_single(
    scenario: DisruptionScenario,
    guests: list[Guest],
    venue: VenueConfig,
    constraints: list[Constraint],
    baseline_assignments: dict[str, str],
) -> None:
    if scenario.type == ScenarioType.COMBINED:
        for sub in scenario.subScenarios:
            _apply_single(sub, guests, venue, constraints, baseline_assignments)
        return

    params: dict[str, Any] = scenario.params or {}
    existing_ids = {g.guestId for g in guests}

    def next_guest_id(prefix: str) -> str:
        idx = 1
        while f"{prefix}{idx:03d}" in existing_ids:
            idx += 1
        gid = f"{prefix}{idx:03d}"
        existing_ids.add(gid)
        return gid

    if scenario.type == ScenarioType.UNEXPECTED_FAMILY:
        count = int(params.get("guestCount", 4))
        fam_name = str(params.get("familyName", "Unexpected"))
        fam_id = f"FAM-LATE-{fam_name.upper()}"
        new_ids: list[str] = []
        for i in range(count):
            gid = next_guest_id("GL")
            new_ids.append(gid)
            guests.append(
                Guest(
                    guestId=gid,
                    name=f"Late Guest {i + 1} ({fam_name})",
                    familyId=fam_id,
                    rsvpStatus=RsvpStatus.CONFIRMED,
                    accessibilityRequired=bool(params.get("accessibilityRequired", False) and i == 0),
                    warmthPreference=WarmthPreference.HIGH if params.get("warmthRequired") else WarmthPreference.NONE,
                )
            )
        if len(new_ids) >= 2 and params.get("keepTogether", True):
            constraints.append(
                Constraint(
                    constraintId=f"SC-{scenario.scenarioId}-GRP",
                    type=ConstraintType.GROUPING,
                    guestIds=new_ids,
                    hard=True,
                    description=f"Keep late family {fam_name} together",
                )
            )

    elif scenario.type == ScenarioType.ADDITIONAL_WHEELCHAIR:
        wc_count = int(params.get("wheelchairCount", 1))
        with_caregiver = bool(params.get("withCaregiver", True))
        for i in range(wc_count):
            wc_id = next_guest_id("GWC")
            cg_id = next_guest_id("GCG") if with_caregiver else None
            fam_id = f"FAM-WC-LATE-{i + 1}"
            guests.append(
                Guest(
                    guestId=wc_id,
                    name=f"Wheelchair Guest {i + 1}",
                    familyId=fam_id,
                    rsvpStatus=RsvpStatus.CONFIRMED,
                    accessibilityRequired=True,
                    warmthPreference=WarmthPreference.HIGH,
                    caregiverId=cg_id,
                )
            )
            if cg_id:
                guests.append(
                    Guest(
                        guestId=cg_id,
                        name=f"Caregiver {i + 1}",
                        familyId=fam_id,
                        rsvpStatus=RsvpStatus.CONFIRMED,
                    )
                )

    elif scenario.type == ScenarioType.HEATER_FAILURE:
        zone_id = str(params.get("zoneId", "H1"))
        for z in venue.warmZones:
            if z.zoneId == zone_id:
                z.active = False
        for h in venue.heaters:
            if h.warmZoneId == zone_id:
                h.active = False

    elif scenario.type == ScenarioType.TABLE_UNAVAILABLE:
        table_id = str(params.get("tableId", "T01"))
        for t in venue.tables:
            if t.tableId == table_id:
                t.available = False

    elif scenario.type == ScenarioType.FAMILY_CANCELLATION:
        cancel_count = int(params.get("cancelCount", 5))
        target_fam = params.get("familyId")
        if not target_fam:
            # Find an unlocked family close to cancel_count
            fam_map: dict[str, list[Guest]] = {}
            for g in guests:
                if g.rsvpStatus == RsvpStatus.CONFIRMED and not g.locked:
                    fam_map.setdefault(g.familyId, []).append(g)
            candidates = [f for f, mems in fam_map.items() if len(mems) >= 2]
            if candidates:
                target_fam = min(candidates, key=lambda f: abs(len(fam_map[f]) - cancel_count))
        if target_fam:
            for g in guests:
                if g.familyId == target_fam and not g.locked:
                    g.rsvpStatus = RsvpStatus.CANCELLED

    elif scenario.type == ScenarioType.NEW_SEPARATION:
        pair_ids = params.get("guestIds")
        if pair_ids and len(pair_ids) >= 2:
            a, b = pair_ids[0], pair_ids[1]
        else:
            # Pick two guests currently sharing a table in baseline_assignments (not caregiver-linked)
            offset = int(params.get("pairOffset", 0))
            table_groups: dict[str, list[Guest]] = {}
            for g in guests:
                if g.rsvpStatus == RsvpStatus.CONFIRMED:
                    tid = baseline_assignments.get(g.guestId) or g.assignedTableId
                    if tid:
                        table_groups.setdefault(tid, []).append(g)
            chosen: tuple[str, str] | None = None
            valid_pairs: list[tuple[str, str]] = []
            for mems in table_groups.values():
                for i in range(len(mems)):
                    for j in range(i + 1, len(mems)):
                        ga, gb = mems[i], mems[j]
                        if ga.familyId == gb.familyId:
                            continue
                        if ga.caregiverId == gb.guestId or gb.caregiverId == ga.guestId:
                            continue
                        if gb.guestId in ga.mustSitWith or ga.guestId in gb.mustSitWith:
                            continue
                        valid_pairs.append((ga.guestId, gb.guestId))
            if valid_pairs:
                chosen = valid_pairs[offset % len(valid_pairs)]
            elif len(guests) >= 2:
                chosen = (guests[0].guestId, guests[1].guestId)
            a, b = chosen if chosen else ("", "")
        if a and b:
            constraints.append(
                Constraint(
                    constraintId=f"SC-{scenario.scenarioId}-SEP",
                    type=ConstraintType.SEPARATION,
                    guestIds=[a, b],
                    hard=True,
                    description=f"Last-minute separation between {a} and {b}",
                )
            )
