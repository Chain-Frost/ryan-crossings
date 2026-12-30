"""Tests for ryan_crossings.functions.culvert.run_hy8_bridge."""

# Unit tests intentionally exercise the implementation helpers under test.
# pyright: reportPrivateUsage=false

from dataclasses import replace
from math import isclose
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from run_hy8 import Hy8FileWriter, RoadwayShape, UnitSystem, load_project_from_hy8

from ryan_crossings.functions.culvert import run_hy8_bridge


class TestRecordParsing:
    def test_from_mapping_valid(self) -> None:
        """Test parsing a valid row."""
        row = {
            "trim_runcode": "Run1",
            "internalName": "Int1",
            "Chan ID": "Chan1",
            "Q": 10.0,
            "DS_h": 5.0,
            "DS Invert": 2.0,
            "US Invert": 3.0,
            "Height": 1.5,
            "Length": 20.0,
            "Flags": "C",
            "DS Obvert": 3.5,
            "US Obvert": 4.5,
            "US_h": 6.0,
            "V": 2.0,
            "pSlope": 1.0,
            "pBlockage": 0.0,
            "n or Cd": 0.013,
            "Area_Culv": 2.25,
        }
        record = run_hy8_bridge.CulvertMaximumRecord.from_mapping(row, row_index=1)
        assert record is not None
        assert record.trim_runcode == "Run1"
        assert record.flow_q == 10.0
        assert record.height == 1.5
        assert record.flag == "C"

    def test_from_mapping_missing_required(self) -> None:
        """Test parsing a row with missing required fields."""
        row = {
            "trim_runcode": "Run1",
        }
        record = run_hy8_bridge.CulvertMaximumRecord.from_mapping(row, row_index=1)
        assert record is None


class TestBridgeLogic:
    @pytest.fixture
    def sample_record(self) -> run_hy8_bridge.CulvertMaximumRecord:
        return run_hy8_bridge.CulvertMaximumRecord(
            row_index=1,
            trim_runcode="Run1",
            internal_name="Int1",
            chan_id="Chan1",
            flow_q=10.0,
            ds_headwater=5.0,
            ds_invert=2.0,
            us_invert=3.0,
            height=1.5,
            length=20.0,
            flag="C",
            mannings_n=0.013,
        )

    @patch("ryan_crossings.functions.culvert.run_hy8_bridge.CulvertCrossing")
    def test_build_crossing_from_record(
        self,
        mock_crossing_cls: MagicMock,
        sample_record: run_hy8_bridge.CulvertMaximumRecord,
    ) -> None:
        """Test building a crossing object."""
        mock_crossing = MagicMock()
        mock_crossing_cls.return_value = mock_crossing

        res = run_hy8_bridge.build_crossing_from_record(sample_record)

        assert res == mock_crossing
        mock_crossing_cls.assert_called_once()
        # Check if properties were set
        assert mock_crossing.flow is not None
        assert mock_crossing.tailwater is not None
        assert len(mock_crossing.culverts) == 1

    @patch("ryan_crossings.functions.culvert.run_hy8_bridge.build_crossing_from_record")
    @patch.object(run_hy8_bridge.CulvertMaximumRecord, "from_mapping")
    def test_maximums_dataframe_to_crossings(
        self,
        mock_from_mapping: MagicMock,
        mock_build_crossing: MagicMock,
        sample_record: run_hy8_bridge.CulvertMaximumRecord,
    ) -> None:
        maximums = pd.DataFrame([{"Q": 10.0}, {"Q": None}], index=[10, 11])
        expected_crossing = MagicMock()
        mock_from_mapping.side_effect = [sample_record, None]
        mock_build_crossing.return_value = expected_crossing

        crossings = run_hy8_bridge.maximums_dataframe_to_crossings(maximums)

        assert crossings == [expected_crossing]
        assert mock_from_mapping.call_count == 2
        assert mock_from_mapping.call_args_list[0].kwargs["row_index"] == 10
        assert mock_from_mapping.call_args_list[1].kwargs["row_index"] == 11
        mock_build_crossing.assert_called_once_with(
            sample_record,
            options=run_hy8_bridge.Hy8CulvertOptions(),
        )


class TestHelpers:
    def test_resolve_crossing_name(self) -> None:
        record = MagicMock()
        record.internal_name = "Int1"
        record.chan_id = "Chan1"
        record.trim_runcode = "Run1"
        options = run_hy8_bridge.Hy8CulvertOptions()

        name = run_hy8_bridge._resolve_crossing_name(record, options)
        assert name == "Int1_Chan1"

    def test_build_flow(self) -> None:
        record = MagicMock()
        record.flow_q = 10.0
        options = run_hy8_bridge.Hy8CulvertOptions()

        flow = run_hy8_bridge._build_flow(record, options)
        assert flow.design >= 10.0


