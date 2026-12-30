"""Culvert geometry, roughness provenance and input validation."""

import json
from dataclasses import replace
from math import pi
from pathlib import Path

import pytest
from culvert_solver import CspCorrugation, EntranceLossCoefficient, InvalidInputError, SourceReference

from ryan_crossings.classes.culvert import (
    CircularBarrelDefinition,
    CrossingDefinition,
    CulvertGroupDefinition,
    CulvertMaterialName,
    CulvertProject,
    HorizontalEllipseBarrelDefinition,
    RectangularBarrelDefinition,
    Scenario,
)
from ryan_crossings.functions.culvert.adapter import build_solver_barrel
from ryan_crossings.functions.culvert.config import export_project_json, load_project_json
from ryan_crossings.functions.culvert.event_import import load_event_csv, parse_event_csv_bytes


def _definition() -> HorizontalEllipseBarrelDefinition:
    return HorizontalEllipseBarrelDefinition(
        span_mm=2000,
        rise_mm=1000,
        length=20,
        inlet_invert=1,
        outlet_invert=0.8,
        roughness=0.013,
        physical_inlet="square_edge_headwall",
    )


def test_ellipse_geometry_and_source_values() -> None:
    barrel = build_solver_barrel(_definition())
    assert barrel.geometry.area_full == pytest.approx(pi / 2)
    assert barrel.geometry.rise == 1
    inlet = barrel.inlet_coefficients
    assert inlet is not None
    # FHWA HDS-5 (2012), Table A.2, Chart 29 Scale 1; not circular coefficients.
    assert (inlet.chart, inlet.scale, inlet.k, inlet.m, inlet.c, inlet.y) == (29, 1, 0.01, 2, 0.0398, 0.67)
    assert inlet.reference.source_id == "FHWA-HDS5-2012-TABLE-A2"
    loss = barrel.entrance_loss_coefficient
    assert isinstance(loss, EntranceLossCoefficient)
    assert loss.ke == 0.5
    assert loss.reference.source_id == "FHWA-HDS5-2012-TABLE-C2"


@pytest.mark.parametrize(
    "material",
    [CulvertMaterialName.CORRUGATED_STEEL, CulvertMaterialName.SMOOTH_HDPE, CulvertMaterialName.CONCRETE_BOX],
)
def test_ellipse_rejects_unsupported_material(material: CulvertMaterialName) -> None:
    with pytest.raises(ValueError, match="concrete_pipe"):
        replace(_definition(), material=material)


@pytest.mark.parametrize(("span", "rise"), [(1000, 2000), (1000, 1000), (float("nan"), 1000), (2000, 0)])
def test_ellipse_rejects_invalid_axes(span: float, rise: float) -> None:
    with pytest.raises(ValueError):
        replace(_definition(), span_mm=span, rise_mm=rise)


@pytest.mark.parametrize("inlet", ["", "groove_end", "projecting"])
def test_ellipse_requires_explicit_supported_inlet(inlet: str) -> None:
    with pytest.raises(ValueError, match="physical_inlet"):
        replace(_definition(), physical_inlet=inlet)


def test_project_rejects_missing_inlet(tmp_path: Path) -> None:
    crossing = CrossingDefinition("Ellipse", (CulvertGroupDefinition("Concrete", _definition()),))
    project = CulvertProject("Ellipse", (crossing,), (Scenario("Design", 1, 0.8),))
    path = export_project_json(project, tmp_path / "project.json")
    payload = json.loads(path.read_text())
    del payload["crossings"][0]["groups"][0]["barrel"]["physical_inlet"]
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="physical_inlet"):
        load_project_json(path)


def test_csp_roughness_default_and_override() -> None:
    definition = CircularBarrelDefinition(
        diameter_mm=1200,
        length=40,
        inlet_invert=10,
        outlet_invert=9.5,
        material=CulvertMaterialName.CORRUGATED_STEEL,
    )
    automatic = build_solver_barrel(definition)
    assert automatic.roughness == pytest.approx(0.020)
    assert automatic.roughness_source is not None
    assert automatic.roughness_notices
    assert build_solver_barrel(replace(definition, diameter_mm=900)).roughness == pytest.approx(0.018)
    assert build_solver_barrel(
        replace(definition, csp_corrugation=CspCorrugation.PITCH_75_DEPTH_25)
    ).roughness == pytest.approx(0.023)

    source = SourceReference("project", "Manufacturer data", "1", "Table 1", None, "Project pipe")
    explicit = build_solver_barrel(replace(definition, roughness=0.031, roughness_source=source))
    assert explicit.roughness == pytest.approx(0.031)
    assert explicit.roughness_source == source
    assert explicit.roughness_selection_basis.value == "user_override"

    unsupported = replace(definition, diameter_mm=1000)
    with pytest.raises(InvalidInputError):
        build_solver_barrel(unsupported)
    assert build_solver_barrel(replace(unsupported, allow_documented_fallback=True)).roughness == pytest.approx(0.024)


