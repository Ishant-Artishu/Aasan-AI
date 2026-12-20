"""FastAPI REST API application implementing Section 12 endpoints."""

from __future__ import annotations

import os
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ..ai import AiWeddingCoordinator
from ..domain import (
    Constraint,
    DisruptionScenario,
    Guest,
    ResilienceContract,
    VenueConfig,
)
from ..optimization import ReserveStrategy
from ..repositories import ConflictError, LocalEventRepository, NotFoundError
from ..services import EventService, OptimizationService, ValidationException


class CreateEventRequest(BaseModel):
    eventName: str = Field(..., min_length=1)
    eventDate: str = "2026-12-20"


class UpdateEventRequest(BaseModel):
    eventName: Optional[str] = None
    eventDate: Optional[str] = None
    expectedVersion: Optional[int] = None


class ImportCsvRequest(BaseModel):
    csvText: str
    replace: bool = True


class GeneratePlanRequest(BaseModel):
    mode: str = "RAPID"
    strategies: Optional[list[ReserveStrategy]] = None
    candidateTimeLimit: float = Field(5.0, gt=0, le=20)
    scenarioTimeLimit: float = Field(3.0, gt=0, le=15)


class PublishPlanRequest(BaseModel):
    expectedVersion: Optional[int] = None


class SimulationRequest(BaseModel):
    planId: Optional[str] = None
    scenarios: Optional[list[DisruptionScenario]] = None
    compareConventional: bool = True


class RecoveryCommitRequest(BaseModel):
    scenario: DisruptionScenario
    expectedVersion: int


class CheckInRequest(BaseModel):
    lockSeat: bool = True


class AiInterpretRequest(BaseModel):
    instruction: str = Field(..., min_length=1)


