"""FHWA HEC-23 Volume II DG5 overtopping-riprap calculations in SI units."""

from math import atan, cos, isfinite, radians, sin, sqrt, tan

from ...classes.floodway.protection import Hec23OvertoppingRiprapResult

GRAVITY = 9.80665
HEC23_SI_KU = 0.55
HEC23_SI_MANNING_STRICKLER = 0.0414


def _finite(value: float, name: str) -> float:
    result = float(value)
    if not isfinite(result):
        msg = f"{name} must be finite."
        raise ValueError(msg)
    return result


def _positive(value: float, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        msg = f"{name} must be strictly positive."
        raise ValueError(msg)
    return result


def hec23_overtopping_riprap_d50(
    *,
    unit_discharge: float,
    slope: float,
    uniformity_coefficient: float,
    specific_gravity: float,
    angle_of_repose_degrees: float,
    ku: float = HEC23_SI_KU,
) -> float:
    """Compute the minimum median stone size for overtopping riprap.

    Parameters
    ----------
    unit_discharge : float
        Positive overtopping discharge per unit width in m²/s.
    slope : float
        Positive downstream embankment slope in m/m.
    uniformity_coefficient : float
        Positive dimensionless gradation uniformity coefficient, d60/d10.
    specific_gravity : float
        Riprap specific gravity relative to water, greater than 1.
    angle_of_repose_degrees : float
        Positive riprap angle of repose in degrees.
    ku : float, optional
        Positive empirical unit coefficient. Defaults to the SI value 0.55.

    Returns
    -------
    float
        Theoretical minimum median stone diameter in metres.

    Raises
    ------
    ValueError
        If inputs violate the stated ranges or give a nonpositive stability
        denominator.

    Notes
    -----
    The slope angle is arctan(slope). Use the result to select an
    appropriate standard gradation.

    References
    ----------
    FHWA HEC-23, Third Edition, Volume II, Design Guideline 5, Riprap Design for
    Embankment Overtopping (FHWA-NHI-09-112),
    Equation 5.2.
    """
    q = _positive(unit_discharge, "unit_discharge")
    s = _positive(slope, "slope")
    cu = _positive(uniformity_coefficient, "uniformity_coefficient")
    sg = _positive(specific_gravity, "specific_gravity")
    if sg <= 1.0:
        msg = "specific_gravity must be greater than 1.0."
        raise ValueError(msg)
    phi = radians(_positive(angle_of_repose_degrees, "angle_of_repose_degrees"))
    k = _positive(ku, "ku")
    alpha = atan(s)

    denominator_1 = sg * cos(alpha) - 1.0
    denominator_2 = cos(alpha) * tan(phi) - sin(alpha)
    if denominator_1 <= 0.0 or denominator_2 <= 0.0:
        msg = "Slope, specific gravity, and angle of repose produce an unsupported HEC-23 stability denominator."
        raise ValueError(msg)

    slope_stability = sin(alpha) / (denominator_1 * denominator_2)
    return (k * q**0.52 / (cu**0.25 * s**0.75)) * slope_stability**1.11


def hec23_interstitial_velocity(
    *,
    d50_m: float,
    slope: float,
    uniformity_coefficient: float,
    gravity: float = GRAVITY,
) -> float:
    """Estimate local velocity within the voids of a riprap layer.

    Parameters
    ----------
    d50_m : float
        Positive median riprap stone diameter in metres.
    slope : float
        Positive downstream embankment slope in m/m.
    uniformity_coefficient : float
        Positive dimensionless gradation uniformity coefficient, d60/d10.
    gravity : float, optional
        Positive gravitational acceleration in m/s². Defaults to 9.80665.

    Returns
    -------
    float
        Interstitial velocity in m/s. Multiply by porosity to obtain the
        layer-average velocity for discharge calculations.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    References
    ----------
    FHWA HEC-23, Third Edition, Volume II, Design Guideline 5, Riprap Design for
    Embankment Overtopping (FHWA-NHI-09-112),
    Equation 5.1.
    """
    d50 = _positive(d50_m, "d50_m")
    s = _positive(slope, "slope")
    cu = _positive(uniformity_coefficient, "uniformity_coefficient")
    g = _positive(gravity, "gravity")
    return 2.48 * sqrt(g * d50) * s**0.58 / cu**2.22


def hec23_allowable_surface_depth(
    *,
    d50_m: float,
    slope: float,
    specific_gravity: float,
    angle_of_repose_degrees: float,
) -> float:
    """Compute allowable flow depth over riprap on a mild slope.

    Parameters
    ----------
    d50_m : float
        Positive median riprap stone diameter in metres.
    slope : float
        Positive downstream embankment slope in m/m, strictly below 0.25.
    specific_gravity : float
        Riprap specific gravity relative to water, greater than 1.
    angle_of_repose_degrees : float
        Positive riprap angle of repose in degrees.

    Returns
    -------
    float
        Allowable surface-flow depth above riprap in metres.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    At slopes of 1V:4H or steeper the design procedure uses fully
    interstitial flow.

    References
    ----------
    FHWA HEC-23, Third Edition, Volume II, Design Guideline 5, Riprap Design for
    Embankment Overtopping (FHWA-NHI-09-112),
    Equation 5.3.
    """
    d50 = _positive(d50_m, "d50_m")
    s = _positive(slope, "slope")
    if s >= 0.25:
        msg = "HEC-23 Equation 5.3 applies only where slope is less than 0.25."
        raise ValueError(msg)
    sg = _positive(specific_gravity, "specific_gravity")
    if sg <= 1.0:
        msg = "specific_gravity must be greater than 1.0."
        raise ValueError(msg)
    phi = radians(_positive(angle_of_repose_degrees, "angle_of_repose_degrees"))
    return 0.06 * (sg - 1.0) * d50 * tan(phi) / (0.97 * s)


def hec23_manning_roughness(d50_m: float) -> float:
    """Estimate SI Manning roughness for riprap.

    Parameters
    ----------
    d50_m : float
        Positive median riprap stone diameter in metres.

    Returns
    -------
    float
        Manning n for surface flow over the selected stone size.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    Uses 0.0414 d50**(1/6) as in the DG5 worked example.

    References
    ----------
    FHWA HEC-23, Third Edition, Volume II, Design Guideline 5, Riprap Design for
    Embankment Overtopping (FHWA-NHI-09-112),
    worked example.

    Examples
    --------
    >>> hec23_manning_roughness(1.0)
    0.0414
    """
    d50 = _positive(d50_m, "d50_m")
    return HEC23_SI_MANNING_STRICKLER * d50 ** (1.0 / 6.0)


def hec23_surface_unit_discharge(*, depth_m: float, slope: float, roughness: float) -> float:
    """Compute surface unit discharge over riprap.

    Parameters
    ----------
    depth_m : float
        Positive surface water depth above riprap in metres.
    slope : float
        Positive downstream embankment slope in m/m.
    roughness : float
        Positive Manning roughness n for the SI equation.

    Returns
    -------
    float
        Discharge per unit width in m²/s.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    Uses the wide-section Manning relationship y**(5/3) sqrt(S)/n in DG5.

    References
    ----------
    FHWA HEC-23, Third Edition, Volume II, Design Guideline 5, Riprap Design for
    Embankment Overtopping (FHWA-NHI-09-112),
    worked example.
    """
    depth = _positive(depth_m, "depth_m")
    s = _positive(slope, "slope")
    n = _positive(roughness, "roughness")
    return depth ** (5.0 / 3.0) * sqrt(s) / n


def evaluate_hec23_overtopping_riprap(
    *,
    unit_discharge: float,
    slope: float,
    uniformity_coefficient: float,
    porosity: float,
    specific_gravity: float,
    angle_of_repose_degrees: float,
    selected_d50_m: float,
) -> Hec23OvertoppingRiprapResult:
    """Evaluate a selected riprap gradation against overtopping demand.

    Parameters
    ----------
    unit_discharge : float
        Positive overtopping discharge per unit width in m²/s.
    slope : float
        Positive downstream embankment slope in m/m.
    uniformity_coefficient : float
        Positive dimensionless gradation uniformity coefficient, d60/d10.
    porosity : float
        Void fraction of the riprap layer, strictly between 0 and 1.
    specific_gravity : float
        Riprap specific gravity relative to water, greater than 1.
    angle_of_repose_degrees : float
        Positive riprap angle of repose in degrees.
    selected_d50_m : float
        Positive median diameter in metres for the selected standard gradation.

    Returns
    -------
    Hec23OvertoppingRiprapResult
        Minimum and selected stone size (m), velocities (m/s), flow split
        (m²/s), and layer capacity and thickness checks. Recommended thickness
        is in metres when the gradation passes.

    Raises
    ------
    ValueError
        If inputs violate the stated ranges or the stability denominators
        are nonpositive.

    Notes
    -----
    An undersized selected class returns a failed design check.
    At slopes of 0.25 or steeper, all flow is interstitial and an
    insufficient two-diameter layer requires a larger gradation. For milder
    slopes the calculation considers surface flow when needed and allows
    layer thickness up to four diameters. The caller selects the gradation.

    References
    ----------
    FHWA HEC-23, Third Edition, Volume II, Design Guideline 5, Riprap Design for
    Embankment Overtopping (FHWA-NHI-09-112),
    Equations 5.1 to 5.3.
    """
    q = _positive(unit_discharge, "unit_discharge")
    s = _positive(slope, "slope")
    eta = _positive(porosity, "porosity")
    if eta >= 1.0:
        msg = "porosity must be less than 1.0."
        raise ValueError(msg)

    minimum_d50 = hec23_overtopping_riprap_d50(
        unit_discharge=q,
        slope=s,
        uniformity_coefficient=uniformity_coefficient,
        specific_gravity=specific_gravity,
        angle_of_repose_degrees=angle_of_repose_degrees,
    )
    selected_d50 = _positive(selected_d50_m, "selected_d50_m")
    meets_minimum_d50 = selected_d50 >= minimum_d50

    interstitial_velocity = hec23_interstitial_velocity(
        d50_m=selected_d50,
        slope=s,
        uniformity_coefficient=uniformity_coefficient,
    )
    average_velocity = eta * interstitial_velocity
    all_flow_depth = q / average_velocity
    two_d50_thickness = 2.0 * selected_d50
    four_d50_thickness = 4.0 * selected_d50

    if all_flow_depth <= two_d50_thickness:
        allowable_surface_depth = None
        surface_discharge = 0.0
        required_interstitial_discharge = q
        required_thickness = all_flow_depth
    elif s < 0.25:
        allowable_surface_depth = hec23_allowable_surface_depth(
            d50_m=selected_d50,
            slope=s,
            specific_gravity=specific_gravity,
            angle_of_repose_degrees=angle_of_repose_degrees,
        )
        roughness = hec23_manning_roughness(selected_d50)
        surface_discharge = min(
            q,
            hec23_surface_unit_discharge(
                depth_m=allowable_surface_depth,
                slope=s,
                roughness=roughness,
            ),
        )
        required_interstitial_discharge = max(0.0, q - surface_discharge)
        required_thickness = required_interstitial_discharge / average_velocity
    else:
        allowable_surface_depth = None
        surface_discharge = 0.0
        required_interstitial_discharge = q
        required_thickness = all_flow_depth

    two_d50_capacity = two_d50_thickness * average_velocity
    four_d50_capacity = four_d50_thickness * average_velocity
    two_d50_sufficient = two_d50_capacity >= required_interstitial_discharge
    four_d50_sufficient = four_d50_capacity >= required_interstitial_discharge

    if not meets_minimum_d50:
        recommended_thickness = None
        requires_larger_gradation = True
    elif two_d50_sufficient:
        recommended_thickness = two_d50_thickness
        requires_larger_gradation = False
    elif s >= 0.25:
        recommended_thickness = None
        requires_larger_gradation = True
    elif four_d50_sufficient:
        recommended_thickness = max(two_d50_thickness, required_thickness)
        requires_larger_gradation = False
    else:
        recommended_thickness = None
        requires_larger_gradation = True

    return Hec23OvertoppingRiprapResult(
        unit_discharge=q,
        slope=s,
        minimum_d50_m=minimum_d50,
        selected_d50_m=selected_d50,
        interstitial_velocity_ms=interstitial_velocity,
        average_interstitial_velocity_ms=average_velocity,
        all_flow_interstitial_depth_m=all_flow_depth,
        minimum_two_d50_thickness_m=two_d50_thickness,
        meets_minimum_d50=meets_minimum_d50,
        allowable_surface_depth_m=allowable_surface_depth,
        surface_unit_discharge_m2s=surface_discharge,
        required_interstitial_unit_discharge_m2s=required_interstitial_discharge,
        required_interstitial_thickness_m=required_thickness,
        two_d50_sufficient=two_d50_sufficient,
        four_d50_sufficient=four_d50_sufficient,
        recommended_thickness_m=recommended_thickness,
        requires_larger_gradation=requires_larger_gradation,
    )
