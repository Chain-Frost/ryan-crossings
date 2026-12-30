"""Generate explicit size/quantity candidates without performing hydraulics."""

from dataclasses import replace

from ...classes.culvert.candidate import DesignCandidate
from ...classes.culvert.crossing import (
    CircularBarrelDefinition,
    CrossingDefinition,
    CulvertGroupDefinition,
    RectangularBarrelDefinition,
)


def _single_group(crossing: CrossingDefinition) -> CulvertGroupDefinition:
    if len(crossing.groups) != 1:
        msg = "Automatic candidate generation currently requires a single-group crossing template."
        raise ValueError(msg)
    return crossing.groups[0]


def generate_rectangular_candidates(
    template: CrossingDefinition,
    *,
    spans_mm: tuple[float, ...],
    rises_mm: tuple[float, ...],
    quantities: tuple[int, ...],
) -> tuple[DesignCandidate, ...]:
    """Generate rectangular culvert candidates from explicit sizes and counts.

    Parameters
    ----------
    template : CrossingDefinition
        Crossing with exactly one rectangular barrel group. Each
        candidate inherits its length, inverts, roughness and other
        site and crossing data.
    spans_mm : tuple of float
        Non-empty tuple of candidate internal spans in millimetres, supplied
        in iteration order. Each span must be finite and positive.
    rises_mm : tuple of float
        Non-empty tuple of candidate internal rises in millimetres, supplied
        in iteration order. Each rise must be finite and positive.
    quantities : tuple of int
        Non-empty tuple of positive integer counts of identical
        parallel barrels.

    Returns
    -------
    tuple of DesignCandidate
        One candidate per combination in span, rise, then quantity
        iteration order, preserving repeated inputs. Candidate names
        encode count, span and rise as ``<count>x_<span>x<rise>_mm``.

    Raises
    ------
    ValueError
        The template does not contain exactly one rectangular group,
        an input tuple is empty, a dimension is invalid, or a count is
        not a positive integer.

    Notes
    -----
    Combinations are based on caller-supplied sizes. The result does
    not establish product availability or hydraulic suitability.

    Examples
    --------
    >>> from ryan_crossings.classes.culvert.crossing import CrossingDefinition
    >>> from ryan_crossings.classes.culvert.crossing import CulvertGroupDefinition
    >>> from ryan_crossings.classes.culvert.crossing import RectangularBarrelDefinition
    >>> from ryan_crossings.functions.culvert.candidate_generation import generate_rectangular_candidates
    >>> barrel = RectangularBarrelDefinition(900, 600, 20, 4, 3, 0.013)
    >>> template = CrossingDefinition("Site", (CulvertGroupDefinition("Box", barrel),))
    >>> candidates = generate_rectangular_candidates(
    ...     template, spans_mm=(900, 1200), rises_mm=(600,), quantities=(1, 2)
    ... )
    >>> [candidate.name for candidate in candidates]
    ['1x_900x600_mm', '2x_900x600_mm', '1x_1200x600_mm', '2x_1200x600_mm']
    """
    group = _single_group(template)
    if not isinstance(group.barrel, RectangularBarrelDefinition):
        msg = "template must contain one rectangular barrel group."
        raise ValueError(msg)
    if not spans_mm or not rises_mm or not quantities:
        msg = "spans_mm, rises_mm, and quantities must all contain at least one value."
        raise ValueError(msg)

    candidates: list[DesignCandidate] = []
    for span_mm in spans_mm:
        for rise_mm in rises_mm:
            for quantity in quantities:
                barrel = replace(group.barrel, span_mm=span_mm, rise_mm=rise_mm)
                candidate_group = replace(group, barrel=barrel, quantity=quantity)
                crossing = replace(template, groups=(candidate_group,))
                name = f"{quantity}x_{span_mm:g}x{rise_mm:g}_mm"
                candidates.append(DesignCandidate(name=name, crossing=crossing))
    return tuple(candidates)


def generate_circular_candidates(
    template: CrossingDefinition,
    *,
    diameters_mm: tuple[float, ...],
    quantities: tuple[int, ...],
) -> tuple[DesignCandidate, ...]:
    """Generate circular culvert candidates from explicit sizes and counts.

    Parameters
    ----------
    template : CrossingDefinition
        Crossing with exactly one circular barrel group. Each candidate
        inherits its length, inverts, material, roughness inputs and
        other site and crossing data.
    diameters_mm : tuple of float
        Non-empty tuple of finite, positive internal diameters in
        millimetres, supplied in iteration order.
    quantities : tuple of int
        Non-empty tuple of positive integer counts of identical
        parallel barrels.

    Returns
    -------
    tuple of DesignCandidate
        One candidate per diameter and count pair, in diameter then
        quantity iteration order, preserving repeated inputs. Candidate
        names encode count and diameter as ``<count>x_<diameter>_mm``.

    Raises
    ------
    ValueError
        The template does not contain exactly one circular group,
        an input tuple is empty, a diameter is invalid, or a count is
        not a positive integer.

    Notes
    -----
    Combinations are based on caller-supplied sizes. The result does
    not establish product availability or hydraulic suitability.

    Examples
    --------
    >>> from ryan_crossings.classes.culvert.crossing import CircularBarrelDefinition
    >>> from ryan_crossings.classes.culvert.crossing import CrossingDefinition
    >>> from ryan_crossings.classes.culvert.crossing import CulvertGroupDefinition
    >>> from ryan_crossings.functions.culvert.candidate_generation import generate_circular_candidates
    >>> barrel = CircularBarrelDefinition(750, 20, 4, 3)
    >>> template = CrossingDefinition("Site", (CulvertGroupDefinition("Pipe", barrel),))
    >>> candidates = generate_circular_candidates(template, diameters_mm=(750, 900), quantities=(2,))
    >>> [candidate.name for candidate in candidates]
    ['2x_750_mm', '2x_900_mm']
    >>> candidates[1].crossing.groups[0].barrel.inlet_invert
    4.0
    """
    group = _single_group(template)
    if not isinstance(group.barrel, CircularBarrelDefinition):
        msg = "template must contain one circular barrel group."
        raise ValueError(msg)
    if not diameters_mm or not quantities:
        msg = "diameters_mm and quantities must both contain at least one value."
        raise ValueError(msg)

    candidates: list[DesignCandidate] = []
    for diameter_mm in diameters_mm:
        for quantity in quantities:
            barrel = replace(group.barrel, diameter_mm=diameter_mm)
            candidate_group = replace(group, barrel=barrel, quantity=quantity)
            crossing = replace(template, groups=(candidate_group,))
            name = f"{quantity}x_{diameter_mm:g}_mm"
            candidates.append(DesignCandidate(name=name, crossing=crossing))
    return tuple(candidates)
