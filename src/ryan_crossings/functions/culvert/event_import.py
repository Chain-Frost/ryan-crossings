"""Import externally supplied event targets without performing hydrology."""

from pathlib import Path

from ryan_core.functions.csv_safety import read_csv_structure
from ryan_core.functions.engineering_units import Quantity as _Quantity

from ...classes.culvert.event import EventDefinition

_FIELDS: set[str] = {
    "name",
    "aep_percent",
    "discharge_m3s",
    "discharge",
    "discharge_unit",
    "target_headwater_elevation_m",
    "tailwater_elevation_m",
    "source",
    "notes",
}


def _optional_float(row: dict[str, str], field: str) -> float | None:
    text = row.get(field, "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError as exc:
        msg = f"field {field}: expected a number, received {text!r}"
        raise ValueError(msg) from exc


def _discharge(row: dict[str, str]) -> tuple[float | None, _Quantity | None]:
    canonical = _optional_float(row, "discharge_m3s")
    declared = _optional_float(row, "discharge")
    unit = row.get("discharge_unit", "").strip()
    if not unit and declared is None:
        return canonical, None
    if canonical is not None:
        msg = "Use either discharge_m3s or a discharge with discharge_unit."
        raise ValueError(msg)
    if not unit or declared is None:
        msg = "discharge and discharge_unit must be supplied together."
        raise ValueError(msg)
    effective = _Quantity(declared, unit).to("m³/s")
    return effective.value_in("m³/s"), effective


def load_event_csv(path: Path) -> tuple[EventDefinition, ...]:
    """Load event targets in source row order with row-specific validation.

    Parameters
    ----------
    path : pathlib.Path
        CSV containing externally supplied event targets.

    Returns
    -------
    tuple of EventDefinition
        Validated events in source row order.

    Raises
    ------
    OSError
        If the file cannot be read.
    ValueError
        If the CSV or an event row is invalid.

    See Also
    --------
    parse_event_csv_bytes : Parse and validate the same schema from bytes.
    """
    return parse_event_csv_bytes(Path(path).read_bytes(), source=path)


def parse_event_csv_bytes(raw: bytes, *, source: str | Path = "Event input") -> tuple[EventDefinition, ...]:
    r"""Parse externally supplied hydraulic event targets from CSV bytes.

    Parameters
    ----------
    raw : bytes
        UTF-8 CSV with one row per event. Supply ``name``, ``aep_percent``
        (greater than 0 and at most 100), or both. Supply exactly one target:
        positive ``discharge_m3s``, positive ``discharge`` with its associated
        ``discharge_unit``, or ``target_headwater_elevation_m``. Optional
        ``tailwater_elevation_m`` uses the same project datum as headwater.
        Optional ``source`` and ``notes`` record row evidence.
    source : str or pathlib.Path, optional
        Input label used in diagnostic messages.

    Returns
    -------
    tuple of EventDefinition
        Validated events in source row order. Discharges are in m³/s, with
        explicitly supplied units retained in the discharge declaration.

    Raises
    ------
    ValueError
        If the CSV has an invalid structure, unknown columns, no data rows
        or an event that fails validation.

    Examples
    --------
    >>> from ryan_crossings.functions.culvert.event_import import parse_event_csv_bytes
    >>> raw = b"name,discharge,discharge_unit\nDesign event,1250,L/s\n"
    >>> event, = parse_event_csv_bytes(raw)
    >>> event.discharge_m3s
    1.25
    """
    headers, rows = read_csv_structure(raw, source=source)
    unknown = sorted(set(headers) - _FIELDS)
    if unknown:
        msg = f"{source}: unknown CSV column(s) {', '.join(unknown)}."
        raise ValueError(msg)
    events: list[EventDefinition] = []
    for row_number, row in rows:
        try:
            discharge, declaration = _discharge(row)
            events.append(
                EventDefinition(
                    name=row.get("name") or None,
                    aep_percent=_optional_float(row, "aep_percent"),
                    discharge_m3s=discharge,
                    discharge_declaration=declaration,
                    target_headwater_elevation_m=_optional_float(row, "target_headwater_elevation_m"),
                    tailwater_elevation_m=_optional_float(row, "tailwater_elevation_m"),
                    source=row.get("source") or None,
                    notes=row.get("notes", ""),
                )
            )
        except ValueError as exc:
            msg = f"{source}: invalid event CSV row {row_number} ({exc})."
            raise ValueError(msg) from exc
    if not events:
        msg = f"{source}: CSV must contain at least one data row."
        raise ValueError(msg)
    return tuple(events)