@pytest.mark.parametrize(
    ("options", "builder_width", "width", "crest", "width_note"),
    [
        (run_hy8_bridge.Hy8CulvertOptions(), None, 9.0, 6.5, "road width=assumed (9.0 m)"),
        (
            run_hy8_bridge.Hy8CulvertOptions(roadway_width_multiplier=1.0, roadway_crest_offset=2.0),
            None,
            5.0,
            8.0,
            "road width=assumed (5.0 m), requested 1.5 m, minimum 5.0 m applied",
        ),
        (
            run_hy8_bridge.Hy8CulvertOptions(roadway_crest_builder=lambda _record, _options: 20.0),
            12.0,
            12.0,
            20.0,
            "road width=override (12.0 m)",
        ),
        (
            run_hy8_bridge.Hy8CulvertOptions(roadway_crest_builder=lambda _record, _options: 20.0),
            3.0,
            5.0,
            20.0,
            "road width=override (5.0 m), requested 3.0 m, minimum 5.0 m applied",
        ),
    ],
)
def test_maximums_project_constant_roadway_roundtrip(
    tmp_path: Path,
    options: run_hy8_bridge.Hy8CulvertOptions,
    builder_width: float | None,
    width: float,
    crest: float,
    width_note: str,
) -> None:
    """Use the actual published HY-8 model, writer and reader without executing HY-8."""
    maximums = pd.DataFrame(
        [
            {
                "internalName": "Scenario",
                "Chan ID": "Culvert1",
                "Q": 2.0,
                "DS_h": 5.0,
                "DS Invert": 2.0,
                "US Invert": 3.0,
                "US_h": 6.0,
                "Height": 1.5,
                "Length": 20.0,
                "Flags": "C",
                "n or Cd": 0.013,
            }
        ]
    )
    width_builder = None if builder_width is None else MagicMock(return_value=builder_width)
    options = replace(options, roadway_width_builder=width_builder)
    project = run_hy8_bridge.maximums_dataframe_to_project(maximums, project_title="Roadway test", options=options)
    if width_builder is not None:
        width_builder.assert_called_once()
    assert len(project.crossings) == 1
    roadway = project.crossings[0].roadway
    assert roadway.shape == RoadwayShape.CONSTANT
    assert roadway.width == width
    assert roadway.stations == [-width / 2, width / 2]
    assert roadway.elevations == [crest, crest]
    project.assert_valid()

    path = Hy8FileWriter(project).write(tmp_path / "roadway.hy8")
    reloaded = load_project_from_hy8(path)
    reloaded.assert_valid()
    saved = reloaded.crossings[0].roadway
    assert saved.shape == RoadwayShape.CONSTANT
    notes = reloaded.crossings[0].notes
    origin = "override" if options.roadway_crest_builder else "assumed"
    assert f"crest={origin} ({crest} m)" in notes
    assert width_note in notes.split("; ")
    assert "pBlockage=unknown, assumed zero" in notes
    assert isclose(saved.width, width, rel_tol=0, abs_tol=2e-7)
    assert all(isclose(x, y, rel_tol=0, abs_tol=2e-7) for x, y in zip(saved.stations, roadway.stations, strict=True))
    assert all(
        isclose(x, y, rel_tol=0, abs_tol=2e-7) for x, y in zip(saved.elevations, roadway.elevations, strict=True)
    )


def _box(**overrides: object) -> dict[str, object]:
    return {
        "internalName": "EXG_1pc",
        "Chan ID": "Box1",
        "Q": 0.001,
        "DS_h": 0.0,
        "DS Invert": 0.0,
        "US Invert": 0.2,
        "Height": 1.2,
        "Length": 30.0,
        "Type": "R",
        "Flags": "Other",
        "Diam_Width": 3.0,
        "Num_barrels": 2.0,
        "n or Cd": 0.013,
        "pBlockage": 0,
        **overrides,
    }


def test_maximums_display_units_do_not_change_si_authoring(tmp_path: Path) -> None:
    maximums = pd.DataFrame([_box()])
    projects = [
        run_hy8_bridge.maximums_dataframe_to_project(
            maximums, project_title="Display test", options=run_hy8_bridge.Hy8CulvertOptions(display_units=display)
        )
        for display in (None, UnitSystem.SI, UnitSystem.ENGLISH)
    ]
    texts: list[list[str]] = []
    for index, project in enumerate(projects):
        assert project.units is UnitSystem.SI
        path = Hy8FileWriter(project).write(tmp_path / f"display-{index}.hy8")
        saved = load_project_from_hy8(path, preserve_display_units=True)
        assert saved.units is UnitSystem.SI
        assert saved.display_units is project.effective_display_units
        assert saved.crossings[0].flow.design == pytest.approx(0.001, abs=2e-8)
        assert saved.crossings[0].culverts[0].span == pytest.approx(3.0, abs=2e-7)
        texts.append([line for line in path.read_text().splitlines() if not line.startswith(("UNITS", "PROJDATE"))])
    assert texts[0] == texts[1] == texts[2]

    with pytest.raises(ValueError, match="requires SI units"):
        run_hy8_bridge.maximums_dataframe_to_project(
            maximums, project_title="Invalid", options=run_hy8_bridge.Hy8CulvertOptions(units=UnitSystem.ENGLISH)
        )


