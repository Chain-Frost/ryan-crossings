"""Adapt authoritative culvert-solver roadway results into floodway workflow state."""

from culvert_solver import HydraulicResultStatus

from ...classes.culvert.results import ScenarioResult
from ...classes.floodway import FloodwayScenarioHydraulics, RoadwaySegmentHydraulicState, RoadwaySegmentState


def require_resolved_hydraulics(result: ScenarioResult) -> None:
    """Reject unresolved solutions before a floodway threshold or envelope check.

    Parameters
    ----------
    result : ScenarioResult
        Crossing scenario with the authoritative solver status. The
        caller remains responsible for evaluating any solver warnings.

    Raises
    ------
    RuntimeError
        If the solver reports ``UNRESOLVED``. The diagnostic includes
        the crossing, scenario, discharge in m³/s and warning codes.
    """
    if result.hydraulic_result.status is HydraulicResultStatus.UNRESOLVED:
        msg = (
            f"Unresolved floodway hydraulics for {result.crossing_name!r}, {result.scenario_name!r} "
            f"at Q={result.hydraulic_result.total_discharge!r} m³/s (warnings={result.warning_codes!r})."
        )
        raise RuntimeError(msg)


def build_floodway_scenario_hydraulics(result: ScenarioResult) -> FloodwayScenarioHydraulics:
    """Build a floodway-facing hydraulic snapshot from one solved scenario.

    Parameters
    ----------
    result : ScenarioResult
        Culvert-solver result with scenario metadata. Elevations are in
        metres on the solver's vertical datum and discharges are in m³/s.

    Returns
    -------
    FloodwayScenarioHydraulics
        Scenario metadata and solver headwater, tailwater, total discharge
        and roadway discharge. Roadway interval states retain solver order,
        station and lengths in metres, and unit discharge in m²/s. A
        scenario without a roadway result has an empty interval tuple.

    Raises
    ------
    RuntimeError
        If the solver reports an unresolved scenario.

    Notes
    -----
    Unit discharge and physical and effective lengths are copied from
    the solver results. Physical interval length describes crest geometry,
    whereas effective length contributes to the solver's flow integration.
    """
    require_resolved_hydraulics(result)
    roadway_result = result.hydraulic_result.roadway_result
    if roadway_result is None:
        segments: tuple[RoadwaySegmentHydraulicState, ...] = ()
    else:
        segments = tuple(
            RoadwaySegmentHydraulicState(
                source_interval_index=segment.source_interval_index,
                interval_start_station=segment.interval_start_station,
                interval_end_station=segment.interval_end_station,
                integration_station=segment.integration_station,
                physical_interval_length=segment.physical_interval_length,
                effective_length=segment.effective_length,
                crest_elevation=segment.crest_elevation,
                upstream_head=segment.upstream_head,
                downstream_head=segment.downstream_head,
                discharge=segment.discharge,
                unit_discharge=segment.unit_discharge,
                flow_state=RoadwaySegmentState(segment.flow_state.value),
                submergence_ratio=segment.submergence_ratio,
                submergence_factor=segment.submergence_factor,
            )
            for segment in roadway_result.segment_results
        )

    return FloodwayScenarioHydraulics(
        scenario_name=result.scenario_name,
        aep_percent=result.aep_percent,
        headwater_elevation=result.hydraulic_result.headwater_elevation,
        tailwater_elevation=result.hydraulic_result.tailwater_elevation,
        roadway_discharge=result.hydraulic_result.roadway_discharge,
        segments=segments,
        total_discharge=result.hydraulic_result.total_discharge,
        source=result.source,
        notes=result.notes,
    )