def test_explicit_box_and_elliptical_roughness_sources_are_retained() -> None:
    source = SourceReference("project", "Manufacturer data", "1", "Table 1", None, "Project culvert")
    for definition in (
        RectangularBarrelDefinition(1200, 900, 30, 10, 9.5, 0.015, roughness_source=source),
        HorizontalEllipseBarrelDefinition(
            1200, 900, 30, 10, 9.5, 0.015, "square_edge_headwall", roughness_source=source
        ),
    ):
        barrel = build_solver_barrel(definition)
        assert barrel.roughness == pytest.approx(0.015)
        assert barrel.roughness_source == source
        assert barrel.roughness_selection_basis.value == "user_override"


def test_event_csv_converts_declared_discharge_and_keeps_evidence() -> None:
    (canonical,) = parse_event_csv_bytes(b"name,discharge_m3s,source,notes\nDesign,1,Study,reviewed\n")
    (converted,) = parse_event_csv_bytes(
        b"name,discharge,discharge_unit,source,notes\nDesign,1000,L/s,Study,reviewed\n"
    )
    assert converted == canonical
    assert converted.discharge_m3s == 1
    assert canonical.discharge_declaration is None
    declaration = converted.discharge_declaration
    assert declaration is not None
    assert declaration.supplied is not None
    assert (declaration.value, declaration.unit) == (1, "m³/s")
    assert (declaration.supplied.value, declaration.supplied.unit) == (1000, "L/s")


@pytest.mark.parametrize(
    ("fields", "values", "message"),
    [
        ("discharge,discharge_unit", "1000,", "must be supplied together"),
        ("discharge,discharge_unit", ",L/s", "must be supplied together"),
        ("discharge,discharge_unit", "1000,m²/s", "Incompatible units"),
        ("discharge,discharge_unit", "1000,m³", "Incompatible units"),
        ("discharge_m3s,discharge_unit", "1,L/s", "Use either"),
        ("discharge_m3s,discharge,discharge_unit", "1,1000,L/s", "Use either"),
    ],
)
def test_event_csv_rejects_incomplete_or_conflicting_discharge(fields: str, values: str, message: str) -> None:
    data = f"name,{fields}\nDesign,{values}\n".encode()
    with pytest.raises(ValueError, match=rf"invalid event CSV row 2.*{message}"):
        parse_event_csv_bytes(data)


def test_import_reports_invalid_row_number(tmp_path: Path) -> None:
    path = tmp_path / "events.csv"
    path.write_text("name,discharge_m3s,target_headwater_elevation_m\nBad,2,11\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"events\.csv: invalid event CSV row 2"):
        load_event_csv(path)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("name,discharge_m3s,discharge_m3s\nQ1,100,1\n", r"duplicate CSV header.*discharge_m3s"),
        ("name,discharge_m3s\nQ1,100,1\n", r"CSV row 2 expected 2 columns, found 3"),
        ("name,discharge_m3s\nQ1\n", r"CSV row 2 expected 2 columns, found 1"),
        ('name,discharge_m3s\n"Q1,100\n', r"invalid CSV row 2"),
        ('name,discharge_m3s\n"Q1\n(combined)",100\n\nQ2\n', r"CSV row 5 expected 2 columns, found 1"),
    ],
)
def test_event_csv_rejects_ambiguous_structure(tmp_path: Path, content: str, message: str) -> None:
    path = tmp_path / "source-events.csv"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=rf"source-events\.csv: {message}"):
        load_event_csv(path)


@pytest.mark.parametrize(
    "zone",
    [
        {"zone": "B", "slope_unit": "m/km"},
        {"zone": "B", "slope": 30, "slope_unit": "m³/s"},
        {"zone": "B", "slope": 30, "slope_unit": None},
        {"zone": "B", "slope": 30, "slope_units": "m/km"},
    ],
)
def test_config_rejects_incomplete_incompatible_or_unknown_keys(tmp_path: Path, zone: dict[str, object]) -> None:
    from ryan_crossings.functions.floodway import load_floodway_formation

    source = tmp_path / "invalid.json"
    source.write_text(json.dumps({"schema_version": 1, "name": "Test", "zones": [zone]}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_floodway_formation(source)
