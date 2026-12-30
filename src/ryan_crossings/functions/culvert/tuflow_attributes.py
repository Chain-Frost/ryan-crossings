"""Per-crossing physical configuration and TUFLOW loss attributes."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from typing import Any, cast

import geopandas as gpd
import pandas as pd

from ...classes.culvert import CulvertMaterialName
from .tuflow_configuration import (
    CircularCulvertConfiguration,
    CircularInletConfiguration,
    TuflowLossParameters,
    parse_circular_inlet_configuration,
)

ID_FIELDS: tuple[str, ...] = ("ID", "Chan ID", "Crossing")
MATERIAL_FIELDS: tuple[str, ...] = ("Material", "Culvert Material", "Culvert_Material")
INLET_FIELDS: tuple[str, ...] = (
    "Inlet",
    "Inlet Configuration",
    "InletConfiguration",
    "Inlet_Configuration",
)
ENTRY_LOSS_FIELDS: tuple[str, ...] = ("Entry Loss", "Entry_Loss", "EntryC_or_WSa")
EXIT_LOSS_FIELDS: tuple[str, ...] = ("Exit Loss", "Exit_Loss", "ExitC_or_WSb")
FORM_LOSS_FIELDS: tuple[str, ...] = ("Form_Loss", "Form Loss", "Fixed Loss", "Fixed_Loss")
WIDTH_CONTRACTION_FIELDS: tuple[str, ...] = (
    "WConF_or_WEx",
    "Width Contraction",
    "Width_Contraction",
)

_MATERIAL_ALIASES: dict[str, CulvertMaterialName] = {
    "concrete": CulvertMaterialName.CONCRETE_PIPE,
    "concrete_pipe": CulvertMaterialName.CONCRETE_PIPE,
    "concrete pipe": CulvertMaterialName.CONCRETE_PIPE,
    "rcp": CulvertMaterialName.CONCRETE_PIPE,
    "csp": CulvertMaterialName.CORRUGATED_STEEL,
    "corrugated_steel": CulvertMaterialName.CORRUGATED_STEEL,
    "corrugated steel": CulvertMaterialName.CORRUGATED_STEEL,
    "hdpe": CulvertMaterialName.SMOOTH_HDPE,
    "smooth_hdpe": CulvertMaterialName.SMOOTH_HDPE,
    "smooth hdpe": CulvertMaterialName.SMOOTH_HDPE,
}


@dataclass(frozen=True, slots=True)
class TuflowCulvertAttributes:
    """Optional per-crossing physical and model-specific attributes."""

    crossing_id: str
    material: CulvertMaterialName | None = None
    inlet_configuration: CircularInletConfiguration | None = None
    losses: TuflowLossParameters = field(default_factory=TuflowLossParameters)


def parse_culvert_material(value: str) -> CulvertMaterialName:
    """Resolve an explicit circular culvert material alias.

    Parameters
    ----------
    value : str
        Case-insensitive material label for reinforced concrete pipe,
        corrugated steel or smooth HDPE. Surrounding space is stripped.

    Returns
    -------
    CulvertMaterialName
        Canonical material used by the hydraulic adapters.

    Raises
    ------
    ValueError
        If the label has no supported circular material mapping.
    """
    key = value.strip().lower()
    material = _MATERIAL_ALIASES.get(key)
    if material is None:
        allowed = "concrete/rcp, csp/corrugated_steel, or hdpe/smooth_hdpe"
        msg = f"Unsupported culvert material {value!r}; expected {allowed}."
        raise ValueError(msg)
    return material


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    try:
        return cast("bool", pd.isna(cast("Any", value)))
    except (TypeError, ValueError):
        return False


def _first_text(row: dict[str, Any], fields: tuple[str, ...]) -> str | None:
    for field_name in fields:
        value = row.get(field_name)
        if _is_missing(value):
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def parse_tuflow_number(
    row: dict[str, Any], fields: str | tuple[str, ...], default: float | None = None
) -> float | None:
    """Parse the first populated numeric field from a TUFLOW record.

    Parameters
    ----------
    row : dict
        Source record with scalar field values. Blank strings and null
        values count as missing.
    fields : str or tuple of str
        Field name or ordered alias candidates, highest priority first.
    default : float or None, optional
        Fallback when every candidate is missing.

    Returns
    -------
    float or None
        Parsed finite value in the source field's units, or the fallback.

    Raises
    ------
    ValueError
        If the first populated field cannot be read as a finite number.
    """
    if isinstance(fields, str):
        fields = (fields,)
    for field_name in fields:
        raw = row.get(field_name)
        if _is_missing(raw):
            continue
        try:
            value = float(cast("Any", raw))
        except (TypeError, ValueError) as exc:
            msg = f"{field_name} must contain a numeric value."
            raise ValueError(msg) from exc
        if not isfinite(value):
            msg = f"{field_name} must contain a finite numeric value."
            raise ValueError(msg)
        return value
    return default


def parse_barrel_count(row: dict[str, Any], keys: tuple[str, ...]) -> int:
    """Resolve a positive integer barrel count from aliases in priority order.

    Parameters
    ----------
    row : dict
        Source record with scalar field values.
    keys : tuple of str
        Candidate field names, highest priority first. Null and blank field
        values are skipped.

    Returns
    -------
    int
        The first populated field rounded to its integer within a tolerance
        of 1e-9. A zero in the ``Number_of`` field denotes one barrel.

    Raises
    ------
    ValueError
        If there is no populated candidate, or if the first populated
        field fails the numeric, integer or positivity rules.

    Examples
    --------
    >>> from ryan_crossings.functions.culvert.tuflow_attributes import parse_barrel_count
    >>> parse_barrel_count({"Number_of": 0, "Count": 2}, ("Number_of", "Count"))
    1
    """
    for key in keys:
        raw = row.get(key)
        if _is_missing(raw):
            continue
        try:
            value = float(cast("Any", raw))
        except (TypeError, ValueError) as exc:
            msg = f"{key} must contain a numeric integer barrel count."
            raise ValueError(msg) from exc
        if not isfinite(value):
            msg = f"{key} must contain a finite integer barrel count."
            raise ValueError(msg)
        rounded = round(value)
        if abs(value - rounded) > 1e-9:
            requirement = "an integer" if key == "Number_of" else "a strictly positive integer"
            msg = f"{key} must contain {requirement} barrel count."
            raise ValueError(msg)
        if key == "Number_of" and rounded == 0:
            return 1
        if rounded <= 0:
            msg = f"{key} must contain a strictly positive integer barrel count."
            raise ValueError(msg)
        return int(rounded)
    joined = ", ".join(keys)
    msg = f"A barrel count is required in one of: {joined}."
    raise ValueError(msg)


def parse_blockage_percent(row: dict[str, Any], *, categorical: bool) -> float:
    """Read the effective numeric blockage percentage from a TUFLOW record.

    Parameters
    ----------
    row : dict
        Record with an optional scalar ``pBlockage`` field.
    categorical : bool
        Whether category-based blockage is in effect. In that case the
        caller must supply a resolved numeric percentage, including when
        TUFLOW applies a project default.

    Returns
    -------
    float
        Blockage in percent, from 0 inclusive to 100 exclusive. A missing
        value in a noncategorical record returns 0.

    Raises
    ------
    ValueError
        If a category is unresolved or the supplied value is nonnumeric,
        nonfinite or outside the accepted range.

    Examples
    --------
    >>> from ryan_crossings.functions.culvert.tuflow_attributes import parse_blockage_percent
    >>> parse_blockage_percent({"pBlockage": "25"}, categorical=True)
    25.0
    """
    raw = row.get("pBlockage")
    if _is_missing(raw):
        if categorical:
            msg = (
                "Blank categorical pBlockage is unresolved because TUFLOW may apply "
                "Blockage Default; resolve the effective event blockage before evaluation."
            )
            raise ValueError(msg)
        return 0.0
    try:
        value = float(cast("Any", raw))
    except (TypeError, ValueError) as exc:
        msg = (
            "pBlockage must be a numeric percentage for this workflow; "
            "category-based blockage must be resolved before evaluation."
        )
        raise ValueError(msg) from exc
    if not isfinite(value) or value < 0.0 or value >= 100.0:
        msg = "pBlockage must be at least 0 and less than 100 percent for this workflow."
        raise ValueError(msg)
    return value


def material_from_mapping(row: dict[str, Any]) -> CulvertMaterialName | None:
    """Read the first explicit material alias in a source record.

    Parameters
    ----------
    row : dict
        Record with optional ``Material``, ``Culvert Material`` and
        ``Culvert_Material`` fields, in that order of precedence.

    Returns
    -------
    CulvertMaterialName or None
        Parsed material, or None if all supported fields are blank or absent.

    Raises
    ------
    ValueError
        If the first populated field contains an unsupported material.
    """
    value = _first_text(row, MATERIAL_FIELDS)
    return None if value is None else parse_culvert_material(value)


def inlet_from_mapping(row: dict[str, Any]) -> CircularInletConfiguration | None:
    """Read the first explicit physical inlet alias in a source record.

    Parameters
    ----------
    row : dict
        Record with optional ``Inlet``, ``Inlet Configuration``,
        ``InletConfiguration`` and ``Inlet_Configuration`` fields, in that
        order of precedence.

    Returns
    -------
    CircularInletConfiguration or None
        Parsed inlet, or None if all supported fields are blank or absent.

    Raises
    ------
    ValueError
        If the first populated field contains an unsupported inlet.
    """
    value = _first_text(row, INLET_FIELDS)
    return None if value is None else parse_circular_inlet_configuration(value)


def losses_from_mapping(row: dict[str, Any]) -> TuflowLossParameters:
    """Read optional numeric TUFLOW loss coefficients from a source record.

    Parameters
    ----------
    row : dict
        Scalar source fields for entry, exit, form and width contraction
        coefficients. The first populated alias for each coefficient wins.

    Returns
    -------
    TuflowLossParameters
        Dimensionless coefficients as supplied, with missing values left
        as None. The model exposes the clamped effective entry coefficient
        separately from the declared value.

    Raises
    ------
    ValueError
        If a populated coefficient is malformed or nonfinite, or an entry,
        exit or form coefficient is negative.
    """
    return TuflowLossParameters(
        entry_loss_coefficient=parse_tuflow_number(row, ENTRY_LOSS_FIELDS),
        exit_loss_coefficient=parse_tuflow_number(row, EXIT_LOSS_FIELDS),
        form_loss_coefficient=parse_tuflow_number(row, FORM_LOSS_FIELDS),
        width_contraction_coefficient=parse_tuflow_number(row, WIDTH_CONTRACTION_FIELDS),
    )


def resolve_circular_configuration(
    row: dict[str, Any],
    *,
    attributes: TuflowCulvertAttributes | None = None,
    material_override: CulvertMaterialName | None = None,
    inlet_override: CircularInletConfiguration | None = None,
) -> CircularCulvertConfiguration:
    """Resolve the physical material and inlet of a circular culvert.

    Parameters
    ----------
    row : dict
        Inline TUFLOW attributes with optional material and inlet aliases.
    attributes : TuflowCulvertAttributes or None, optional
        Per-crossing evidence that takes precedence over inline values.
    material_override : CulvertMaterialName or None, optional
        Explicit material taking precedence over both attribute sources.
    inlet_override : CircularInletConfiguration or None, optional
        Explicit inlet taking precedence over both attribute sources.

    Returns
    -------
    CircularCulvertConfiguration
        Validated material and inlet combination. Each is resolved
        independently using explicit physical evidence.

    Raises
    ------
    ValueError
        If either field is unresolved or unsupported, or the combination
        is invalid for a circular barrel.

    Examples
    --------
    >>> from ryan_crossings.functions.culvert.tuflow_attributes import resolve_circular_configuration
    >>> configuration = resolve_circular_configuration({"Material": "rcp", "Inlet": "headwall"})
    >>> configuration.inlet.value
    'square-edge-headwall'
    """
    material = material_override
    if material is None and attributes is not None:
        material = attributes.material
    if material is None:
        material = material_from_mapping(row)

    inlet = inlet_override
    if inlet is None and attributes is not None:
        inlet = attributes.inlet_configuration
    if inlet is None:
        inlet = inlet_from_mapping(row)

    if material is None:
        msg = (
            "Circular culvert material is unresolved; provide --material, a per-crossing "
            "--culvert-attributes source, or an explicit Material column."
        )
        raise ValueError(msg)
    if inlet is None:
        msg = (
            "Circular inlet configuration is unresolved; provide --inlet-configuration, "
            "a per-crossing --culvert-attributes source, or an explicit Inlet Configuration column."
        )
        raise ValueError(msg)
    return CircularCulvertConfiguration(material=material, inlet=inlet)


def resolve_tuflow_losses(
    row: dict[str, Any],
    *,
    attributes: TuflowCulvertAttributes | None = None,
) -> TuflowLossParameters:
    """Merge inline loss coefficients with per-crossing evidence.

    Parameters
    ----------
    row : dict
        Inline scalar TUFLOW fields. These coefficients are validated
        before merging.
    attributes : TuflowCulvertAttributes or None, optional
        Per-crossing coefficients. Each supplied value, including zero,
        takes precedence over its corresponding inline value.

    Returns
    -------
    TuflowLossParameters
        Merged dimensionless coefficients. Missing coefficients remain
        None and may require downstream resolution.

    Raises
    ------
    ValueError
        If inline coefficients fail numeric or bounds validation.

    Examples
    --------
    >>> from ryan_crossings.functions.culvert.tuflow_attributes import (
    ...     TuflowCulvertAttributes,
    ...     resolve_tuflow_losses,
    ... )
    >>> from ryan_crossings.functions.culvert.tuflow_configuration import TuflowLossParameters
    >>> supplied = TuflowCulvertAttributes("C1", losses=TuflowLossParameters(entry_loss_coefficient=0.0))
    >>> losses = resolve_tuflow_losses({"Entry Loss": 0.5, "Exit Loss": 1}, attributes=supplied)
    >>> (losses.entry_loss_coefficient, losses.exit_loss_coefficient)
    (0.0, 1.0)
    """
    inline = losses_from_mapping(row)
    if attributes is None:
        return inline
    external = attributes.losses
    return TuflowLossParameters(
        entry_loss_coefficient=(
            external.entry_loss_coefficient
            if external.entry_loss_coefficient is not None
            else inline.entry_loss_coefficient
        ),
        exit_loss_coefficient=(
            external.exit_loss_coefficient
            if external.exit_loss_coefficient is not None
            else inline.exit_loss_coefficient
        ),
        form_loss_coefficient=(
            external.form_loss_coefficient
            if external.form_loss_coefficient is not None
            else inline.form_loss_coefficient
        ),
        width_contraction_coefficient=(
            external.width_contraction_coefficient
            if external.width_contraction_coefficient is not None
            else inline.width_contraction_coefficient
        ),
    )


def _resolve_vector_layer(path: Path, requested: str | None) -> str | None:
    if requested:
        return requested
    if path.suffix.lower() != ".gpkg":
        return None
    layers = gpd.list_layers(path)
    names = [str(name).strip() for name in layers["name"].tolist() if str(name).strip()]
    candidates = [name for name in names if "1d_nwk" in name.lower()]
    if len(candidates) == 1:
        return candidates[0]
    if len(names) == 1:
        return names[0]
    if not names:
        msg = f"No layers found in culvert attribute GeoPackage: {path}."
        raise ValueError(msg)
    joined = ", ".join(names)
    msg = f"Culvert attribute GeoPackage layer is ambiguous; pass --attributes-layer. Available layers: {joined}"
    raise ValueError(msg)


def load_tuflow_culvert_attributes(
    path: Path | None,
    *,
    layer: str | None = None,
) -> dict[str, TuflowCulvertAttributes]:
    """Load per-crossing physical and loss evidence from a table or vector layer.

    Parameters
    ----------
    path : pathlib.Path or None
        CSV or vector dataset. Each row must have a unique identifier in
        the first populated field among ``ID``, ``Chan ID`` and ``Crossing``.
        CSV identifiers are read as text to preserve leading zeros.
    layer : str or None, optional
        Vector layer name. With a GeoPackage and no explicit layer, a
        unique layer with ``1d_nwk`` in its name or the sole available layer
        is used. CSV inputs ignore this option.

    Returns
    -------
    dict of str to TuflowCulvertAttributes
        Entries keyed by stripped identifiers in source row order, or an
        empty mapping when no path is supplied. Missing values are kept
        for downstream precedence and validation.

    Raises
    ------
    ValueError
        If a GeoPackage has no resolvable layer or a source row has a
        missing or duplicate ID or invalid attributes.
    """
    if path is None:
        return {}

    if path.suffix.lower() == ".csv":
        frame = pd.read_csv(path, dtype=dict.fromkeys(ID_FIELDS, str))
    else:
        resolved_layer = _resolve_vector_layer(path, layer)
        frame = gpd.read_file(path, layer=resolved_layer)  # pyright: ignore[reportUnknownMemberType]

    # pandas-stubs 2.x omits the runtime-supported None replacement on Python 3.11.
    rows = cast("list[dict[str, Any]]", frame.where(frame.notna(), cast("Any", None)).to_dict(orient="records"))
    result: dict[str, TuflowCulvertAttributes] = {}
    for row_number, row in enumerate(rows, start=1):
        crossing_id = _first_text(row, ID_FIELDS)
        if crossing_id is None:
            msg = f"Culvert attribute source row {row_number} requires one identifier column: " + ", ".join(ID_FIELDS)
            raise ValueError(msg)
        if crossing_id in result:
            msg = f"Duplicate culvert attribute identifier {crossing_id!r}."
            raise ValueError(msg)

        material_text = _first_text(row, MATERIAL_FIELDS)
        inlet_text = _first_text(row, INLET_FIELDS)
        result[crossing_id] = TuflowCulvertAttributes(
            crossing_id=crossing_id,
            material=parse_culvert_material(material_text) if material_text is not None else None,
            inlet_configuration=(parse_circular_inlet_configuration(inlet_text) if inlet_text is not None else None),
            losses=losses_from_mapping(row),
        )
    return result


__all__ = [
    "TuflowCulvertAttributes",
    "inlet_from_mapping",
    "load_tuflow_culvert_attributes",
    "losses_from_mapping",
    "material_from_mapping",
    "parse_culvert_material",
    "resolve_circular_configuration",
    "resolve_tuflow_losses",
]