def test_box_geometry_small_design_flow_and_notes_round_trip(tmp_path: Path) -> None:
    project = run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([_box()]), project_title="Test")
    assert project.crossings[0].flow.design == 0.001
    path = Hy8FileWriter(project).write(tmp_path / "box.hy8")
    stored = load_project_from_hy8(path)
    stored.assert_valid()
    crossing = stored.crossings[0]
    assert isclose(crossing.flow.design, 0.001, abs_tol=2e-8)
    assert crossing.tailwater.invert_elevation == crossing.tailwater.constant_elevation == 0
    barrel = crossing.culverts[0]
    assert isclose(barrel.span, 3.0, abs_tol=2e-7)
    assert isclose(barrel.rise, 1.2, abs_tol=2e-7)
    assert isclose(barrel.outlet_invert_station, 30.0, abs_tol=2e-7)
    assert barrel.number_of_barrels == 2
    assert barrel.manning_n_top == 0.013
    assert "internalName=EXG_1pc" in crossing.notes
    assert "material=CONCRETE (configured default)" in crossing.notes
    assert "barrels=2 (source)" in crossing.notes
    assert "pBlockage=0" in crossing.notes
    assert "Q=0.001 m3/s (design)" in crossing.notes


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("Length", None),
        ("Length", 0),
        ("Length", float("inf")),
        ("US Invert", -99999),
        ("DS_h", -1),
        ("Q", float("inf")),
        ("Q", 1e-10),
        ("Diam_Width", None),
        ("Width", 4),
        ("Type", "X"),
        ("Material", "unknown"),
        ("Inlet Configuration", "unknown"),
        ("Num_barrels", 1.5),
        ("Num_barrels", 0),
        ("Num_barrels", "bad"),
        ("n or Cd", -1),
        ("pBlockage", 25),
        ("pBlockage", "category"),
    ],
)
def test_project_refuses_incomplete_or_unrepresentable_rows(key: str, value: object) -> None:
    bad = _box(**{"Chan ID": "Bad", key: value})
    with pytest.raises(ValueError):
        run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([_box(), bad]), project_title="Test")


def test_explicit_circle_material_inlet_and_default_roughness() -> None:
    row = _box(
        Type="C",
        Diam_Width=1.2,
        Material="RCP",
        **{"n or Cd": None, "Inlet Configuration": "grooved-end-projecting"},
    )
    project = run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([row]), project_title="Test")
    crossing = project.crossings[0]
    assert "material=CONCRETE (source)" in crossing.notes
    assert "inlet=grooved-end-projecting (source)" in crossing.notes
    assert "(HY-8 default)" in crossing.notes


def test_explicit_width_alias_and_unambiguous_area_count() -> None:
    row = _box(Diam_Width=None, Width=3.0, Num_barrels=None, Area_Culv=10.8)
    project = run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([row]), project_title="Test")
    assert project.crossings[0].culverts[0].number_of_barrels == 3
    assert "barrels=3 (derived Area_Culv)" in project.crossings[0].notes
    row["Area_Culv"] = 9
    with pytest.raises(ValueError, match="ambiguous Area_Culv"):
        run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([row]), project_title="Test")


def test_project_rejects_ambiguous_names() -> None:
    with pytest.raises(ValueError, match="Duplicate HY-8 crossing"):
        run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([_box(), _box()]), project_title="Test")


def test_custom_range_cannot_collapse_at_card_precision() -> None:
    options = run_hy8_bridge.Hy8CulvertOptions(
        flow_builder=lambda _record, _options: run_hy8_bridge.FlowDefinition(
            method=run_hy8_bridge.FlowMethod.MIN_DESIGN_MAX,
            minimum=0.0,
            design=1e-10,
            maximum=0.1,
        )
    )
    with pytest.raises(ValueError, match=r"Box1.*HY-8 file precision"):
        run_hy8_bridge.maximums_dataframe_to_project(pd.DataFrame([_box()]), project_title="Test", options=options)


def test_custom_user_defined_values_are_not_min_design_max() -> None:
    options = run_hy8_bridge.Hy8CulvertOptions(
        flow_builder=lambda _record, _options: run_hy8_bridge.FlowDefinition(
            method=run_hy8_bridge.FlowMethod.USER_DEFINED,
            user_values=[0.001, 0.005],
        )
    )
    project = run_hy8_bridge.maximums_dataframe_to_project(
        pd.DataFrame([_box()]), project_title="Test", options=options
    )
    assert project.crossings[0].flow.sequence() == [0.001, 0.005]
