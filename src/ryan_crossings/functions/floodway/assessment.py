"""Compose sourced hydraulic primitives into floodway design-assessment results."""

from collections.abc import Sequence

from ...classes.floodway import (
    FloodwayApplicabilityStatus,
    FloodwayAssessmentLayer,
    FloodwayZone,
    FloodwayZoneDemand,
    GoverningFloodwayDemand,
    MrwaSubmergedPavementVelocityResult,
    MrwaSurfaceVelocityResult,
)
from .hydraulics import (
    dynamic_pressure,
    froude_number_rectangular,
    governing_velocity,
    momentum_flux_per_width,
    mrwa_figure_4_6_k,
    mrwa_maximum_attainable_velocity,
    mrwa_specific_energy,
    mrwa_steady_state_velocity,
    velocity_head,
)


def calculate_mrwa_surface_velocity(
    *,
    zone: FloodwayZone,
    unit_discharge: float,
    slope: float,
    roughness: float,
    total_head: float | None = None,
    coefficient_k: float | None = None,
    delta_p: float | None = None,
) -> MrwaSurfaceVelocityResult:
    """Evaluate MRWA surface velocity for one local floodway state.

    Parameters
    ----------
    zone : FloodwayZone
        Floodway surface zone to associate with the state.
    unit_discharge : float
        Non-negative discharge per unit width in m²/s.
    slope : float
        Non-negative local slope in m/m, positive for positive flow.
    roughness : float
        Positive Manning roughness n for the SI equation.
    total_head : float or None, optional
        Upstream head in metres. Required for the attainable velocity.
    coefficient_k : float or None, optional
        Explicit Figure 4.6 coefficient in m**0.5/s.
    delta_p : float or None, optional
        Crest-to-assessment-point drop in metres. With positive head,
        reconstructs K from delta_p/total_head in [0, 1.8].

    Returns
    -------
    MrwaSurfaceVelocityResult
        Steady-state and adopted velocities in m/s, steady-state specific energy
        in metres, optional attainable velocity and method applicability.

    Raises
    ------
    ValueError
        If both K and drop are supplied, required head is absent, or inputs
        violate the hydraulic method's domain.

    Notes
    -----
    When energy-limit inputs are available, the lower of the two velocities
    is adopted with legacy-reproduction status. Otherwise the steady-state
    value is returned with source-data-required status.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Equations 4, 6 and 7.
    """
    if coefficient_k is not None and delta_p is not None:
        msg = "Supply either coefficient_k or delta_p, not both."
        raise ValueError(msg)
    if total_head is None and (coefficient_k is not None or delta_p is not None):
        msg = "total_head is required when coefficient_k or delta_p is supplied."
        raise ValueError(msg)

    steady = mrwa_steady_state_velocity(unit_discharge, slope, roughness)
    if unit_discharge > 0.0 and steady <= 0.0:
        msg = (
            "MRWA Equation 4 surface velocity is zero for positive unit discharge at zero slope; "
            "the surface-velocity method is not applicable to this state."
        )
        raise ValueError(msg)
    energy = mrwa_specific_energy(unit_discharge, steady)

    resolved_k = coefficient_k
    if total_head is not None and resolved_k is None and delta_p is not None:
        if total_head <= 0.0:
            msg = "total_head must be positive when delta_p is used to reconstruct Figure 4.6 K."
            raise ValueError(msg)
        resolved_k = mrwa_figure_4_6_k(delta_p / total_head)

    if total_head is None or resolved_k is None:
        maximum = None
        adopted = steady
        applicability = FloodwayApplicabilityStatus.SOURCE_DATA_REQUIRED
    else:
        maximum = mrwa_maximum_attainable_velocity(total_head, resolved_k)
        adopted = governing_velocity(steady, maximum)
        applicability = FloodwayApplicabilityStatus.LEGACY_REPRODUCTION

    return MrwaSurfaceVelocityResult(
        zone=zone,
        unit_discharge=unit_discharge,
        slope=slope,
        roughness=roughness,
        steady_state_velocity=steady,
        specific_energy=energy,
        maximum_attainable_velocity=maximum,
        adopted_velocity=adopted,
        coefficient_k=resolved_k,
        total_head=total_head,
        applicability=applicability,
    )


