"""RAPID end-to-end, certificate staleness, optimistic locking, AI, and FastAPI integration tests."""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.src.ai import AiWeddingCoordinator
from backend.src.api import create_app
from backend.src.domain import (
    CertificateStatus,
    DisruptionScenario,
    Event,
    Guest,
    ResilienceContract,
    ScenarioType,
    VenueConfig,
)
from backend.src.optimization import ReserveStrategy, run_rapid_optimization
from backend.src.repositories import LocalEventRepository
from backend.src.resilience import build_resilience_certificate
from datasets.generator import generate_guests, generate_venue


def test_rapid_and_certificate_staleness() -> None:
    guests = [Guest.model_validate(g) for g in generate_guests(total_guests=100, warm_pref_count=12, wheelchair_count=2, caregiver_pairs=2, seed=404)]
    venue = VenueConfig.model_validate(generate_venue(num_tables=11, capacity_per_table=10, warm_tables=4, accessible_tables=3, seed=404))
    ev = Event(eventId="EVT-100", eventName="Test 100", inputVersion=1)
    contract = ResilienceContract(eventId="EVT-100", maxUnexpectedFamilySize=4, additionalWheelchairPositions=1)

    res = run_rapid_optimization(
        event_id="EVT-100",
        guests=guests,
        venue=venue,
        constraints=[],
        contract=contract,
        strategies=[ReserveStrategy.COMFORT_FIRST, ReserveStrategy.CONTIGUOUS_FAMILY, ReserveStrategy.COMBINED_RESERVE],
        candidate_time_limit=4.0,
        scenario_time_limit=2.5,
        input_version=1,
    )
    assert res.selectedPlan.resilienceScore is not None
    assert len(res.candidates) == 3

    selected_eval = next(c for c in res.candidates if c.plan.planId == res.selectedPlan.planId)
    cert = build_resilience_certificate(ev, res.selectedPlan, contract, guests, venue, selected_eval.scenarioResults)
    assert not cert.outdated

    # Bump event inputVersion -> certificate must become outdated
    ev.inputVersion = 2
    cert_stale = build_resilience_certificate(ev, res.selectedPlan, contract, guests, venue, selected_eval.scenarioResults)
    assert cert_stale.outdated
    assert cert_stale.status == CertificateStatus.OUTDATED


def test_ai_hinglish_coordinator() -> None:
    guests = [
        Guest(guestId="G001", name="Dadi Kamla Sharma", familyId="FAM-01", isElder=True),
        Guest(guestId="G002", name="Sharma Uncle", familyId="FAM-01"),
        Guest(guestId="G003", name="Verma Uncle", familyId="FAM-02"),
    ]
    venue = VenueConfig.model_validate(generate_venue(num_tables=3, capacity_per_table=8, warm_tables=2, accessible_tables=1))
    ev = Event(eventId="EVT-AI", eventName="AI Test")
    coord = AiWeddingCoordinator()

    resp = coord.interpret(
        "Dadi ko heater ke paas bithana, Sharma uncle aur Verma uncle ek table par nahi hone chahiye. Gupta family ke chaar extra guests aa rahe hain.",
        ev,
        guests,
        venue,
        [],
    )
    actions = [p.action.value for p in resp.proposals]
    assert "UPDATE_PREFERENCE" in actions
    assert "ADD_CONSTRAINT" in actions
    assert "ADD_GUESTS" in actions
    assert resp.requiresOrganizerApproval is True
    add_guest_prop = next(p for p in resp.proposals if p.action.value == "ADD_GUESTS")
    assert add_guest_prop.payload["guestCount"] == 4


def test_api_end_to_end_and_optimistic_locking() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        repo = LocalEventRepository(data_dir=tmpdir)
        client = TestClient(create_app(repo))

        # 1. Create small event via CSV import (20 guests)
        r_ev = client.post("/events", json={"eventName": "Integration Wedding", "eventDate": "2026-12-20"})
        assert r_ev.status_code == 201
        event_id = r_ev.json()["eventId"]

        venue = generate_venue(num_tables=3, capacity_per_table=8, warm_tables=2, accessible_tables=1, seed=101)
        r_ven = client.put(f"/events/{event_id}/venue", json=venue)
        assert r_ven.status_code == 200

        csv_path = ROOT / "datasets" / "debug_20_guests.csv"
        if csv_path.exists():
            csv_text = csv_path.read_text(encoding="utf-8")
        else:
            csv_text = "guestId,name,familyId\nG001,Rajesh Sharma,FAM-1\nG002,Sunita Sharma,FAM-1\n"
        r_imp = client.post(f"/events/{event_id}/guests/import", json={"csvText": csv_text, "replace": True})
        assert r_imp.status_code == 200

        # 2. Generate RAPID plan (async 202 + polling)
        r_gen = client.post(
            f"/events/{event_id}/plans/generate",
            json={"mode": "RAPID", "strategies": ["A_COMFORT_FIRST", "F_COMBINED_RESERVE"], "candidateTimeLimit": 4.0, "scenarioTimeLimit": 2.0},
        )
        assert r_gen.status_code == 202
        job_id = r_gen.json()["jobId"]

        job_data = None
        for _ in range(60):
            jr = client.get(f"/jobs/{job_id}")
            assert jr.status_code == 200
            job_data = jr.json()
            if job_data["state"] in ("COMPLETED", "FAILED"):
                break
            time.sleep(0.2)
        assert job_data is not None and job_data["state"] == "COMPLETED"
        plan_id = job_data["resultId"]

        # 3. Verify optimistic locking on /publish (stale version -> 409 Conflict)
        ev_now = client.get(f"/events/{event_id}").json()["event"]
        current_ver = ev_now["version"]
        r_stale = client.post(f"/events/{event_id}/plans/{plan_id}/publish", json={"expectedVersion": current_ver - 1})
        assert r_stale.status_code == 409

        r_ok = client.post(f"/events/{event_id}/plans/{plan_id}/publish", json={"expectedVersion": current_ver})
        assert r_ok.status_code == 200

        # 4. Preview & Commit live recovery
        scenario = {"scenarioId": "LIVE-1", "type": "UNEXPECTED_FAMILY", "name": "2 late guests", "params": {"guestCount": 2, "familyName": "Joshi"}}
        r_prev = client.post(f"/events/{event_id}/recovery/preview", json=scenario)
        assert r_prev.status_code == 200
        assert r_prev.json()["validationPassed"] is True

        new_ver = r_ok.json()["event"]["version"]
        r_comm = client.post(f"/events/{event_id}/recovery/commit", json={"scenario": scenario, "expectedVersion": new_ver})
        assert r_comm.status_code == 200
        assert r_comm.json()["event"]["version"] == new_ver + 1