def create_app(repo: LocalEventRepository | None = None, *, cloud=False) -> FastAPI:
    repository = repo or LocalEventRepository()
    event_svc = EventService(repository)
    if cloud:
        from ..cloud.jobs import CloudOptimization
        opt_svc = CloudOptimization(repository)
    else:
        opt_svc = OptimizationService(repository)
    ai_coord = AiWeddingCoordinator()

    app = FastAPI(
        title="AASAN AI — Resilience-First Event Seating API",
        version="1.0.0",
        description="Local REST API for RAPID CP-SAT optimization, parallel resilience verification, and live recovery.",
    )
    if not cloud:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    def handle_err(exc: Exception) -> HTTPException:
        if isinstance(exc, NotFoundError):
            return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
        if isinstance(exc, ConflictError):
            return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
        if isinstance(exc, ValidationException):
            return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"errors": exc.errors})
        if isinstance(exc, ValueError):
            return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
        return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server error" if cloud else str(exc))

    @app.get("/")
    def root() -> dict[str, Any]:
        if cloud:
            return {"status": "ok", "service": "AASAN AI"}
        return {
            "service": "AASAN AI Backend API",
            "status": "ok",
            "apiDocs": "http://127.0.0.1:8000/docs",
            "health": "http://127.0.0.1:8000/health",
            "frontendUrl": "http://localhost:5173 (run: cd frontend && npm run dev)",
        }

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "aasaan-ai"}

    # ---- Events ----

    @app.get("/events")
    def list_events() -> list[dict[str, Any]]:
        return [e.model_dump() for e in repository.list_events()]

    @app.post("/events", status_code=status.HTTP_201_CREATED)
    def create_event(req: CreateEventRequest) -> dict[str, Any]:
        return event_svc.create_event(req.eventName, req.eventDate).model_dump()

    @app.post("/events/demo", status_code=status.HTTP_201_CREATED)
    def create_demo_event() -> dict[str, Any]:
        return event_svc.create_or_reset_demo_event().model_dump()

    @app.get("/events/{eventId}")
    def get_event(eventId: str) -> dict[str, Any]:
        try:
            ev = repository.get_event(eventId)
            venue = repository.get_venue(eventId)
            guests = repository.get_guests(eventId)
            constraints = repository.get_constraints(eventId)
            contract = repository.get_contract(eventId)
            plans = repository.list_plans(eventId)
            certs = repository.list_certificates(eventId)
            comp = repository.get_comparison(eventId)
            return {
                "event": ev.model_dump(),
                "venue": venue.model_dump(),
                "guestSummary": {
                    "total": len(guests),
                    "confirmed": sum(1 for g in guests if g.rsvpStatus.value == "CONFIRMED"),
                    "checkedIn": sum(1 for g in guests if g.checkedIn),
                    "locked": sum(1 for g in guests if g.locked),
                    "wheelchair": sum(1 for g in guests if g.accessibilityRequired),
                    "warmthHigh": sum(1 for g in guests if g.warmthPreference.value == "HIGH"),
                },
                "constraintsCount": len(constraints),
                "contract": contract.model_dump(),
                "plans": [p.model_dump(exclude={"seatAllocations"}) for p in plans],
                "activePlan": repository.get_plan(eventId, ev.activePlanId).model_dump() if ev.activePlanId else None,
                "latestCertificate": certs[0].model_dump() if certs else None,
                "comparison": comp.model_dump() if comp else None,
            }
        except Exception as exc:
            raise handle_err(exc)

    @app.patch("/events/{eventId}")
    def update_event(eventId: str, req: UpdateEventRequest) -> dict[str, Any]:
        try:
            ev = repository.get_event(eventId)
            if req.eventName is not None:
                ev.eventName = req.eventName
            if req.eventDate is not None:
                ev.eventDate = req.eventDate
            return repository.update_event(ev, expected_version=req.expectedVersion).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    # ---- Guests ----

    @app.post("/events/{eventId}/guests/import")
    def import_guests_csv(eventId: str, req: ImportCsvRequest) -> dict[str, Any]:
        try:
            return event_svc.import_guests_csv(eventId, req.csvText, replace=req.replace)
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/guests")
    def get_guests(eventId: str) -> list[dict[str, Any]]:
        try:
            return [g.model_dump() for g in repository.get_guests(eventId)]
        except Exception as exc:
            raise handle_err(exc)

    @app.post("/events/{eventId}/guests", status_code=status.HTTP_201_CREATED)
    def add_guests(eventId: str, guests: list[Guest]) -> dict[str, Any]:
        try:
            ev, added = event_svc.add_guests(eventId, guests)
            return {"event": ev.model_dump(), "added": [g.model_dump() for g in added]}
        except Exception as exc:
            raise handle_err(exc)

    @app.patch("/events/{eventId}/guests/{guestId}")
    def update_guest(eventId: str, guestId: str, patch: dict[str, Any]) -> dict[str, Any]:
        try:
            ev, updated = event_svc.update_guest(eventId, guestId, patch)
            return {"event": ev.model_dump(), "guest": updated.model_dump()}
        except Exception as exc:
            raise handle_err(exc)

    @app.post("/events/{eventId}/guests/{guestId}/check-in")
    def check_in_guest(eventId: str, guestId: str, req: CheckInRequest) -> dict[str, Any]:
        try:
            ev, updated = event_svc.check_in_guest(eventId, guestId, lock_seat=req.lockSeat)
            return {"event": ev.model_dump(), "guest": updated.model_dump()}
        except Exception as exc:
            raise handle_err(exc)

    # ---- Venue ----

    @app.put("/events/{eventId}/venue")
    def configure_venue(eventId: str, venue: VenueConfig) -> dict[str, Any]:
        try:
            ev = event_svc.update_venue(eventId, venue)
            return {"event": ev.model_dump(), "venue": venue.model_dump()}
        except Exception as exc:
            raise handle_err(exc)

    # ---- Constraints ----

    @app.post("/events/{eventId}/constraints", status_code=status.HTTP_201_CREATED)
    def add_constraint(eventId: str, constraint: Constraint) -> dict[str, Any]:
        try:
            ev, saved = event_svc.add_constraint(eventId, constraint)
            return {"event": ev.model_dump(), "constraint": saved.model_dump()}
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/constraints")
    def get_constraints(eventId: str) -> list[dict[str, Any]]:
        try:
            return [c.model_dump() for c in repository.get_constraints(eventId)]
        except Exception as exc:
            raise handle_err(exc)

    @app.delete("/events/{eventId}/constraints/{constraintId}")
    def delete_constraint(eventId: str, constraintId: str) -> dict[str, Any]:
        try:
            return repository.get_event(eventId).model_dump() if False else event_svc.delete_constraint(eventId, constraintId).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    # ---- Plans & Optimization (Async 202 Accepted) ----

    @app.post("/events/{eventId}/plans/generate", status_code=status.HTTP_202_ACCEPTED)
    def generate_plan(eventId: str, req: GeneratePlanRequest | None = None) -> dict[str, Any]:
        try:
            body = req or GeneratePlanRequest()
            job = opt_svc.submit_generate_plan_job(
                event_id=eventId,
                mode=body.mode,
                strategies=body.strategies,
                candidate_time_limit=body.candidateTimeLimit,
                scenario_time_limit=body.scenarioTimeLimit,
            )
            return job.model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/plans")
    def list_plans(eventId: str) -> list[dict[str, Any]]:
        try:
            return [p.model_dump(exclude={"seatAllocations"}) for p in repository.list_plans(eventId)]
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/plans/{planId}")
    def get_plan(eventId: str, planId: str) -> dict[str, Any]:
        try:
            plan = repository.get_plan(eventId, planId)
            sim_results = repository.get_simulation_results(eventId, planId)
            return {"plan": plan.model_dump(), "simulationResults": [r.model_dump() for r in sim_results]}
        except Exception as exc:
            raise handle_err(exc)

    @app.post("/events/{eventId}/plans/{planId}/publish")
    def publish_plan(eventId: str, planId: str, req: PublishPlanRequest | None = None) -> dict[str, Any]:
        try:
            ev, plan = opt_svc.publish_plan(eventId, planId, expected_version=req.expectedVersion if req else None)
            return {"event": ev.model_dump(), "plan": plan.model_dump()}
        except Exception as exc:
            raise handle_err(exc)

    # ---- Contracts, Simulations, Jobs, Certificates & Comparison ----

    @app.post("/events/{eventId}/contracts")
    def save_contract(eventId: str, contract: ResilienceContract) -> dict[str, Any]:
        try:
            repository.get_event(eventId)
            contract.eventId = eventId
            return repository.save_contract(eventId, contract).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/contracts")
    def get_contract(eventId: str) -> dict[str, Any]:
        try:
            return repository.get_contract(eventId).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.post("/events/{eventId}/simulations", status_code=status.HTTP_202_ACCEPTED)
    def run_simulations(eventId: str, req: SimulationRequest | None = None) -> dict[str, Any]:
        try:
            body = req or SimulationRequest()
            job = opt_svc.submit_simulation_job(
                event_id=eventId,
                plan_id=body.planId,
                scenarios=body.scenarios,
                compare_conventional=body.compareConventional,
            )
            return job.model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/comparison")
    def get_comparison(eventId: str) -> dict[str, Any]:
        try:
            comp = repository.get_comparison(eventId)
            if not comp:
                raise NotFoundError("No Two Identical Weddings comparison has been run yet.")
            return comp.model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/jobs/{jobId}")
    def get_job(jobId: str) -> dict[str, Any]:
        try:
            return repository.get_job(jobId).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/certificates")
    def list_certificates(eventId: str) -> list[dict[str, Any]]:
        try:
            return [c.model_dump() for c in repository.list_certificates(eventId)]
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/certificates/{certificateId}")
    def get_certificate(eventId: str, certificateId: str) -> dict[str, Any]:
        try:
            return repository.get_certificate(eventId, certificateId).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    # ---- Live Recovery ----

    @app.post("/events/{eventId}/recovery/preview")
    def preview_recovery(eventId: str, scenario: DisruptionScenario) -> dict[str, Any]:
        try:
            return opt_svc.preview_recovery(eventId, scenario)
        except Exception as exc:
            raise handle_err(exc)

    @app.post("/events/{eventId}/recovery/commit")
    def commit_recovery(eventId: str, req: RecoveryCommitRequest) -> dict[str, Any]:
        try:
            return opt_svc.commit_recovery(eventId, req.scenario, expected_version=req.expectedVersion)
        except Exception as exc:
            raise handle_err(exc)

    # ---- AI Wedding Coordinator ----

    @app.post("/events/{eventId}/ai/interpret")
    def interpret_ai(eventId: str, req: AiInterpretRequest) -> dict[str, Any]:
        try:
            ev = repository.get_event(eventId)
            guests = repository.get_guests(eventId)
            venue = repository.get_venue(eventId)
            constraints = repository.get_constraints(eventId)
            return ai_coord.interpret(req.instruction, ev, guests, venue, constraints).model_dump()
        except Exception as exc:
            raise handle_err(exc)

    @app.get("/events/{eventId}/audits")
    def get_audits(eventId: str) -> list[dict[str, Any]]:
        try:
            return [a.model_dump() for a in repository.get_audits(eventId)]
        except Exception as exc:
            raise handle_err(exc)

    return app


app = None if os.getenv("AASAN_CLOUD") == "1" else create_app()