def calculate_mrwa_submerged_pavement_velocity(
    *,
    unit_discharge: float,
    downstream_depth: float,
    applicability: FloodwayApplicabilityStatus = FloodwayApplicabilityStatus.LEGACY_REPRODUCTION,
) -> MrwaSubmergedPavementVelocityResult:
    """Estimate submerged pavement velocity as q / D.

    Parameters
    ----------
    unit_discharge : float
        Non-negative discharge per unit width in m²/s.
    downstream_depth : float
        Positive downstream depth D above the crest in metres.
    applicability : FloodwayApplicabilityStatus, optional
        Method status supplied by the caller. Defaults to legacy reproduction.

    Returns
    -------
    MrwaSubmergedPavementVelocityResult
        Estimated velocity in m/s with discharge, depth and applicability.

    Raises
    ------
    ValueError
        If the depth is nonpositive or the result violates its input constraints.

    Notes
    -----
    Use this legacy MRWA approximation for a supported submerged state.
    Callers can downgrade applicability near the 0.76 to 0.80 D/H interval.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.

    Examples
    --------
    >>> calculate_mrwa_submerged_pavement_velocity(unit_discharge=2, downstream_depth=1).velocity
    2.0
    """
    if downstream_depth <= 0.0:
        msg = "downstream_depth must be strictly positive for the MRWA submerged-pavement approximation."
        raise ValueError(msg)
    velocity = unit_discharge / downstream_depth
    return MrwaSubmergedPavementVelocityResult(
        unit_discharge=unit_discharge,
        downstream_depth=downstream_depth,
        velocity=velocity,
        applicability=applicability,
    )


def build_submerged_pavement_demand(
    velocity_result: MrwaSubmergedPavementVelocityResult,
) -> FloodwayZoneDemand:
    """Derive pavement demands for the submerged approximation.

    Parameters
    ----------
    velocity_result : MrwaSubmergedPavementVelocityResult
        Submerged pavement velocity (m/s), discharge (m²/s) and depth (m).

    Returns
    -------
    FloodwayZoneDemand
        Pavement demand with dynamic pressure (Pa), momentum flux per width
        (N/m), velocity head (m) and rectangular Froude number.

    Notes
    -----
    Uses the input method's applicability, assessment layer and source.
    """
    return FloodwayZoneDemand(
        zone=FloodwayZone.PAVEMENT,
        unit_discharge=velocity_result.unit_discharge,
        velocity=velocity_result.velocity,
        dynamic_pressure_pa=dynamic_pressure(velocity_result.velocity),
        momentum_flux_per_width_npm=momentum_flux_per_width(
            velocity_result.unit_discharge,
            velocity_result.velocity,
        ),
        velocity_head_m=velocity_head(velocity_result.velocity),
        depth_m=velocity_result.downstream_depth,
        froude_number=froude_number_rectangular(
            velocity_result.velocity,
            velocity_result.downstream_depth,
        ),
        applicability=velocity_result.applicability,
        layer=velocity_result.layer,
        source_id=velocity_result.source_id,
    )


