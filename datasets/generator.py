"""Deterministic synthetic dataset generator for AASAN AI (Section 17)."""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path
from typing import Any

INDIAN_SURNAMES = [
    "Sharma", "Verma", "Gupta", "Kapoor", "Malhotra", "Mehta", "Joshi", "Patel",
    "Agarwal", "Bansal", "Singhal", "Khanna", "Bhatia", "Chopra", "Nair", "Iyer",
    "Kulkarni", "Deshmukh", "Rao", "Reddy", "Chatterjee", "Banerjee", "Mukherjee",
    "Saxena", "Tiwari", "Mishra", "Pandey", "Srivastava", "Goyal", "Mittal",
    "Sethi", "Kohli", "Ahuja", "Tandon", "Sood", "Bhattacharya", "Menon", "Pillai",
    "Desai", "Shah", "Parekh", "Trivedi", "Chauhan", "Rathore", "Thakur", "Yadav",
    "Kaul", "Gill", "Sandhu", "Bajaj", "Dhingra", "Oberoi",
]

FIRST_NAMES_MALE = [
    "Rajesh", "Vikram", "Arjun", "Rohan", "Amit", "Suresh", "Karan", "Nikhil",
    "Siddharth", "Anil", "Prakash", "Manoj", "Deepak", "Harsh", "Kabir", "Vivaan",
    "Aarav", "Dev", "Gaurav", "Ramesh", "Mahesh", "Sanjay", "Varun", "Tarun",
]

FIRST_NAMES_FEMALE = [
    "Sunita", "Priya", "Ananya", "Meera", "Kavita", "Neha", "Pooja", "Ritu",
    "Shalini", "Kamla", "Sarla", "Asha", "Divya", "Sneha", "Nandini", "Aditi",
    "Kiran", "Geeta", "Suman", "Rekha", "Lakshmi", "Radha", "Anjali", "Maya",
]

ELDER_PREFIXES = ["Dadi", "Dada", "Nani", "Nana", "Tauji", "Taiji"]


