"""Reusable sourced floodway hydraulic-demand calculations."""

from itertools import pairwise
from math import isfinite, sqrt

GRAVITATIONAL_ACCELERATION = 9.80665
STANDARD_WATER_DENSITY = 1000.0
MRWA_FREE_FLOW_COEFFICIENT = 1.69
MRWA_SIMPLIFIED_FREE_FLOW_MAX_DEPTH_RATIO = 0.76
MRWA_APPENDIX_SUBMERGENCE_DEPTH_RATIO = 0.8
MRWA_FIGURE_4_6_MAX_DELTA_P_OVER_HEAD = 1.8

# Visual digitisation of MRWA Floodway Design Guide (2006), Figure 4.5.
# The source domain is deliberately retained and extrapolation is prohibited.
# Appendix D independently supports approximately 0.60 at H/l = 0.10 and
# 0.67-0.68 at H/l ~= 0.16-0.17.
MRWA_FIGURE_4_5_TRANSITION_POINTS: tuple[tuple[float, float], ...] = (
    (0.015, 0.00),
    (0.020, 0.16),
    (0.040, 0.35),
    (0.060, 0.48),
    (0.080, 0.56),
    (0.100, 0.60),
    (0.120, 0.64),
    (0.140, 0.66),
    (0.160, 0.67),
    (0.180, 0.685),
    (0.200, 0.69),
)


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


