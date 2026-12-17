"""Constraint domain models."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ConstraintType(str, Enum):
    SEPARATION = "SEPARATION"
    GROUPING = "GROUPING"
    CAREGIVER = "CAREGIVER"
    ACCESSIBILITY = "ACCESSIBILITY"
    THERMAL = "THERMAL"
    LOCKED = "LOCKED"
    PREFERENCE = "PREFERENCE"


class Constraint(BaseModel):
    """Explicit hard or soft seating constraint."""

    constraintId: str
    type: ConstraintType
    guestIds: list[str] = Field(default_factory=list)
    tableId: Optional[str] = None
    warmZoneRequired: Optional[bool] = None
    hard: bool = True
    weight: int = 20
    description: str = ""
    source: str = "MANUAL"
