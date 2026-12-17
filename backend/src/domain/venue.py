"""Venue, table, warm zone, and accessibility domain models."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class WarmZone(BaseModel):
    """Organizer-defined heated zone in the venue."""

    zoneId: str
    name: str
    heaterIds: list[str] = Field(default_factory=list)
    active: bool = Field(default=True)
    x: float = 0.0
    y: float = 0.0
    width: float = 200.0
    height: float = 200.0


class Heater(BaseModel):
    """Patio/hall heater providing warm zone coverage."""

    heaterId: str
    label: str
    warmZoneId: str
    positionX: float
    positionY: float
    radius: float = 130.0
    active: bool = True


class Entrance(BaseModel):
    """Venue entrance creating potential winter draught exposure."""

    entranceId: str
    label: str
    positionX: float
    positionY: float
    width: float = 80.0
    height: float = 24.0
    draughtRadius: float = 160.0


class Stage(BaseModel):
    """Mandap / main stage position."""

    label: str = "Main Stage"
    positionX: float = 550.0
    positionY: float = 65.0
    width: float = 300.0
    height: float = 80.0


class Walkway(BaseModel):
    """Venue-defined accessible walkway."""

    walkwayId: str
    label: str
    points: list[float] = Field(default_factory=list)
    width: float = 40.0


class VenueTable(BaseModel):
    """Represents a banquet table with effective positions and zone attributes."""

    tableId: str = Field(..., min_length=1)
    label: Optional[str] = None
    capacity: int = Field(..., ge=1)
    accessiblePositions: int = Field(default=0, ge=0)
    warmZoneId: Optional[str] = None
    nearDraught: bool = Field(default=False)
    stageDistance: float = Field(default=10.0, ge=0.0)
    positionX: float = Field(default=100.0)
    positionY: float = Field(default=100.0)
    radius: float = Field(default=44.0, ge=15.0)
    available: bool = Field(default=True)
    accessibleSeatIndices: list[int] = Field(default_factory=list)

    def model_post_init(self, __context: object) -> None:
        if self.label is None:
            self.label = self.tableId
        if not self.accessibleSeatIndices and self.accessiblePositions > 0:
            count = min(self.accessiblePositions, self.capacity)
            self.accessibleSeatIndices = list(range(count))


class VenueConfig(BaseModel):
    """Complete venue layout and attribute configuration."""

    venueId: str = "VENUE-DEFAULT"
    name: str = "Grand Winter Lawn & Banquet"
    width: float = 1200.0
    height: float = 820.0
    stage: Stage = Field(default_factory=Stage)
    tables: list[VenueTable] = Field(default_factory=list)
    warmZones: list[WarmZone] = Field(default_factory=list)
    heaters: list[Heater] = Field(default_factory=list)
    entrances: list[Entrance] = Field(default_factory=list)
    walkways: list[Walkway] = Field(default_factory=list)

    def active_warm_zones(self) -> set[str]:
        """Return zoneIds of currently active warm zones."""
        if not self.warmZones and not self.heaters:
            return {t.warmZoneId for t in self.tables if t.warmZoneId}
        active_zones = {z.zoneId for z in self.warmZones if z.active}
        if self.heaters:
            zones_with_active_heaters = {h.warmZoneId for h in self.heaters if h.active}
            if active_zones:
                return active_zones & zones_with_active_heaters
            return zones_with_active_heaters
        return active_zones
