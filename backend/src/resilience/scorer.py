"""Resilience scoring engine (RAPID Phase 5, Section 7)."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain import ScenarioResult, VerificationStatus


@dataclass
class ScoreSummary:
    totalScenarios: int
    verifiedCount: int
    failedCount: int
    unverifiedCount: int
    resilienceScore: float
    worstCaseRelocation: int
    meanRelocation: float
    mandatoryViolations: int


def score_candidate_results(results: list[ScenarioResult]) -> ScoreSummary:
    """
    Compute R(x) = 100 * (verified feasible scenarios with M <= K) / (total specified scenarios),
    plus worst-case and mean relocation across verified scenarios.
    """
    total = len(results)
    if total == 0:
        return ScoreSummary(
            totalScenarios=0,
            verifiedCount=0,
            failedCount=0,
            unverifiedCount=0,
            resilienceScore=0.0,
            worstCaseRelocation=0,
            meanRelocation=0.0,
            mandatoryViolations=0,
        )

    verified = [r for r in results if r.verificationStatus == VerificationStatus.VERIFIED]
    failed = [r for r in results if r.verificationStatus == VerificationStatus.FAILED]
    unverified = [r for r in results if r.verificationStatus == VerificationStatus.UNVERIFIED]

    score = round(100.0 * len(verified) / total, 2)
    verified_moves = [r.movedGuests for r in verified if r.movedGuests is not None]
    worst_case = max(verified_moves) if verified_moves else 0
    mean_moves = round(sum(verified_moves) / len(verified_moves), 2) if verified_moves else 0.0
    violations = sum(r.hardConstraintViolations for r in verified)

    return ScoreSummary(
        totalScenarios=total,
        verifiedCount=len(verified),
        failedCount=len(failed),
        unverifiedCount=len(unverified),
        resilienceScore=score,
        worstCaseRelocation=worst_case,
        meanRelocation=mean_moves,
        mandatoryViolations=violations,
    )
