"""Typed event-envelope results for floodway design assessment."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from .models import FloodwayApplicabilityStatus, FloodwayZone, RoadwaySegmentState
from .results import FloodwayZoneDemand, GoverningFloodwayDemand


class FloodwayEnvelopeMetric(StrEnum):
    """Independent hydraulic-demand metrics retained by the event envelope."""

    UNIT_DISCHARGE = "unit_discharge"
    VELOCITY = "velocity"
    DYNAMIC_PRESSURE = "dynamic_pressure"
    MOMENTUM_FLUX = "momentum_flux"


@dataclass(frozen=True, slots=True)
class FloodwayEnvelopeGovernor:
    """One governing event/state for one zone and one independent demand metric."""

    zone: FloodwayZone
    metric: FloodwayEnvelopeMetric
    scenario_name: str
    aep_percent: float | None
    demand: FloodwayZoneDemand
    source_interval_index: int = 0
    integration_station: float = 0.0
    total_discharge: float | None = None
    roadway_discharge: float | None = None
    headwater_elevation: float | None = None
    tailwater_elevation: float | None = None
    flow_state: RoadwaySegmentState | None = None
    assessment_applicability: FloodwayApplicabilityStatus | None = None
    assessment_message: str = ""

    def __post_init__(self) -> None:
        """Validate and normalize governor identity and station provenance."""
        name = self.scenario_name.strip()
        if not name:
            msg = "scenario_name must be nonempty text."
            raise ValueError(msg)
        if self.demand.zone is not self.zone:
            msg = "Governor zone must match demand.zone."
            raise ValueError(msg)
        if self.source_interval_index < 0:
            msg = "source_interval_index must be non-negative."
            raise ValueError(msg)
        station = float(self.integration_station)
        if not isfinite(station):
            msg = "integration_station must be finite."
            raise ValueError(msg)
        object.__setattr__(self, "scenario_name", name)
        object.__setattr__(self, "integration_station", station)
        if self.assessment_applicability is None:
            object.__setattr__(self, "assessment_applicability", self.demand.applicability)
        object.__setattr__(self, "assessment_message", self.assessment_message.strip())


@dataclass(frozen=True, slots=True)
class FloodwayEventEnvelope:
    """All supplied demand states plus independent governing results by zone/metric.

    The envelope deliberately retains unit discharge, velocity, dynamic pressure
    and momentum flux as separate limit-state demand measures. It does not collapse them into
    a generic floodway force.
    """

    candidates: tuple[GoverningFloodwayDemand, ...]
    governors: tuple[FloodwayEnvelopeGovernor, ...]

    def __post_init__(self) -> None:
        """Store ordered tuples and validate the uniqueness of governor keys."""
        object.__setattr__(self, "candidates", tuple(self.candidates))
        object.__setattr__(self, "governors", tuple(self.governors))
        keys = [(item.zone, item.metric) for item in self.governors]
        if len(keys) != len(set(keys)):
            msg = "Only one governor may be retained for each zone/metric pair."
            raise ValueError(msg)

    def governor(
        self,
        zone: FloodwayZone,
        metric: FloodwayEnvelopeMetric,
    ) -> FloodwayEnvelopeGovernor | None:
        """Find the selected state for one floodway zone and demand metric.

        Parameters
        ----------
        zone : FloodwayZone
            Local floodway zone to look up.
        metric : FloodwayEnvelopeMetric
            Unit discharge (m²/s), velocity (m/s), dynamic pressure (Pa)
            or momentum flux per width (N/m).

        Returns
        -------
        FloodwayEnvelopeGovernor or None
            The state that governs the requested pair and its original
            event, spatial, hydraulic and applicability evidence. Returns
            None if the pair has no governor.
        """
        return next(
            (item for item in self.governors if item.zone is zone and item.metric is metric),
            None,
        )
