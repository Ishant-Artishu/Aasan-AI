"""Disruption scenario and simulation result domain models."""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ScenarioType(str, Enum):
    UNEXPECTED_FAMILY = "UNEXPECTED_FAMILY"
    ADDITIONAL_WHEELCHAIR = "ADDITIONAL_WHEELCHAIR"
    HEATER_FAILURE = "HEATER_FAILURE"
    TABLE_UNAVAILABLE = "TABLE_UNAVAILABLE"
    FAMILY_CANCELLATION = "FAMILY_CANCELLATION"
    NEW_SEPARATION = "NEW_SEPARATION"
    COMBINED = "COMBINED"


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    UNVERIFIED = "UNVERIFIED"


class DisruptionScenario(BaseModel):
    """Explicit disruption scenario applied during resilience verification or recovery."""

    scenarioId: str
    type: ScenarioType
    name: str
    description: str = ""
    params: dict[str, Any] = Field(default_factory=dict)
    subScenarios: list["DisruptionScenario"] = Field(default_factory=list)


class RelocationDetail(BaseModel):
    """Tracks a single guest's table change during recovery."""

    guestId: str
    guestName: str
    familyId: str
    fromTableId: str
    toTableId: str


class ScenarioResult(BaseModel):
    """Outcome of running recovery optimization and independent validation for one scenario."""

    scenarioId: str
    scenarioName: str
    scenarioType: ScenarioType
    candidateId: str
    solverStatus: str
    verificationStatus: VerificationStatus
    movedGuests: Optional[int] = None
    newGuestsAccommodated: int = 0
    lockedGuestsMoved: int = 0
    hardConstraintViolations: int = 0
    executionTimeMs: int = 0
    withinBudget: bool = False
    relocations: list[RelocationDetail] = Field(default_factory=list)
    newAssignments: dict[str, str] = Field(default_factory=dict)
    failureReason: Optional[str] = None
    overflowSuggestion: Optional[str] = None


class ComparisonMetrics(BaseModel):
    """Aggregate metrics for one strategy in Two Identical Weddings."""

    planId: str
    strategyName: str
    initialPreferenceCost: int
    planningLatencyMs: int
    reserveCapacityTotal: int
    reserveUtilizationPct: float
    totalScenarios: int
    verifiedScenarios: int
    failedScenarios: int
    unverifiedScenarios: int
    recoverySuccessRate: float
    meanGuestRelocation: float
    worstCaseRelocation: int
    mandatoryViolations: int
    meanRecoveryLatencyMs: float


class ComparisonResult(BaseModel):
    """Side-by-side comparison of Conventional vs AASAN RAPID plan under identical disruptions."""

    eventId: str
    conventional: ComparisonMetrics
    aasan: ComparisonMetrics
    conventionalResults: list[ScenarioResult] = Field(default_factory=list)
    aasanResults: list[ScenarioResult] = Field(default_factory=list)
    hypothesisSupported: bool
    summary: str
