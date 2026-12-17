"""Optimization, simulation, comparison, recovery, and publication service (Sections 11, 12, 14, 15)."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from ..domain import (
    ComparisonResult,
    Constraint,
    DisruptionScenario,
    Event,
    Guest,
    JobState,
    JobStatus,
    RelocationDetail,
    ResilienceCertificate,
    ResilienceContract,
    ScenarioResult,
    ScenarioType,
    SeatingPlan,
    SolverStatus,
    ValidationStatus,
    VenueConfig,
)
from ..optimization import (
    ReserveStrategy,
    build_comparison_result,
    run_rapid_optimization,
    solve_minimum_disruption_recovery,
    solve_with_strategy,
)
from ..resilience import (
    apply_scenario_to_state,
    build_resilience_certificate,
    evaluate_plan_against_scenarios,
    generate_scenarios_from_contract,
    score_candidate_results,
)
from ..repositories import ConflictError, LocalEventRepository, NotFoundError
from ..validation import IndependentPlanValidator, allocate_seats_deterministically


class OptimizationService:
    """Orchestrates async RAPID generation, resilience testing, comparison, and recovery."""

    def __init__(self, repo: LocalEventRepository) -> None:
        self.repo = repo

    # ---- Async Plan Generation (RAPID + Conventional Baseline) ----

    def submit_generate_plan_job(
        self,
        event_id: str,
        mode: str = "RAPID",
        strategies: list[ReserveStrategy] | None = None,
        candidate_time_limit: float = 5.0,
        scenario_time_limit: float = 3.0,
    ) -> JobStatus:
        ev = self.repo.get_event(event_id)
        job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"
        job = JobStatus(
            jobId=job_id,
            eventId=event_id,
            jobType=f"GENERATE_{mode}",
            state=JobState.PENDING,
            stage="Queued optimization workflow",
            progress=0,
        )
        self.repo.save_job(job)

        thread = threading.Thread(
            target=self._run_generate_worker,
            args=(job_id, event_id, ev.inputVersion, mode, strategies, candidate_time_limit, scenario_time_limit),
            daemon=True,
        )
        thread.start()
        return job

    def _run_generate_worker(
        self,
        job_id: str,
        event_id: str,
        input_version: int,
        mode: str,
        strategies: list[ReserveStrategy] | None,
        candidate_time_limit: float,
        scenario_time_limit: float,
    ) -> None:
        try:
            ev = self.repo.get_event(event_id)
            guests = self.repo.get_guests(event_id)
            venue = self.repo.get_venue(event_id)
            constraints = self.repo.get_constraints(event_id)
            contract = self.repo.get_contract(event_id)

            self._update_job(job_id, JobState.RUNNING, "Loading event snapshot", 5, 1, 100)

            if mode.upper() == "CONVENTIONAL":
                plan = solve_with_strategy(
                    event_id=event_id,
                    guests=guests,
                    venue=venue,
                    constraints=constraints,
                    strategy=ReserveStrategy.COMFORT_FIRST,
                    time_limit_seconds=candidate_time_limit,
                    input_version=ev.inputVersion,
                    plan_version=ev.version,
                )
                self.repo.save_plan(event_id, plan)
                if plan.validationStatus == ValidationStatus.PASSED:
                    ev.conventionalPlanId = plan.planId
                    self.repo.update_event(ev)
                self._update_job(
                    job_id,
                    JobState.COMPLETED,
                    "Conventional baseline generated",
                    100,
                    1,
                    1,
                    result_id=plan.planId,
                )
                return

            def on_progress(stage: str, done: int, total: int, detail: str) -> None:
                pct = min(95, max(10, int(100 * done / max(1, total))))
                self._update_job(job_id, JobState.RUNNING, f"{stage}: {detail}", pct, done, total)

            rapid_res = run_rapid_optimization(
                event_id=event_id,
                guests=guests,
                venue=venue,
                constraints=constraints,
                contract=contract,
                strategies=strategies,
                candidate_time_limit=candidate_time_limit,
                scenario_time_limit=scenario_time_limit,
                input_version=ev.inputVersion,
                plan_version=ev.version,
                on_progress=on_progress,
            )

            # Save all candidate plans & their simulation results
            selected_results: list[ScenarioResult] = []
            conv_results: list[ScenarioResult] = []
            for cand in rapid_res.candidates:
                self.repo.save_plan(event_id, cand.plan, scenario_results=cand.scenarioResults)
                if cand.plan.planId == rapid_res.selectedPlan.planId:
                    selected_results = cand.scenarioResults
                if cand.plan.planId == rapid_res.conventionalPlan.planId:
                    conv_results = cand.scenarioResults

            # Auto-generate Resilience Certificate for the winning RAPID plan
            cert: Optional[ResilienceCertificate] = None
            if rapid_res.selectedPlan.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
                cert = build_resilience_certificate(
                    event=ev,
                    plan=rapid_res.selectedPlan,
                    contract=contract,
                    guests=guests,
                    venue=venue,
                    scenario_results=selected_results,
                )
                self.repo.save_certificate(event_id, cert)

                # Save Two Identical Weddings comparison immediately
                if rapid_res.conventionalPlan.solverStatus in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
                    comp = build_comparison_result(
                        event_id=event_id,
                        conventional_plan=rapid_res.conventionalPlan,
                        conventional_results=conv_results,
                        aasan_plan=rapid_res.selectedPlan,
                        aasan_results=selected_results,
                        guests=guests,
                        venue=venue,
                    )
                    self.repo.save_comparison(event_id, comp)

                # Record conventionalPlanId & auto-publish selected plan if none active yet
                latest_ev = self.repo.get_event(event_id)
                latest_ev.conventionalPlanId = rapid_res.conventionalPlan.planId
                self.repo.update_event(latest_ev)
                if rapid_res.selectedPlan.validationStatus == ValidationStatus.PASSED:
                    refreshed_ev = self.repo.get_event(event_id)
                    self.repo.publish_plan_atomic(
                        event_id=event_id,
                        plan_id=rapid_res.selectedPlan.planId,
                        expected_version=refreshed_ev.version,
                        actor="rapid-auto-publish",
                    )

            self._update_job(
                job_id,
                JobState.COMPLETED,
                f"RAPID completed ({rapid_res.selectedPlan.strategyName})",
                100,
                len(rapid_res.scenarios),
                len(rapid_res.scenarios),
                result_id=rapid_res.selectedPlan.planId,
                details={
                    "selectedPlanId": rapid_res.selectedPlan.planId,
                    "conventionalPlanId": rapid_res.conventionalPlan.planId,
                    "certificateId": cert.certificateId if cert else None,
                    "candidateIds": [c.plan.planId for c in rapid_res.candidates],
                    "runtimeMs": rapid_res.totalRuntimeMs,
                },
            )
        except Exception as exc:
            self._update_job(job_id, JobState.FAILED, "Optimization failed", 100, 0, 1, error=str(exc))

    # ---- Async Resilience Simulation / Two Identical Weddings ----

    def submit_simulation_job(
        self,
        event_id: str,
        plan_id: Optional[str] = None,
        scenarios: list[DisruptionScenario] | None = None,
        compare_conventional: bool = True,
    ) -> JobStatus:
        ev = self.repo.get_event(event_id)
        target_plan_id = plan_id or ev.activePlanId
        if not target_plan_id:
            raise NotFoundError("No active seating plan found for this event. Generate a plan first.")

        job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"
        job = JobStatus(
            jobId=job_id,
            eventId=event_id,
            jobType="RESILIENCE_SIMULATION",
            state=JobState.PENDING,
            stage="Queued resilience simulation",
            progress=0,
        )
        self.repo.save_job(job)
        threading.Thread(
            target=self._run_simulation_worker,
            args=(job_id, event_id, target_plan_id, scenarios, compare_conventional),
            daemon=True,
        ).start()
        return job

    def _run_simulation_worker(
        self,
        job_id: str,
        event_id: str,
        plan_id: str,
        custom_scenarios: list[DisruptionScenario] | None,
        compare_conventional: bool,
    ) -> None:
        try:
            ev = self.repo.get_event(event_id)
            guests = self.repo.get_guests(event_id)
            venue = self.repo.get_venue(event_id)
            constraints = self.repo.get_constraints(event_id)
            contract = self.repo.get_contract(event_id)
            plan = self.repo.get_plan(event_id, plan_id)

            scenario_list = custom_scenarios or generate_scenarios_from_contract(contract, venue, guests)
            total = len(scenario_list) * (2 if compare_conventional else 1)
            done = 0

            def tick(res: ScenarioResult) -> None:
                nonlocal done
                done += 1
                self._update_job(
                    job_id,
                    JobState.RUNNING,
                    f"Simulated {res.scenarioName} ({res.verificationStatus.value})",
                    min(95, int(100 * done / max(1, total))),
                    done,
                    total,
                )

            aasan_results = evaluate_plan_against_scenarios(
                plan=plan,
                scenarios=scenario_list,
                guests=guests,
                venue=venue,
                constraints=constraints,
                relocation_budget=contract.maxExistingGuestRelocation,
                solver_time_limit_seconds=3.5,
                max_workers=6,
                input_version=ev.inputVersion,
                on_scenario_done=tick,
            )
            summary = score_candidate_results(aasan_results)
            plan.resilienceScore = summary.resilienceScore
            plan.worstCaseRelocation = summary.worstCaseRelocation
            plan.meanRelocation = summary.meanRelocation
            plan.verifiedCount = summary.verifiedCount
            plan.failedCount = summary.failedCount
            plan.unverifiedCount = summary.unverifiedCount
            plan.totalScenarios = summary.totalScenarios
            self.repo.save_plan(event_id, plan, scenario_results=aasan_results)

            cert = build_resilience_certificate(
                event=ev,
                plan=plan,
                contract=contract,
                guests=guests,
                venue=venue,
                scenario_results=aasan_results,
            )
            self.repo.save_certificate(event_id, cert)

            if compare_conventional:
                conv_plan: Optional[SeatingPlan] = None
                if ev.conventionalPlanId:
                    try:
                        conv_plan = self.repo.get_plan(event_id, ev.conventionalPlanId)
                    except NotFoundError:
                        conv_plan = None
                if conv_plan is None or conv_plan.inputVersion != ev.inputVersion:
                    conv_plan = solve_with_strategy(
                        event_id=event_id,
                        guests=guests,
                        venue=venue,
                        constraints=constraints,
                        strategy=ReserveStrategy.COMFORT_FIRST,
                        time_limit_seconds=5.0,
                        input_version=ev.inputVersion,
                        plan_version=ev.version,
                    )
                    self.repo.save_plan(event_id, conv_plan)
                    ev.conventionalPlanId = conv_plan.planId
                    self.repo.update_event(ev)

                conv_results = evaluate_plan_against_scenarios(
                    plan=conv_plan,
                    scenarios=scenario_list,
                    guests=guests,
                    venue=venue,
                    constraints=constraints,
                    relocation_budget=contract.maxExistingGuestRelocation,
                    solver_time_limit_seconds=3.5,
                    max_workers=6,
                    input_version=ev.inputVersion,
                    on_scenario_done=tick,
                )
                self.repo.save_plan(event_id, conv_plan, scenario_results=conv_results)
                comp = build_comparison_result(
                    event_id=event_id,
                    conventional_plan=conv_plan,
                    conventional_results=conv_results,
                    aasan_plan=plan,
                    aasan_results=aasan_results,
                    guests=guests,
                    venue=venue,
                )
                self.repo.save_comparison(event_id, comp)

            self._update_job(
                job_id,
                JobState.COMPLETED,
                f"Verified {summary.verifiedCount}/{summary.totalScenarios} scenarios (R={summary.resilienceScore}%)",
                100,
                total,
                total,
                result_id=cert.certificateId,
                details={"certificateId": cert.certificateId, "planId": plan.planId},
            )
        except Exception as exc:
            self._update_job(job_id, JobState.FAILED, "Simulation failed", 100, 0, 1, error=str(exc))

    # ---- Plan Publishing (Independent Verification + Optimistic Locking) ----

    def publish_plan(self, event_id: str, plan_id: str, expected_version: int | None = None) -> tuple[Event, SeatingPlan]:
        ev = self.repo.get_event(event_id)
        plan = self.repo.get_plan(event_id, plan_id)
        guests = self.repo.get_guests(event_id)
        venue = self.repo.get_venue(event_id)
        constraints = self.repo.get_constraints(event_id)

        if plan.solverStatus not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            raise ValueError(f"Cannot publish plan with solverStatus={plan.solverStatus.value}.")

        # Re-run independent validation right before publication (Section 18)
        validator = IndependentPlanValidator()
        report = validator.validate(
            assignments=plan.assignments,
            seat_allocations=plan.seatAllocations,
            guests=guests,
            venue=venue,
            constraints=constraints,
            expected_input_version=ev.inputVersion,
            plan_input_version=plan.inputVersion,
        )
        if not report.passed:
            raise ValueError(f"Independent validator blocked publication: {'; '.join(report.errors)}")

        version_to_check = expected_version if expected_version is not None else ev.version
        return self.repo.publish_plan_atomic(event_id, plan_id, expected_version=version_to_check)

    # ---- Live Wedding Control: Recovery Preview & Commit ----

    def preview_recovery(
        self,
        event_id: str,
        scenario: DisruptionScenario,
    ) -> dict[str, Any]:
        ev = self.repo.get_event(event_id)
        if not ev.activePlanId:
            raise NotFoundError("No active seating plan to recover from.")
        plan = self.repo.get_plan(event_id, ev.activePlanId)
        guests = self.repo.get_guests(event_id)
        venue = self.repo.get_venue(event_id)
        constraints = self.repo.get_constraints(event_id)

        disrupted_guests, disrupted_venue, disrupted_constraints = apply_scenario_to_state(
            scenario=scenario,
            guests=guests,
            venue=venue,
            constraints=constraints,
            baseline_assignments=plan.assignments,
        )

        outcome = solve_minimum_disruption_recovery(
            baseline_assignments=plan.assignments,
            guests=disrupted_guests,
            venue=disrupted_venue,
            constraints=disrupted_constraints,
            time_limit_seconds=5.0,
            num_workers=2,
        )

        seat_allocations = {}
        table_reserve = {}
        validation_report = None
        if outcome.solver_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            seat_allocations, table_reserve = allocate_seats_deterministically(
                outcome.assignments, disrupted_guests, disrupted_venue
            )
            locked_baseline = {
                g.guestId: plan.assignments[g.guestId]
                for g in disrupted_guests
                if g.locked and g.guestId in plan.assignments
            }
            validation_report = IndependentPlanValidator().validate(
                assignments=outcome.assignments,
                seat_allocations=seat_allocations,
                guests=disrupted_guests,
                venue=disrupted_venue,
                constraints=disrupted_constraints,
                expected_input_version=ev.inputVersion,
                plan_input_version=ev.inputVersion,
                locked_baseline=locked_baseline,
            )

        return {
            "eventVersion": ev.version,
            "basePlanId": plan.planId,
            "scenario": scenario.model_dump(),
            "solverStatus": outcome.solver_status.value,
            "movedGuests": outcome.moved_guests,
            "newGuestsAccommodated": outcome.new_guests_accommodated,
            "lockedGuestsMoved": outcome.locked_guests_moved,
            "relocations": [r.model_dump() for r in outcome.relocations],
            "newAssignments": outcome.assignments,
            "executionTimeMs": outcome.execution_time_ms,
            "validationPassed": validation_report.passed if validation_report else False,
            "validationErrors": validation_report.errors if validation_report else [],
            "failureReason": outcome.failure_reason,
            "overflowSuggestion": outcome.overflow_suggestion,
        }

    def commit_recovery(
        self,
        event_id: str,
        scenario: DisruptionScenario,
        expected_version: int,
    ) -> dict[str, Any]:
        ev = self.repo.get_event(event_id)
        if ev.version != expected_version:
            raise ConflictError(
                f"Optimistic lock conflict: expected version {expected_version}, current version is {ev.version}. Refresh and re-preview recovery."
            )
        if not ev.activePlanId:
            raise NotFoundError("No active seating plan to commit recovery onto.")

        plan = self.repo.get_plan(event_id, ev.activePlanId)
        guests = self.repo.get_guests(event_id)
        venue = self.repo.get_venue(event_id)
        constraints = self.repo.get_constraints(event_id)

        disrupted_guests, disrupted_venue, disrupted_constraints = apply_scenario_to_state(
            scenario=scenario,
            guests=guests,
            venue=venue,
            constraints=constraints,
            baseline_assignments=plan.assignments,
        )
        outcome = solve_minimum_disruption_recovery(
            baseline_assignments=plan.assignments,
            guests=disrupted_guests,
            venue=disrupted_venue,
            constraints=disrupted_constraints,
            time_limit_seconds=5.0,
            num_workers=2,
        )
        if outcome.solver_status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            raise ValueError(outcome.failure_reason or "Recovery is infeasible and cannot be committed.")

        seat_allocations, table_reserve = allocate_seats_deterministically(
            outcome.assignments, disrupted_guests, disrupted_venue
        )
        new_input_version = ev.inputVersion + 1
        validator = IndependentPlanValidator()
        locked_baseline = {
            g.guestId: plan.assignments[g.guestId]
            for g in disrupted_guests
            if g.locked and g.guestId in plan.assignments
        }
        report = validator.validate(
            assignments=outcome.assignments,
            seat_allocations=seat_allocations,
            guests=disrupted_guests,
            venue=disrupted_venue,
            constraints=disrupted_constraints,
            expected_input_version=new_input_version,
            plan_input_version=new_input_version,
            locked_baseline=locked_baseline,
        )
        if not report.passed:
            raise ValueError(f"Recovery failed independent validation: {'; '.join(report.errors)}")

        # Persist mutated guests, venue, constraints without breaking expected_version check
        self.repo.save_guests(event_id, disrupted_guests, bump_input_version=False)
        self.repo.save_venue(event_id, disrupted_venue, bump_input_version=False)
        self.repo.save_constraints(event_id, disrupted_constraints, bump_input_version=False)

        # Bump inputVersion on event before publishing
        ev_latest = self.repo.get_event(event_id)
        if ev_latest.version != expected_version:
            raise ConflictError("Concurrent update detected during recovery commit.")

        recovered_plan = SeatingPlan(
            planId=f"PLAN-REC-{uuid.uuid4().hex[:6].upper()}",
            eventId=event_id,
            version=ev_latest.version + 1,
            inputVersion=new_input_version,
            algorithm="RAPID_RECOVERY",
            strategyName=f"Incremental Recovery ({scenario.name})",
            solverStatus=outcome.solver_status,
            preferenceCost=plan.preferenceCost,
            assignments=outcome.assignments,
            seatAllocations=seat_allocations,
            tableReserve=table_reserve,
            validationStatus=ValidationStatus.PASSED,
            validationReport=report,
            runtimeMs=outcome.execution_time_ms,
        )
        self.repo.save_plan(event_id, recovered_plan)

        # Atomically publish recovered plan with expected_version guard
        bundle = self.repo._load_bundle(event_id)
        bundle["event"]["inputVersion"] = new_input_version
        self.repo._save_bundle(event_id, bundle)

        published_ev, published_plan = self.repo.publish_plan_atomic(
            event_id=event_id,
            plan_id=recovered_plan.planId,
            expected_version=expected_version,
            actor="live-recovery-commit",
        )
        return {
            "event": published_ev.model_dump(),
            "plan": published_plan.model_dump(),
            "movedGuests": outcome.moved_guests,
            "relocations": [r.model_dump() for r in outcome.relocations],
        }

    def _update_job(
        self,
        job_id: str,
        state: JobState,
        stage: str,
        progress: int,
        completed: int,
        total: int,
        result_id: Optional[str] = None,
        error: Optional[str] = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        job = self.repo.get_job(job_id)
        job.state = state
        job.stage = stage
        job.progress = progress
        job.completedSteps = completed
        job.totalSteps = total
        if result_id:
            job.resultId = result_id
        if error:
            job.error = error
        if details:
            job.details.update(details)
        job.updatedAt = datetime.now(timezone.utc).isoformat()
        self.repo.save_job(job)
