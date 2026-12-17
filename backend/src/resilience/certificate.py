"""Resilience Certificate generator and staleness verifier (Section 8, F20)."""

from __future__ import annotations

import uuid

from ..domain import (
    CertificateStatus,
    Event,
    Guest,
    ResilienceCertificate,
    ResilienceContract,
    RsvpStatus,
    ScenarioResult,
    SeatingPlan,
    VenueConfig,
)
from .scorer import score_candidate_results


def build_resilience_certificate(
    event: Event,
    plan: SeatingPlan,
    contract: ResilienceContract,
    guests: list[Guest],
    venue: VenueConfig,
    scenario_results: list[ScenarioResult],
    solver_settings: dict[str, object] | None = None,
) -> ResilienceCertificate:
    """Create a verifiable Resilience Certificate bound to plan version and input configuration."""
    summary = score_candidate_results(scenario_results)
    confirmed_count = sum(1 for g in guests if g.rsvpStatus == RsvpStatus.CONFIRMED)
    available_capacity = sum(t.capacity for t in venue.tables if t.available)
    reserve_capacity = max(0, available_capacity - confirmed_count)

    locked_modified = sum(r.lockedGuestsMoved for r in scenario_results)
    outdated = event.inputVersion != plan.inputVersion

    if outdated:
        status = CertificateStatus.OUTDATED
    elif summary.totalScenarios == 0 or summary.verifiedCount == 0:
        status = CertificateStatus.FAILED
    elif summary.verifiedCount == summary.totalScenarios and summary.mandatoryViolations == 0:
        status = CertificateStatus.FULLY_SATISFIED
    else:
        status = CertificateStatus.PARTIALLY_SATISFIED

    return ResilienceCertificate(
        certificateId=f"CERT-{uuid.uuid4().hex[:8].upper()}",
        eventId=event.eventId,
        eventName=event.eventName,
        planId=plan.planId,
        planVersion=plan.version,
        inputVersion=plan.inputVersion,
        currentInputVersion=event.inputVersion,
        confirmedGuests=confirmed_count,
        availableCapacity=available_capacity,
        strategicReserveCapacity=reserve_capacity,
        contractId=contract.contractId,
        contractSummary={
            "maxUnexpectedFamilySize": contract.maxUnexpectedFamilySize,
            "additionalWheelchairPositions": contract.additionalWheelchairPositions,
            "heatedZoneFailuresTolerated": contract.heatedZoneFailuresTolerated,
            "tableFailuresTolerated": contract.tableFailuresTolerated,
            "maxExistingGuestRelocation": contract.maxExistingGuestRelocation,
            "combinedDisruptionsEnabled": contract.combinedDisruptionsEnabled,
        },
        solverSettings=solver_settings
        or {
            "engine": "Google OR-Tools CP-SAT",
            "algorithm": plan.algorithm,
            "strategy": plan.strategyName,
            "relocationBudgetK": contract.maxExistingGuestRelocation,
        },
        totalScenarios=summary.totalScenarios,
        verifiedScenarios=summary.verifiedCount,
        failedScenarios=summary.failedCount,
        unverifiedScenarios=summary.unverifiedCount,
        resilienceScore=summary.resilienceScore,
        worstCaseRelocation=summary.worstCaseRelocation,
        meanRelocation=summary.meanRelocation,
        mandatoryViolations=summary.mandatoryViolations,
        lockedAssignmentsModified=locked_modified,
        status=status,
        outdated=outdated,
        scenarioResults=scenario_results,
    )
