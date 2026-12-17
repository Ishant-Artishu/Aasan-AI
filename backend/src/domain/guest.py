"""Guest domain models."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RsvpStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    PENDING = "PENDING"
    CANCELLED = "CANCELLED"


class WarmthPreference(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    NONE = "NONE"


class Guest(BaseModel):
    """Represents a wedding guest and their seating requirements."""

    guestId: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    familyId: str = Field(default="INDIVIDUAL")
    rsvpStatus: RsvpStatus = Field(default=RsvpStatus.CONFIRMED)
    accessibilityRequired: bool = Field(default=False)
    warmthPreference: WarmthPreference = Field(default=WarmthPreference.NONE)
    mandatoryThermal: bool = Field(default=False)
    isVip: bool = Field(default=False)
    isElder: bool = Field(default=False)
    caregiverId: Optional[str] = Field(default=None)
    mustSitWith: list[str] = Field(default_factory=list)
    mustNotSitWith: list[str] = Field(default_factory=list)
    preferredCompanions: list[str] = Field(default_factory=list)
    preferredTableId: Optional[str] = Field(default=None)
    assignedTableId: Optional[str] = Field(default=None)
    assignedSeatIndex: Optional[int] = Field(default=None)
    checkedIn: bool = Field(default=False)
    locked: bool = Field(default=False)
    notes: Optional[str] = Field(default=None)