def _nonnegative(value: float, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        msg = f"{name} must be non-negative."
        raise ValueError(msg)
    return result


def mrwa_simplified_free_flow_applicable(depth_ratio: float) -> bool:
    """Check the MRWA simplified free-flow applicability limit.

    Parameters
    ----------
    depth_ratio : float
        Non-negative ratio of downstream depth to upstream head (D/H).

    Returns
    -------
    bool
        True when D/H is strictly below 0.76.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    This criterion applies to the simplified broad-crested free-flow equation.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Section 4.4.3.

    Examples
    --------
    >>> mrwa_simplified_free_flow_applicable(0.76)
    False
    """
    ratio = _nonnegative(depth_ratio, "depth_ratio")
    return ratio < MRWA_SIMPLIFIED_FREE_FLOW_MAX_DEPTH_RATIO


def mrwa_appendix_submergence_reached(depth_ratio: float) -> bool:
    """Check the legacy MRWA appendix submergence point.

    Parameters
    ----------
    depth_ratio : float
        Non-negative ratio of downstream depth to upstream head (D/H).

    Returns
    -------
    bool
        True when D/H is at least 0.80.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    This is a legacy operational threshold. Use the ryan-culverts solver
    result for the production roadway flow state.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Appendices C and D.
    """
    ratio = _nonnegative(depth_ratio, "depth_ratio")
    return ratio >= MRWA_APPENDIX_SUBMERGENCE_DEPTH_RATIO


def mrwa_transition_submergence_ratio(head_to_flow_length: float) -> float:
    """Interpolate the MRWA transition submergence ratio.

    Parameters
    ----------
    head_to_flow_length : float
        Ratio of upstream head to flow length (H/l), from 0.015 to 0.200 inclusive.

    Returns
    -------
    float
        Dimensionless transition value of D/H read from the interpolated curve.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    Ordinates were visually digitised and linear interpolation is confined to
    the source domain.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Figure 4.5.
    """
    ratio = _nonnegative(head_to_flow_length, "head_to_flow_length")
    lower_bound = MRWA_FIGURE_4_5_TRANSITION_POINTS[0][0]
    upper_bound = MRWA_FIGURE_4_5_TRANSITION_POINTS[-1][0]
    if not lower_bound <= ratio <= upper_bound:
        msg = f"head_to_flow_length is outside the digitised MRWA Figure 4.5 domain [{lower_bound}, {upper_bound}]."
        raise ValueError(msg)

    for (x0, y0), (x1, y1) in pairwise(MRWA_FIGURE_4_5_TRANSITION_POINTS):
        if ratio <= x1:
            fraction = (ratio - x0) / (x1 - x0)
            return y0 + fraction * (y1 - y0)

    return MRWA_FIGURE_4_5_TRANSITION_POINTS[-1][1]


def mrwa_figure_4_6_k(
    delta_p_over_head: float,
    *,
    gravity: float = GRAVITATIONAL_ACCELERATION,
    free_flow_coefficient: float = MRWA_FREE_FLOW_COEFFICIENT,
) -> float:
    """Reconstruct the MRWA maximum-velocity coefficient K.

    Parameters
    ----------
    delta_p_over_head : float
        Ratio of crest-to-assessment-point drop to upstream head, in [0, 1.8].
    gravity : float, optional
        Positive gravitational acceleration in m/s². Defaults to 9.80665.
    free_flow_coefficient : float, optional
        Positive SI coefficient C in q = C H**1.5. Defaults to 1.69.

    Returns
    -------
    float
        Upper positive root K, in m**0.5/s, for use in V = K sqrt(H).

    Raises
    ------
    ValueError
        If inputs violate the domain or no bounded high-velocity root exists.

    Notes
    -----
    Substitute q = C H**1.5 and V = K sqrt(H) into the no-loss energy
    balance H + delta_p = V**2/(2g) + q/V. The high-velocity root
    reconstructs the supercritical branch of Figure 4.6.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Equations 3 and 6.
    """
    ratio = _nonnegative(delta_p_over_head, "delta_p_over_head")
    if ratio > MRWA_FIGURE_4_6_MAX_DELTA_P_OVER_HEAD:
        msg = f"delta_p_over_head is outside the MRWA Figure 4.6 domain [0.0, {MRWA_FIGURE_4_6_MAX_DELTA_P_OVER_HEAD}]."
        raise ValueError(msg)

    g = _positive(gravity, "gravity")
    coefficient = _positive(free_flow_coefficient, "free_flow_coefficient")

    def residual(k_value: float) -> float:
        return k_value * k_value / (2.0 * g) + coefficient / k_value - (1.0 + ratio)

    # The residual is minimum at d(residual)/dK = 0. The Figure 4.6 branch is
    # the higher-velocity root to the right of this minimum.
    lower = (g * coefficient) ** (1.0 / 3.0)
    upper = sqrt(2.0 * g * (1.0 + ratio))
    if residual(lower) > 0.0 or residual(upper) < 0.0:
        msg = "MRWA Figure 4.6 reconstruction does not have a bounded high-velocity root."
        raise ValueError(msg)

    for _ in range(80):
        midpoint = 0.5 * (lower + upper)
        if residual(midpoint) > 0.0:
            upper = midpoint
        else:
            lower = midpoint
    return 0.5 * (lower + upper)


def mrwa_steady_state_velocity(unit_discharge: float, slope: float, roughness: float) -> float:
    """Compute MRWA steady-state velocity.

    Parameters
    ----------
    unit_discharge : float
        Non-negative discharge per unit width in m²/s.
    slope : float
        Non-negative slope in m/m.
    roughness : float
        Positive Manning roughness n for the SI equation.

    Returns
    -------
    float
        Steady-state velocity in m/s. Zero for zero discharge or slope.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    The wide-section Manning expression is (q**(2/3) sqrt(S) / n)**(3/5).

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Equation 4.
    """
    q = _nonnegative(unit_discharge, "unit_discharge")
    s = _nonnegative(slope, "slope")
    n = _positive(roughness, "roughness")
    if q == 0.0 or s == 0.0:
        return 0.0
    return ((1.0 / n) * q ** (2.0 / 3.0) * sqrt(s)) ** (3.0 / 5.0)


def mrwa_specific_energy(
    unit_discharge: float, velocity: float, *, gravity: float = GRAVITATIONAL_ACCELERATION
) -> float:
    """Compute MRWA local specific energy.

    Parameters
    ----------
    unit_discharge : float
        Non-negative discharge per unit width in m²/s.
    velocity : float
        Non-negative flow speed in m/s.
    gravity : float, optional
        Positive gravitational acceleration in m/s². Defaults to 9.80665.

    Returns
    -------
    float
        Specific energy in metres, V**2/(2g) + q/V. Zero when both q and V are zero.

    Raises
    ------
    ValueError
        If inputs violate the stated ranges or velocity is zero at positive
        unit discharge.

    Notes
    -----
    The depth term uses the wide rectangular approximation q/V.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Equation 6.
    """
    q = _nonnegative(unit_discharge, "unit_discharge")
    v = _nonnegative(velocity, "velocity")
    g = _positive(gravity, "gravity")
    if q > 0.0 and v == 0.0:
        msg = "velocity must be positive when unit_discharge is positive."
        raise ValueError(msg)
    if v == 0.0:
        return 0.0
    return v * v / (2.0 * g) + q / v


def mrwa_maximum_attainable_velocity(total_head: float, coefficient_k: float) -> float:
    """Compute MRWA maximum attainable velocity.

    Parameters
    ----------
    total_head : float
        Non-negative upstream head H in metres.
    coefficient_k : float
        Non-negative velocity coefficient K in m**0.5/s.

    Returns
    -------
    float
        Energy-limited velocity in m/s, K sqrt(H).

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    Use a coefficient appropriate to the head and local drop.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Equation 7.
    """
    head = _nonnegative(total_head, "total_head")
    k = _nonnegative(coefficient_k, "coefficient_k")
    return k * sqrt(head)


def governing_velocity(steady_state_velocity: float, maximum_attainable_velocity: float) -> float:
    """Select the lower of the steady-state and energy-limited speeds.

    Parameters
    ----------
    steady_state_velocity : float
        Non-negative steady-state velocity in m/s.
    maximum_attainable_velocity : float
        Non-negative maximum attainable velocity in m/s.

    Returns
    -------
    float
        Velocity in m/s used for the MRWA local event check.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.
    """
    steady = _nonnegative(steady_state_velocity, "steady_state_velocity")
    maximum = _nonnegative(maximum_attainable_velocity, "maximum_attainable_velocity")
    return min(steady, maximum)


def rectangular_critical_depth(unit_discharge: float, *, gravity: float = GRAVITATIONAL_ACCELERATION) -> float:
    """Compute critical depth for a rectangular section.

    Parameters
    ----------
    unit_discharge : float
        Non-negative discharge per unit width in m²/s.
    gravity : float, optional
        Positive gravitational acceleration in m/s². Defaults to 9.80665.

    Returns
    -------
    float
        Critical depth in metres, (q**2/g)**(1/3). Zero for zero discharge.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    This diagnostic assumes rectangular section geometry. The caller determines
    whether a critical-depth interpretation is applicable to the roadway state.
    """
    q = _nonnegative(unit_discharge, "unit_discharge")
    g = _positive(gravity, "gravity")
    if q == 0.0:
        return 0.0
    return (q * q / g) ** (1.0 / 3.0)


def froude_number_rectangular(
    velocity: float,
    depth: float,
    *,
    gravity: float = GRAVITATIONAL_ACCELERATION,
) -> float:
    """Compute the Froude number for a rectangular section.

    Parameters
    ----------
    velocity : float
        Non-negative flow speed in m/s.
    depth : float
        Positive local water depth in metres.
    gravity : float, optional
        Positive gravitational acceleration in m/s². Defaults to 9.80665.

    Returns
    -------
    float
        Dimensionless Froude number V/sqrt(g y), where y is hydraulic depth.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.
    """
    v = _nonnegative(velocity, "velocity")
    y = _positive(depth, "depth")
    g = _positive(gravity, "gravity")
    return v / sqrt(g * y)


def velocity_head(velocity: float, *, gravity: float = GRAVITATIONAL_ACCELERATION) -> float:
    """Compute velocity head.

    Parameters
    ----------
    velocity : float
        Non-negative flow speed in m/s.
    gravity : float, optional
        Positive gravitational acceleration in m/s². Defaults to 9.80665.

    Returns
    -------
    float
        Kinetic energy head in metres, V**2/(2g).

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.
    """
    v = _nonnegative(velocity, "velocity")
    g = _positive(gravity, "gravity")
    return v * v / (2.0 * g)


def dynamic_pressure(velocity: float, *, density: float = STANDARD_WATER_DENSITY) -> float:
    """Compute dynamic pressure.

    Parameters
    ----------
    velocity : float
        Non-negative flow speed in m/s.
    density : float, optional
        Positive fluid density in kg/m³. Defaults to 1000 for water.

    Returns
    -------
    float
        Dynamic pressure in pascals, 0.5 rho V**2.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.
    """
    v = _nonnegative(velocity, "velocity")
    rho = _positive(density, "density")
    return 0.5 * rho * v * v


def momentum_flux_per_width(
    unit_discharge: float,
    velocity: float,
    *,
    density: float = STANDARD_WATER_DENSITY,
) -> float:
    """Compute advective momentum flux per unit width.

    Parameters
    ----------
    unit_discharge : float
        Non-negative discharge per unit width in m²/s.
    velocity : float
        Non-negative flow speed in m/s.
    density : float, optional
        Positive fluid density in kg/m³. Defaults to 1000 for water.

    Returns
    -------
    float
        Momentum flux per unit width in N/m, rho q V.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.
    """
    q = _nonnegative(unit_discharge, "unit_discharge")
    v = _nonnegative(velocity, "velocity")
    rho = _positive(density, "density")
    return rho * q * v