def build_zone_demand(
    velocity_result: MrwaSurfaceVelocityResult,
) -> FloodwayZoneDemand:
    """Derive floodway zone demands at the adopted surface velocity.

    Parameters
    ----------
    velocity_result : MrwaSurfaceVelocityResult
        MRWA surface velocity, energy and applicability for one zone.

    Returns
    -------
    FloodwayZoneDemand
        Demand with pressure (Pa), momentum flux per width (N/m), velocity
        head (m), depth (m) and dimensionless rectangular Froude number.

    Notes
    -----
    Depth is q/V where velocity is positive. Froude number requires
    positive depth. Specific energy retains the steady-state value.
    Legacy reproduction is assigned to the MRWA compliance layer, and
    other states use the diagnostic layer.
    """
    velocity = velocity_result.adopted_velocity
    depth = velocity_result.unit_discharge / velocity if velocity > 0.0 else None
    return FloodwayZoneDemand(
        zone=velocity_result.zone,
        unit_discharge=velocity_result.unit_discharge,
        velocity=velocity,
        dynamic_pressure_pa=dynamic_pressure(velocity),
        momentum_flux_per_width_npm=momentum_flux_per_width(velocity_result.unit_discharge, velocity),
        specific_energy_m=velocity_result.specific_energy,
        velocity_head_m=velocity_head(velocity),
        depth_m=depth,
        froude_number=None if depth is None or depth <= 0.0 else froude_number_rectangular(velocity, depth),
        applicability=velocity_result.applicability,
        layer=(
            FloodwayAssessmentLayer.MRWA_COMPLIANCE
            if velocity_result.applicability is FloodwayApplicabilityStatus.LEGACY_REPRODUCTION
            else FloodwayAssessmentLayer.DIAGNOSTIC
        ),
        source_id=velocity_result.source_id,
    )


def select_governing_unit_discharge(candidates: Sequence[GoverningFloodwayDemand]) -> GoverningFloodwayDemand:
    """Select the candidate with the highest unit discharge demand.

    Parameters
    ----------
    candidates : sequence of GoverningFloodwayDemand
        Demands with their scenario and zone context.

    Returns
    -------
    GoverningFloodwayDemand
        Candidate with the largest unit discharge (m²/s). The earliest
        candidate in input order is returned on a tie.

    Raises
    ------
    ValueError
        If the candidate sequence is empty.
    """
    if not candidates:
        msg = "candidates must contain at least one demand."
        raise ValueError(msg)
    return max(candidates, key=lambda candidate: candidate.demand.unit_discharge)


def select_governing_velocity(candidates: Sequence[GoverningFloodwayDemand]) -> GoverningFloodwayDemand:
    """Select the candidate with the highest velocity demand.

    Parameters
    ----------
    candidates : sequence of GoverningFloodwayDemand
        Demands with their scenario and zone context.

    Returns
    -------
    GoverningFloodwayDemand
        Candidate with the largest velocity (m/s). The earliest
        candidate in input order is returned on a tie.

    Raises
    ------
    ValueError
        If the candidate sequence is empty.
    """
    if not candidates:
        msg = "candidates must contain at least one demand."
        raise ValueError(msg)
    return max(candidates, key=lambda candidate: candidate.demand.velocity)


def select_governing_dynamic_pressure(candidates: Sequence[GoverningFloodwayDemand]) -> GoverningFloodwayDemand:
    """Select the candidate with the highest dynamic pressure demand.

    Parameters
    ----------
    candidates : sequence of GoverningFloodwayDemand
        Demands with their scenario and zone context.

    Returns
    -------
    GoverningFloodwayDemand
        Candidate with the largest dynamic pressure (Pa). The earliest
        candidate in input order is returned on a tie.

    Raises
    ------
    ValueError
        If the candidate sequence is empty.
    """
    if not candidates:
        msg = "candidates must contain at least one demand."
        raise ValueError(msg)
    return max(candidates, key=lambda candidate: candidate.demand.dynamic_pressure_pa)


def select_governing_momentum_flux(candidates: Sequence[GoverningFloodwayDemand]) -> GoverningFloodwayDemand:
    """Select the candidate with the highest momentum flux per unit width demand.

    Parameters
    ----------
    candidates : sequence of GoverningFloodwayDemand
        Demands with their scenario and zone context.

    Returns
    -------
    GoverningFloodwayDemand
        Candidate with the largest momentum flux per unit width (N/m). The earliest
        candidate in input order is returned on a tie.

    Raises
    ------
    ValueError
        If the candidate sequence is empty.
    """
    if not candidates:
        msg = "candidates must contain at least one demand."
        raise ValueError(msg)
    return max(candidates, key=lambda candidate: candidate.demand.momentum_flux_per_width_npm)
