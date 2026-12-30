"""MRWA legacy scour-protection selection for floodway batter slopes."""

from dataclasses import dataclass
from math import isfinite

from ...classes.floodway.models import FloodwayApplicabilityStatus
from ...classes.floodway.protection import MrwaRockSlopeProtectionResult, MrwaRockVelocityBand

MRWA_CURRENT_FLOODWAY_GUIDANCE_SOURCE_ID = "MRWA-FLOODWAYS-V3-2023-06-12"
MRWA_CURRENT_FLOODWAY_GUIDANCE: tuple[tuple[str, str], ...] = (
    (
        "pavement_protection_extent",
        "For cement-stabilised pavement, use the lower of the vertical-crest VPI and the 1% AEP water level as the limit.",
    ),
    (
        "embankment_protection_extent",
        "Protect the embankment past the design length of the floodway. Prefer coverage to the 2% AEP water level.",
    ),
    (
        "trafficability",
        "Check that traffic can cross the floodway through the nominated design AEP event.",
    ),
    (
        "approach_containment",
        "Check approach containment through the 2% AEP event so flows do not spill onto other sections of road.",
    ),
    (
        "relief_culvert",
        "If frequent or perennial flows would pond, provide drainage through a relief culvert at the natural low point.",
    ),
)


def select_mrwa_rock_slope_protection(velocity_ms: float) -> MrwaRockSlopeProtectionResult:
    """Select the legacy MRWA dumped-rock class for a batter.

    Parameters
    ----------
    velocity_ms : float
        Finite, non-negative batter velocity in m/s.

    Returns
    -------
    MrwaRockSlopeProtectionResult
        Rock class, thickness in metres where specified, nominal class in
        tonnes where specified, and applicability.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    Shared boundaries select the higher
    class. Velocity above 6.4 m/s requires special design.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Table 5.1.
    """
    return review_mrwa_rock_slope_protection(velocity_ms).result


@dataclass(frozen=True, slots=True)
class MrwaRockSelection:
    """Table 5.1 result and controlling interval in metres per second."""

    result: MrwaRockSlopeProtectionResult
    lower_ms: float
    upper_ms: float | None
    lower_inclusive: bool
    upper_inclusive: bool


# Lower velocity, class, section thickness (m), nominal class (tonnes).
_BANDS: tuple[tuple[float, str, float | None, float | None], ...] = (
    (0.0, "None", None, None),
    (2.0, "Facing", 0.50, None),
    (2.6, "Light", 0.75, None),
    (2.9, "1/4 tonne", 1.00, 0.25),
    (3.9, "1/2 tonne", 1.25, 0.50),
    (4.5, "1 tonne", 1.60, 1.0),
    (5.1, "2 tonne", 2.00, 2.0),
    (5.7, "4 tonne", 2.50, 4.0),
)
_MAX_VELOCITY = 6.4


def review_mrwa_rock_slope_protection(velocity_ms: float) -> MrwaRockSelection:
    """Select the legacy MRWA rock class and retain its velocity band.

    Parameters
    ----------
    velocity_ms : float
        Finite, non-negative batter velocity in m/s.

    Returns
    -------
    MrwaRockSelection
        Protection result and interval bounds in m/s with inclusion flags.
        Above 6.4 m/s the upper bound and section thickness are absent.

    Raises
    ------
    ValueError
        If any input is nonfinite or outside its stated range.

    Notes
    -----
    Shared boundaries select the higher
    class. Exactly 6.4 m/s is tabulated, and higher velocities require
    specialist review.

    References
    ----------
    Main Roads Western Australia (2006). Floodway Design Guide.
    Table 5.1.

    Examples
    --------
    >>> review_mrwa_rock_slope_protection(2.6).result.rock_class
    'Light'
    """
    velocity = float(velocity_ms)
    if not isfinite(velocity) or velocity < 0.0:
        msg = "velocity_ms must be finite and non-negative."
        raise ValueError(msg)
    if velocity > _MAX_VELOCITY:
        special = MrwaRockSlopeProtectionResult(
            velocity_ms=velocity,
            rock_class="Special",
            section_thickness_m=None,
            requires_special_design=True,
            applicability=FloodwayApplicabilityStatus.SPECIALIST_REVIEW_REQUIRED,
            velocity_band=MrwaRockVelocityBand(_MAX_VELOCITY, None, False, False),
        )
        return MrwaRockSelection(special, _MAX_VELOCITY, None, False, False)
    index = max(i for i, band in enumerate(_BANDS) if velocity >= band[0])
    lower, label, thickness, tonnes = _BANDS[index]
    last = index == len(_BANDS) - 1
    upper = _MAX_VELOCITY if last else _BANDS[index + 1][0]
    result = MrwaRockSlopeProtectionResult(
        velocity_ms=velocity,
        rock_class=label,
        section_thickness_m=thickness,
        nominal_class_tonnes=tonnes,
        no_rock_required=thickness is None,
        velocity_band=MrwaRockVelocityBand(lower, upper, True, last),
    )
    return MrwaRockSelection(result, lower, upper, True, last)