def generate_venue(
    num_tables: int = 42,
    capacity_per_table: int = 10,
    warm_tables: int = 12,
    accessible_tables: int = 10,
    seed: int = 2026,
) -> dict[str, Any]:
    """Generate a top-down winter wedding banquet layout with warm zones, entrances, walkways, and stage."""
    rng = random.Random(seed)
    cols = 7
    rows = math.ceil(num_tables / cols)
    start_x = 140.0
    start_y = 210.0
    spacing_x = 152.0
    spacing_y = 105.0

    stage = {
        "label": "Mandap & Main Stage",
        "positionX": 430.0,
        "positionY": 42.0,
        "width": 340.0,
        "height": 78.0,
    }

    warm_zones = [
        {
            "zoneId": "H1",
            "name": "Royal Hearth Left (H1)",
            "heaterIds": ["HTR-1"],
            "active": True,
            "x": 75.0,
            "y": 155.0,
            "width": 325.0,
            "height": 225.0,
        },
        {
            "zoneId": "H2",
            "name": "Mandap Warm Pavilion (H2)",
            "heaterIds": ["HTR-2"],
            "active": True,
            "x": 435.0,
            "y": 155.0,
            "width": 325.0,
            "height": 225.0,
        },
        {
            "zoneId": "H3",
            "name": "Royal Hearth Right (H3)",
            "heaterIds": ["HTR-3"],
            "active": True,
            "x": 795.0,
            "y": 155.0,
            "width": 325.0,
            "height": 225.0,
        },
    ]

    heaters = [
        {"heaterId": "HTR-1", "label": "Heater H1", "warmZoneId": "H1", "positionX": 235.0, "positionY": 168.0, "radius": 150.0, "active": True},
        {"heaterId": "HTR-2", "label": "Heater H2", "warmZoneId": "H2", "positionX": 595.0, "positionY": 168.0, "radius": 150.0, "active": True},
        {"heaterId": "HTR-3", "label": "Heater H3", "warmZoneId": "H3", "positionX": 955.0, "positionY": 168.0, "radius": 150.0, "active": True},
    ]

    entrances = [
        {"entranceId": "ENT-1", "label": "West Garden Entrance", "positionX": 30.0, "positionY": 670.0, "width": 30.0, "height": 110.0, "draughtRadius": 190.0},
        {"entranceId": "ENT-2", "label": "East Courtyard Gate", "positionX": 1140.0, "positionY": 670.0, "width": 30.0, "height": 110.0, "draughtRadius": 190.0},
    ]

    walkways = [
        {"walkwayId": "WLK-1", "label": "Central Accessible Aisle", "points": [600.0, 130.0, 600.0, 800.0], "width": 44.0},
        {"walkwayId": "WLK-2", "label": "Cross Accessible Corridor", "points": [60.0, 480.0, 1140.0, 480.0], "width": 38.0},
    ]

    # Pick warm tables from front 2-3 rows (first 14 tables)
    warm_table_indices = set()
    # 4 tables in H1 (cols 0,1 rows 0,1), 4 in H2 (cols 2,3,4 rows 0,1), 4 in H3 (cols 5,6 rows 0,1)
    h1_set = {0, 1, 7, 8}
    h2_set = {2, 3, 9, 10}
    h3_set = {5, 6, 12, 13}
    for idx in sorted(h1_set | h2_set | h3_set):
        if len(warm_table_indices) < warm_tables and idx < num_tables:
            warm_table_indices.add(idx)

    # Pick accessible tables along the central accessible aisle & cross corridor
    aisle_candidates = [2, 3, 9, 10, 16, 17, 23, 24, 30, 31, 37, 38, 14, 21]
    accessible_indices = set()
    for idx in aisle_candidates:
        if idx < num_tables and len(accessible_indices) < accessible_tables:
            accessible_indices.add(idx)
    while len(accessible_indices) < min(accessible_tables, num_tables):
        accessible_indices.add(rng.randrange(num_tables))

    tables = []
    stage_cx = stage["positionX"] + stage["width"] / 2.0
    stage_cy = stage["positionY"] + stage["height"] / 2.0

    for i in range(num_tables):
        r = i // cols
        c = i % cols
        x = start_x + c * spacing_x
        y = start_y + r * spacing_y

        warm_zone_id = None
        if i in warm_table_indices:
            if i in h1_set:
                warm_zone_id = "H1"
            elif i in h2_set:
                warm_zone_id = "H2"
            else:
                warm_zone_id = "H3"

        near_draught = (r >= rows - 2) and (c in (0, 6)) and (warm_zone_id is None)
        acc_pos = 2 if i in accessible_indices else 0
        dist = round(math.hypot(x - stage_cx, y - stage_cy) / 80.0, 2)

        tables.append(
            {
                "tableId": f"T{i + 1:02d}",
                "label": f"Table {i + 1:02d}",
                "capacity": capacity_per_table,
                "accessiblePositions": acc_pos,
                "accessibleSeatIndices": list(range(acc_pos)),
                "warmZoneId": warm_zone_id,
                "nearDraught": near_draught,
                "stageDistance": dist,
                "positionX": x,
                "positionY": y,
                "radius": 38.0,
                "available": True,
            }
        )

    return {
        "venueId": "VENUE#SHARMA2026",
        "name": "The Royal Winter Courtyard — Sharma Wedding",
        "width": 1200.0,
        "height": 840.0,
        "stage": stage,
        "tables": tables,
        "warmZones": warm_zones,
        "heaters": heaters,
        "entrances": entrances,
        "walkways": walkways,
    }


