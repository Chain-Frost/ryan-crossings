"""Event-envelope selection for independent floodway hydraulic-demand measures."""

from collections import defaultdict
from collections.abc import Sequence

from ...classes.floodway.envelope import (
    FloodwayEnvelopeGovernor,
    FloodwayEnvelopeMetric,
    FloodwayEventEnvelope,
)
from ...classes.floodway.models import FloodwayZone
from ...classes.floodway.results import GoverningFloodwayDemand


def _metric_value(candidate: GoverningFloodwayDemand, metric: FloodwayEnvelopeMetric) -> float:
    demand = candidate.demand
    if metric is FloodwayEnvelopeMetric.UNIT_DISCHARGE:
        return demand.unit_discharge
    if metric is FloodwayEnvelopeMetric.VELOCITY:
        return demand.velocity
    if metric is FloodwayEnvelopeMetric.DYNAMIC_PRESSURE:
        return demand.dynamic_pressure_pa
    return demand.momentum_flux_per_width_npm


def build_floodway_event_envelope(
    candidates: Sequence[GoverningFloodwayDemand],
) -> FloodwayEventEnvelope:
    """Select governing demand states independently within each floodway zone.

    Parameters
    ----------
    candidates : sequence of GoverningFloodwayDemand
        Comparable local demand states from the events and roadway stations
        being assessed. Each supplies a zone, event identity and finite
        nonnegative metrics in m²/s (unit discharge), m/s (velocity),
        Pa (dynamic pressure) and N/m (momentum flux per unit width).
        Optional context includes AEP in percent, station and water levels
        in metres and discharges in m³/s.

    Returns
    -------
    FloodwayEventEnvelope
        All candidates, in input order, and one governor per represented
        zone and metric. Zones follow their first occurrence in the input,
        with governors within each zone ordered as unit discharge, velocity,
        dynamic pressure and momentum flux. Empty input returns an empty
        envelope.

    Notes
    -----
    Each metric uses the greatest supplied value, including zero. Exact
    ties use the first candidate in input order. The governor retains the
    complete demand and provenance of its selected state, including the
    source interval, station, AEP, flow state and applicability.
    The selection includes every supplied candidate regardless of
    applicability, so callers should review those statuses before design
    adoption. Different metrics can govern at different events or stations.
    This step ranks the supplied states without re-solving the hydraulics.

    Examples
    --------
    A lower-discharge event can supply the highest local velocity.

    >>> from ryan_crossings.classes.floodway.results import FloodwayZoneDemand
    >>> zone = FloodwayZone.PAVEMENT
    >>> deep = GoverningFloodwayDemand("Deep", 2.0, FloodwayZoneDemand(zone, 4.0, 2.0, 2000.0, 8000.0))
    >>> fast = GoverningFloodwayDemand("Fast", 5.0, FloodwayZoneDemand(zone, 3.0, 3.0, 4500.0, 9000.0))
    >>> envelope = build_floodway_event_envelope([deep, fast])
    >>> envelope.governor(zone, FloodwayEnvelopeMetric.UNIT_DISCHARGE).scenario_name
    'Deep'
    >>> envelope.governor(zone, FloodwayEnvelopeMetric.VELOCITY).scenario_name
    'Fast'
    """
    retained = tuple(candidates)
    grouped: dict[FloodwayZone, list[GoverningFloodwayDemand]] = defaultdict(list)
    for candidate in retained:
        grouped[candidate.demand.zone].append(candidate)

    governors: list[FloodwayEnvelopeGovernor] = []
    for zone, zone_candidates in grouped.items():
        for metric in FloodwayEnvelopeMetric:
            governing = max(
                zone_candidates,
                key=lambda candidate, metric=metric: _metric_value(candidate, metric),
            )
            governors.append(
                FloodwayEnvelopeGovernor(
                    zone=zone,
                    metric=metric,
                    scenario_name=governing.scenario_name,
                    aep_percent=governing.aep_percent,
                    demand=governing.demand,
                    source_interval_index=governing.source_interval_index,
                    integration_station=governing.integration_station,
                    total_discharge=governing.total_discharge,
                    roadway_discharge=governing.roadway_discharge,
                    headwater_elevation=governing.headwater_elevation,
                    tailwater_elevation=governing.tailwater_elevation,
                    flow_state=governing.flow_state,
                    assessment_applicability=governing.assessment_applicability,
                    assessment_message=governing.assessment_message,
                )
            )

    return FloodwayEventEnvelope(candidates=retained, governors=tuple(governors))
