"""Thread-safe local JSON repository mirroring AasaanData with optimistic locking (Sections 13 & 14)."""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Optional

from ..domain import (
    AuditEntry,
    ComparisonResult,
    Constraint,
    Event,
    Guest,
    JobStatus,
    ResilienceCertificate,
    ResilienceContract,
    ScenarioResult,
    SeatingPlan,
    VenueConfig,
)


class ConflictError(Exception):
    """Raised when optimistic locking condition event.version == expected_version fails."""


class NotFoundError(Exception):
    """Raised when an event, guest, plan, or job cannot be found."""


class LocalEventRepository:
    """Persists events, guests, venues, constraints, plans, certificates, jobs, and audit logs locally."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        if data_dir is None:
            data_dir = Path(__file__).resolve().parents[2] / "data"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._jobs: dict[str, JobStatus] = {}

    def _event_file(self, event_id: str) -> Path:
        safe = event_id.replace("#", "_").replace("/", "_")
        return self.data_dir / f"{safe}.json"

    def _load_bundle(self, event_id: str) -> dict:
        path = self._event_file(event_id)
        if not path.exists():
            raise NotFoundError(f"Event '{event_id}' not found.")
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_bundle(self, event_id: str, bundle: dict) -> None:
        path = self._event_file(event_id)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
        tmp.replace(path)

    # ---- Events ----

    def list_events(self) -> list[Event]:
        with self._lock:
            events: list[Event] = []
            for p in sorted(self.data_dir.glob("*.json")):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    if "event" in data:
                        events.append(Event.model_validate(data["event"]))
                except Exception:
                    continue
            return events

    def create_event(
        self,
        event: Event,
        venue: VenueConfig | None = None,
        guests: list[Guest] | None = None,
        constraints: list[Constraint] | None = None,
        contract: ResilienceContract | None = None,
    ) -> Event:
        with self._lock:
            bundle = {
                "event": event.model_dump(),
                "venue": (venue or VenueConfig()).model_dump(),
                "guests": [g.model_dump() for g in (guests or [])],
                "constraints": [c.model_dump() for c in (constraints or [])],
                "contract": (contract or ResilienceContract(eventId=event.eventId)).model_dump(),
                "plans": {},
                "certificates": {},
                "simulationResults": {},
                "comparison": None,
                "audits": [],
            }
            self._save_bundle(event.eventId, bundle)
            return event

    def get_event(self, event_id: str) -> Event:
        with self._lock:
            return Event.model_validate(self._load_bundle(event_id)["event"])

    def update_event(self, event: Event, expected_version: int | None = None) -> Event:
        with self._lock:
            bundle = self._load_bundle(event.eventId)
            current = Event.model_validate(bundle["event"])
            if expected_version is not None and current.version != expected_version:
                raise ConflictError(
                    f"Optimistic lock conflict: expected version {expected_version}, but current version is {current.version}. Refresh and recompute."
                )
            event.version = current.version + 1
            bundle["event"] = event.model_dump()
            self._save_bundle(event.eventId, bundle)
            return event

    # ---- Guests ----

    def get_guests(self, event_id: str) -> list[Guest]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            return [Guest.model_validate(g) for g in bundle["guests"]]

    def save_guests(self, event_id: str, guests: list[Guest], bump_input_version: bool = True) -> Event:
        with self._lock:
            bundle = self._load_bundle(event_id)
            ev = Event.model_validate(bundle["event"])
            bundle["guests"] = [g.model_dump() for g in guests]
            if bump_input_version:
                ev.inputVersion += 1
                ev.version += 1
                bundle["event"] = ev.model_dump()
            self._save_bundle(event_id, bundle)
            return ev

    # ---- Venue ----

    def get_venue(self, event_id: str) -> VenueConfig:
        with self._lock:
            bundle = self._load_bundle(event_id)
            return VenueConfig.model_validate(bundle["venue"])

    def save_venue(self, event_id: str, venue: VenueConfig, bump_input_version: bool = True) -> Event:
        with self._lock:
            bundle = self._load_bundle(event_id)
            ev = Event.model_validate(bundle["event"])
            bundle["venue"] = venue.model_dump()
            if bump_input_version:
                ev.inputVersion += 1
                ev.version += 1
                bundle["event"] = ev.model_dump()
            self._save_bundle(event_id, bundle)
            return ev

    # ---- Constraints ----

    def get_constraints(self, event_id: str) -> list[Constraint]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            return [Constraint.model_validate(c) for c in bundle["constraints"]]

    def save_constraints(self, event_id: str, constraints: list[Constraint], bump_input_version: bool = True) -> Event:
        with self._lock:
            bundle = self._load_bundle(event_id)
            ev = Event.model_validate(bundle["event"])
            bundle["constraints"] = [c.model_dump() for c in constraints]
            if bump_input_version:
                ev.inputVersion += 1
                ev.version += 1
                bundle["event"] = ev.model_dump()
            self._save_bundle(event_id, bundle)
            return ev

    # ---- Contract ----

    def get_contract(self, event_id: str) -> ResilienceContract:
        with self._lock:
            bundle = self._load_bundle(event_id)
            return ResilienceContract.model_validate(bundle["contract"])

    def save_contract(self, event_id: str, contract: ResilienceContract) -> ResilienceContract:
        with self._lock:
            bundle = self._load_bundle(event_id)
            bundle["contract"] = contract.model_dump()
            self._save_bundle(event_id, bundle)
            return contract

    # ---- Plans & Optimistic Publishing ----

    def save_plan(self, event_id: str, plan: SeatingPlan, scenario_results: list[ScenarioResult] | None = None) -> SeatingPlan:
        with self._lock:
            bundle = self._load_bundle(event_id)
            bundle["plans"][plan.planId] = plan.model_dump()
            if scenario_results is not None:
                bundle["simulationResults"][plan.planId] = [r.model_dump() for r in scenario_results]
            self._save_bundle(event_id, bundle)
            return plan

    def get_plan(self, event_id: str, plan_id: str) -> SeatingPlan:
        with self._lock:
            bundle = self._load_bundle(event_id)
            raw = bundle["plans"].get(plan_id)
            if not raw:
                raise NotFoundError(f"Plan '{plan_id}' not found for event '{event_id}'.")
            return SeatingPlan.model_validate(raw)

    def list_plans(self, event_id: str) -> list[SeatingPlan]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            plans = [SeatingPlan.model_validate(p) for p in bundle["plans"].values()]
            plans.sort(key=lambda p: p.createdAt, reverse=True)
            return plans

    def get_simulation_results(self, event_id: str, plan_id: str) -> list[ScenarioResult]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            return [ScenarioResult.model_validate(r) for r in bundle["simulationResults"].get(plan_id, [])]

    def publish_plan_atomic(
        self,
        event_id: str,
        plan_id: str,
        expected_version: int,
        actor: str = "organizer",
    ) -> tuple[Event, SeatingPlan]:
        """
        Optimistic locking publication transaction (Section 14):
        Only succeeds if event.version == expected_version. Updates activePlanId,
        increments event.version, updates guests' assignedTableId/assignedSeatIndex,
        and appends an audit entry atomically.
        """
        with self._lock:
            bundle = self._load_bundle(event_id)
            ev = Event.model_validate(bundle["event"])
            if ev.version != expected_version:
                raise ConflictError(
                    f"Optimistic lock conflict: expected event version {expected_version}, "
                    f"but stored version is {ev.version}. Refresh and recompute."
                )
            raw_plan = bundle["plans"].get(plan_id)
            if not raw_plan:
                raise NotFoundError(f"Plan '{plan_id}' not found.")
            plan = SeatingPlan.model_validate(raw_plan)

            # Mark previously published plans unpublished, publish target
            for pid, p_raw in bundle["plans"].items():
                p_raw["published"] = (pid == plan_id)
            plan.published = True
            plan.version = ev.version + 1
            bundle["plans"][plan_id] = plan.model_dump()

            # Sync guest assignments & seat indices
            seat_lookup: dict[str, tuple[str, int]] = {}
            for tid, seats in plan.seatAllocations.items():
                for s in seats:
                    if s.guestId:
                        seat_lookup[s.guestId] = (tid, s.seatIndex)

            updated_guests: list[dict] = []
            for g_raw in bundle["guests"]:
                gid = g_raw["guestId"]
                if gid in seat_lookup:
                    g_raw["assignedTableId"], g_raw["assignedSeatIndex"] = seat_lookup[gid]
                elif gid in plan.assignments:
                    g_raw["assignedTableId"] = plan.assignments[gid]
                    g_raw["assignedSeatIndex"] = None
                else:
                    g_raw["assignedTableId"] = None
                    g_raw["assignedSeatIndex"] = None
                updated_guests.append(g_raw)
            bundle["guests"] = updated_guests

            ev.activePlanId = plan_id
            ev.version += 1
            bundle["event"] = ev.model_dump()

            audit = AuditEntry(
                auditId=f"AUDIT-{uuid.uuid4().hex[:8].upper()}",
                eventId=event_id,
                action="PUBLISH_PLAN",
                actor=actor,
                eventVersion=ev.version,
                details={"planId": plan_id, "strategyName": plan.strategyName},
            )
            bundle["audits"].append(audit.model_dump())
            self._save_bundle(event_id, bundle)
            return ev, plan

    # ---- Certificates & Comparison ----

    def save_certificate(self, event_id: str, cert: ResilienceCertificate) -> ResilienceCertificate:
        with self._lock:
            bundle = self._load_bundle(event_id)
            bundle["certificates"][cert.certificateId] = cert.model_dump()
            self._save_bundle(event_id, bundle)
            return cert

    def get_certificate(self, event_id: str, certificate_id: str) -> ResilienceCertificate:
        with self._lock:
            bundle = self._load_bundle(event_id)
            raw = bundle["certificates"].get(certificate_id)
            if not raw:
                raise NotFoundError(f"Certificate '{certificate_id}' not found.")
            cert = ResilienceCertificate.model_validate(raw)
            ev = Event.model_validate(bundle["event"])
            cert.currentInputVersion = ev.inputVersion
            cert.outdated = cert.inputVersion != ev.inputVersion
            if cert.outdated:
                from ..domain import CertificateStatus
                cert.status = CertificateStatus.OUTDATED
            return cert

    def list_certificates(self, event_id: str) -> list[ResilienceCertificate]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            ev = Event.model_validate(bundle["event"])
            certs: list[ResilienceCertificate] = []
            for raw in bundle["certificates"].values():
                cert = ResilienceCertificate.model_validate(raw)
                cert.currentInputVersion = ev.inputVersion
                cert.outdated = cert.inputVersion != ev.inputVersion
                if cert.outdated:
                    from ..domain import CertificateStatus
                    cert.status = CertificateStatus.OUTDATED
                certs.append(cert)
            certs.sort(key=lambda c: c.createdAt, reverse=True)
            return certs

    def save_comparison(self, event_id: str, comparison: ComparisonResult) -> ComparisonResult:
        with self._lock:
            bundle = self._load_bundle(event_id)
            bundle["comparison"] = comparison.model_dump()
            self._save_bundle(event_id, bundle)
            return comparison

    def get_comparison(self, event_id: str) -> Optional[ComparisonResult]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            raw = bundle.get("comparison")
            return ComparisonResult.model_validate(raw) if raw else None

    def get_audits(self, event_id: str) -> list[AuditEntry]:
        with self._lock:
            bundle = self._load_bundle(event_id)
            return [AuditEntry.model_validate(a) for a in bundle.get("audits", [])]

    def append_audit(self, event_id: str, action: str, event_version: int, details: dict) -> None:
        with self._lock:
            bundle = self._load_bundle(event_id)
            audit = AuditEntry(
                auditId=f"AUDIT-{uuid.uuid4().hex[:8].upper()}",
                eventId=event_id,
                action=action,
                eventVersion=event_version,
                details=details,
            )
            bundle.setdefault("audits", []).append(audit.model_dump())
            self._save_bundle(event_id, bundle)

    # ---- Jobs (in-memory thread-safe status) ----

    def save_job(self, job: JobStatus) -> JobStatus:
        with self._lock:
            self._jobs[job.jobId] = job.model_copy(deep=True)
            return job

    def get_job(self, job_id: str) -> JobStatus:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                raise NotFoundError(f"Job '{job_id}' not found.")
            return job.model_copy(deep=True)