def generate_guests(
    total_guests: int = 400,
    num_families: int = 52,
    warm_pref_count: int = 50,
    wheelchair_count: int = 8,
    separation_pairs: int = 15,
    caregiver_pairs: int = 8,
    seed: int = 2026,
) -> list[dict[str, Any]]:
    """Generate a realistic synthetic guest list with families, accessibility, warmth, caregivers, and conflicts."""
    rng = random.Random(seed)
    guests: list[dict[str, Any]] = []

    # Build family sizes summing to total_guests
    if total_guests <= 25:
        num_families = max(3, total_guests // 4)
    elif total_guests <= 110:
        num_families = max(12, total_guests // 6)

    family_sizes: list[int] = [2] * num_families
    remaining = total_guests - sum(family_sizes)
    while remaining > 0:
        idx = rng.randrange(num_families)
        add = min(remaining, rng.choice([1, 2, 3]))
        if family_sizes[idx] + add <= 9:
            family_sizes[idx] += add
            remaining -= add
        elif all(s >= 9 for s in family_sizes):
            family_sizes.append(min(remaining, 6))
            remaining -= family_sizes[-1]

    surnames = (INDIAN_SURNAMES * ((len(family_sizes) // len(INDIAN_SURNAMES)) + 1))[: len(family_sizes)]

    g_counter = 1
    family_members: dict[str, list[str]] = {}
    for f_idx, size in enumerate(family_sizes):
        surname = surnames[f_idx]
        family_id = f"FAM-{f_idx + 1:02d}-{surname.upper()}"
        members: list[str] = []
        is_vip_family = f_idx < max(2, len(family_sizes) // 10)
        for m_idx in range(size):
            gid = f"G{g_counter:03d}"
            g_counter += 1
            female = (m_idx % 2 == 1)
            first = rng.choice(FIRST_NAMES_FEMALE if female else FIRST_NAMES_MALE)
            is_elder = m_idx == 0 and f_idx % 2 == 0
            if is_elder and f_idx < 24:
                prefix = ELDER_PREFIXES[f_idx % len(ELDER_PREFIXES)]
                name = f"{prefix} {first} {surname}"
            else:
                name = f"{first} {surname}"
            guests.append(
                {
                    "guestId": gid,
                    "name": name,
                    "familyId": family_id,
                    "rsvpStatus": "CONFIRMED",
                    "accessibilityRequired": False,
                    "warmthPreference": "NONE",
                    "mandatoryThermal": False,
                    "isVip": is_vip_family and m_idx < 2,
                    "isElder": is_elder,
                    "caregiverId": None,
                    "mustSitWith": [],
                    "mustNotSitWith": [],
                    "preferredCompanions": [],
                    "preferredTableId": None,
                    "assignedTableId": None,
                    "assignedSeatIndex": None,
                    "checkedIn": False,
                    "locked": False,
                    "notes": "VIP Family" if (is_vip_family and m_idx < 2) else "",
                }
            )
            members.append(gid)
        family_members[family_id] = members

    guest_by_id = {g["guestId"]: g for g in guests}

    # Assign wheelchair guests + mandatory caregivers within the same family
    eligible_families = [fid for fid, mems in family_members.items() if len(mems) >= 2]
    rng.shuffle(eligible_families)
    wc_assigned = 0
    for fid in eligible_families:
        if wc_assigned >= min(wheelchair_count, caregiver_pairs):
            break
        mems = family_members[fid]
        wc_gid = mems[0]
        cg_gid = mems[1]
        guest_by_id[wc_gid]["accessibilityRequired"] = True
        guest_by_id[wc_gid]["caregiverId"] = cg_gid
        guest_by_id[wc_gid]["warmthPreference"] = "HIGH"
        guest_by_id[wc_gid]["notes"] = "Wheelchair accessible + caregiver required"
        guest_by_id[cg_gid]["notes"] = f"Caregiver for {wc_gid}"
        wc_assigned += 1

    # Assign warm preference guests (prioritizing elders)
    warm_assigned = sum(1 for g in guests if g["warmthPreference"] == "HIGH")
    elders_first = sorted(guests, key=lambda g: (not g["isElder"], g["guestId"]))
    for g in elders_first:
        if warm_assigned >= warm_pref_count:
            break
        if g["warmthPreference"] != "HIGH":
            g["warmthPreference"] = "HIGH"
            if g["isElder"] and warm_assigned < max(8, warm_pref_count // 3):
                g["mandatoryThermal"] = True
            warm_assigned += 1

    # Add preferred companions within families
    for fid, mems in family_members.items():
        if len(mems) >= 2:
            a, b = mems[0], mems[1]
            if b not in guest_by_id[a]["preferredCompanions"]:
                guest_by_id[a]["preferredCompanions"].append(b)
        if len(mems) >= 4:
            a, b = mems[2], mems[3]
            if b not in guest_by_id[a]["preferredCompanions"]:
                guest_by_id[a]["preferredCompanions"].append(b)

    # Add mandatory separation pairs across distinct families (not caregiver-linked)
    fids = list(family_members.keys())
    sep_count = 0
    attempts = 0
    existing_pairs: set[tuple[str, str]] = set()
    while sep_count < separation_pairs and attempts < 500 and len(fids) >= 2:
        attempts += 1
        f1, f2 = rng.sample(fids, 2)
        g1 = rng.choice(family_members[f1])
        g2 = rng.choice(family_members[f2])
        pair = (min(g1, g2), max(g1, g2))
        if pair in existing_pairs:
            continue
        # Avoid separating two wheelchair guests unnecessarily or caregiver pairs
        if guest_by_id[g1]["accessibilityRequired"] and guest_by_id[g2]["accessibilityRequired"]:
            continue
        existing_pairs.add(pair)
        guest_by_id[g1]["mustNotSitWith"].append(g2)
        guest_by_id[g2]["mustNotSitWith"].append(g1)
        sep_count += 1

    return guests


def generate_training_scenarios() -> list[dict[str, Any]]:
    """Generate the 12 core scenarios (S01-S12) plus combined scenarios from Section 7."""
    return [
        {"scenarioId": "S01", "type": "UNEXPECTED_FAMILY", "name": "Unexpected family of 2", "description": "2 unexpected outstation guests arrive", "params": {"guestCount": 2, "familyName": "Kulkarni-Late"}},
        {"scenarioId": "S02", "type": "UNEXPECTED_FAMILY", "name": "Unexpected family of 4", "description": "Gupta family brings 4 extra guests", "params": {"guestCount": 4, "familyName": "Gupta-Extra"}},
        {"scenarioId": "S03", "type": "UNEXPECTED_FAMILY", "name": "Unexpected family of 6", "description": "6 unexpected relatives arrive together", "params": {"guestCount": 6, "familyName": "Kapoor-Relatives"}},
        {"scenarioId": "S04", "type": "UNEXPECTED_FAMILY", "name": "Unexpected family of 8", "description": "Large family group of 8 arrives last minute", "params": {"guestCount": 8, "familyName": "Bhatia-Contingent"}},
        {"scenarioId": "S05", "type": "ADDITIONAL_WHEELCHAIR", "name": "1 additional wheelchair guest", "description": "1 guest requires wheelchair-accessible seating + caregiver", "params": {"wheelchairCount": 1, "withCaregiver": True}},
        {"scenarioId": "S06", "type": "ADDITIONAL_WHEELCHAIR", "name": "2 additional wheelchair guests", "description": "2 guests require wheelchair-accessible seating", "params": {"wheelchairCount": 2, "withCaregiver": False}},
        {"scenarioId": "S07", "type": "HEATER_FAILURE", "name": "Heater H1 failure", "description": "Warm zone H1 heater malfunctions before dinner", "params": {"zoneId": "H1"}},
        {"scenarioId": "S08", "type": "HEATER_FAILURE", "name": "Heater H2 failure", "description": "Warm zone H2 heater malfunctions before dinner", "params": {"zoneId": "H2"}},
        {"scenarioId": "S09", "type": "TABLE_UNAVAILABLE", "name": "Table T01 unavailable", "description": "Table T01 damaged / blocked by catering", "params": {"tableId": "T01"}},
        {"scenarioId": "S10", "type": "TABLE_UNAVAILABLE", "name": "Table T21 unavailable", "description": "Table T21 removed for stage equipment", "params": {"tableId": "T21"}},
        {"scenarioId": "S11", "type": "FAMILY_CANCELLATION", "name": "Family cancellation (5 guests)", "description": "A family of ~5 guests cancels last minute", "params": {"cancelCount": 5}},
        {"scenarioId": "S12", "type": "NEW_SEPARATION", "name": "New guest separation requirement", "description": "Two guests must not share a table", "params": {"pairOffset": 0}},
        {
            "scenarioId": "S13",
            "type": "COMBINED",
            "name": "Combined: 4 guests + Heater H1 failure",
            "description": "4 unexpected guests arrive while warm zone H1 fails",
            "params": {},
            "subScenarios": [
                {"scenarioId": "S13a", "type": "UNEXPECTED_FAMILY", "name": "4 extra guests", "params": {"guestCount": 4, "familyName": "Verma-Late"}},
                {"scenarioId": "S13b", "type": "HEATER_FAILURE", "name": "H1 failure", "params": {"zoneId": "H1"}},
            ],
        },
        {
            "scenarioId": "S14",
            "type": "COMBINED",
            "name": "Combined: 1 wheelchair + Table T15 unavailable",
            "description": "1 extra wheelchair guest arrives while Table T15 becomes unavailable",
            "params": {},
            "subScenarios": [
                {"scenarioId": "S14a", "type": "ADDITIONAL_WHEELCHAIR", "name": "1 wheelchair guest", "params": {"wheelchairCount": 1, "withCaregiver": True}},
                {"scenarioId": "S14b", "type": "TABLE_UNAVAILABLE", "name": "T15 unavailable", "params": {"tableId": "T15"}},
            ],
        },
    ]


def generate_unseen_scenarios() -> list[dict[str, Any]]:
    """Held-out unseen scenarios for generalization testing (Section 17)."""
    return [
        {"scenarioId": "U01", "type": "UNEXPECTED_FAMILY", "name": "Unseen: Family of 3 arrives", "description": "3 unannounced guests arrive", "params": {"guestCount": 3, "familyName": "Desai-Unseen"}},
        {"scenarioId": "U02", "type": "UNEXPECTED_FAMILY", "name": "Unseen: Family of 5 arrives", "description": "5 unannounced guests arrive", "params": {"guestCount": 5, "familyName": "Nair-Unseen"}},
        {"scenarioId": "U03", "type": "UNEXPECTED_FAMILY", "name": "Unseen: Family of 7 arrives", "description": "7 unannounced guests arrive", "params": {"guestCount": 7, "familyName": "Chauhan-Unseen"}},
        {"scenarioId": "U04", "type": "HEATER_FAILURE", "name": "Unseen: Heater H3 failure", "description": "Warm zone H3 goes offline", "params": {"zoneId": "H3"}},
        {"scenarioId": "U05", "type": "TABLE_UNAVAILABLE", "name": "Unseen: Table T10 unavailable", "description": "Accessible table T10 blocked", "params": {"tableId": "T10"}},
        {"scenarioId": "U06", "type": "TABLE_UNAVAILABLE", "name": "Unseen: Table T35 unavailable", "description": "Rear table T35 blocked", "params": {"tableId": "T35"}},
        {"scenarioId": "U07", "type": "ADDITIONAL_WHEELCHAIR", "name": "Unseen: 2 wheelchair + caregiver", "description": "2 wheelchair guests with caregivers", "params": {"wheelchairCount": 2, "withCaregiver": True}},
        {"scenarioId": "U08", "type": "NEW_SEPARATION", "name": "Unseen: New separation pair #2", "description": "Newly requested guest separation", "params": {"pairOffset": 3}},
        {
            "scenarioId": "U09",
            "type": "COMBINED",
            "name": "Unseen Combined: 6 guests + H3 failure",
            "description": "6 unexpected guests + Heater H3 failure",
            "params": {},
            "subScenarios": [
                {"scenarioId": "U09a", "type": "UNEXPECTED_FAMILY", "name": "6 extra guests", "params": {"guestCount": 6, "familyName": "Rathore-Unseen"}},
                {"scenarioId": "U09b", "type": "HEATER_FAILURE", "name": "H3 failure", "params": {"zoneId": "H3"}},
            ],
        },
        {
            "scenarioId": "U10",
            "type": "COMBINED",
            "name": "Unseen Combined: 3 guests + 1 wheelchair + T24 unavailable",
            "description": "Triple disruption stress test",
            "params": {},
            "subScenarios": [
                {"scenarioId": "U10a", "type": "UNEXPECTED_FAMILY", "name": "3 extra guests", "params": {"guestCount": 3, "familyName": "Menon-Unseen"}},
                {"scenarioId": "U10b", "type": "ADDITIONAL_WHEELCHAIR", "name": "1 wheelchair guest", "params": {"wheelchairCount": 1, "withCaregiver": False}},
                {"scenarioId": "U10c", "type": "TABLE_UNAVAILABLE", "name": "T24 unavailable", "params": {"tableId": "T24"}},
            ],
        },
    ]


def write_guests_csv(guests: list[dict[str, Any]], path: Path) -> None:
    fieldnames = [
        "guestId", "name", "familyId", "rsvpStatus", "accessibilityRequired",
        "warmthPreference", "mandatoryThermal", "isVip", "isElder", "caregiverId",
        "mustSitWith", "mustNotSitWith", "preferredCompanions", "preferredTableId",
        "checkedIn", "locked", "notes",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for g in guests:
            row = {k: g.get(k, "") for k in fieldnames}
            row["mustSitWith"] = ";".join(g.get("mustSitWith", []))
            row["mustNotSitWith"] = ";".join(g.get("mustNotSitWith", []))
            row["preferredCompanions"] = ";".join(g.get("preferredCompanions", []))
            writer.writerow(row)


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    out_dir.mkdir(parents=True, exist_ok=True)

    # Main 400-guest dataset
    guests_400 = generate_guests(
        total_guests=400, num_families=52, warm_pref_count=50,
        wheelchair_count=8, separation_pairs=15, caregiver_pairs=8, seed=2026,
    )
    venue_42 = generate_venue(num_tables=42, capacity_per_table=10, warm_tables=12, accessible_tables=10, seed=2026)
    write_guests_csv(guests_400, out_dir / "synthetic_guests.csv")
    (out_dir / "venue.json").write_text(json.dumps(venue_42, indent=2), encoding="utf-8")
    (out_dir / "training_scenarios.json").write_text(json.dumps(generate_training_scenarios(), indent=2), encoding="utf-8")
    (out_dir / "unseen_test_scenarios.json").write_text(json.dumps(generate_unseen_scenarios(), indent=2), encoding="utf-8")

    # 20-guest debug dataset
    guests_20 = generate_guests(
        total_guests=20, num_families=5, warm_pref_count=4,
        wheelchair_count=1, separation_pairs=2, caregiver_pairs=1, seed=101,
    )
    venue_3 = generate_venue(num_tables=3, capacity_per_table=8, warm_tables=2, accessible_tables=1, seed=101)
    write_guests_csv(guests_20, out_dir / "debug_20_guests.csv")
    (out_dir / "debug_venue_3tables.json").write_text(json.dumps(venue_3, indent=2), encoding="utf-8")

    # 100-guest integration dataset
    guests_100 = generate_guests(
        total_guests=100, num_families=16, warm_pref_count=14,
        wheelchair_count=3, separation_pairs=5, caregiver_pairs=3, seed=404,
    )
    venue_11 = generate_venue(num_tables=11, capacity_per_table=10, warm_tables=4, accessible_tables=3, seed=404)
    write_guests_csv(guests_100, out_dir / "integration_100_guests.csv")
    (out_dir / "integration_venue_11tables.json").write_text(json.dumps(venue_11, indent=2), encoding="utf-8")

    print(f"Generated datasets in {out_dir}")


if __name__ == "__main__":
    main()
