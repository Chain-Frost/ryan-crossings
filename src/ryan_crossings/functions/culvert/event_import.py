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

    The discharge_m3s column uses m³/s. Supply discharge and discharge_unit
    together for an explicitly labelled flow, for example 1000 and L/s.
    """
    return parse_event_csv_bytes(Path(path).read_bytes(), source=path)


def parse_event_csv_bytes(raw: bytes, *, source: str | Path = "Event input") -> tuple[EventDefinition, ...]:
    """Parse the same CSV bytes that are fingerprinted in a run manifest."""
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
