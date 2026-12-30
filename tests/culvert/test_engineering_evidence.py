"""Independent checks through a solved crossing, design criteria and detailed export."""

import json
from pathlib import Path

import pytest
from culvert_solver import solve_crossing_hydraulics

from ryan_crossings.classes.culvert import (
    CandidateAssessment,
    CircularBarrelDefinition,
    CrossingDefinition,
    CulvertGroupDefinition,
    CulvertMaterialName,
    DesignCandidate,
    DesignCriteria,
    DesignResult,
    RoadwayDefinition,
    ScenarioResult,
)
from ryan_crossings.functions.culvert.adapter import build_solver_crossing
from ryan_crossings.functions.culvert.assessment import scenario_criterion_checks
from ryan_crossings.functions.culvert.export import export_design_result_json


@pytest.mark.parametrize(
    ("supplied_n", "expected_n", "basis"),
    [(None, 0.020, "mrwa_csp_table"), (0.027, 0.027, "user_override")],
)
def test_roadway_partition_and_criteria_in_saved_design(
    tmp_path: Path, supplied_n: float | None, expected_n: float, basis: str
) -> None:
    exported: list[tuple[float, float]] = []
    for offset in (0.0, 20.0):
        barrel = CircularBarrelDefinition(
            1200, 40, 10 + offset, 9.5 + offset, supplied_n, CulvertMaterialName.CORRUGATED_STEEL
        )
        crossing = CrossingDefinition(
            "CSP", (CulvertGroupDefinition("Pipe", barrel, 2),), RoadwayDefinition(11 + offset, 20, 1.6)
        )
        hydraulic = solve_crossing_hydraulics(build_solver_crossing(crossing), total_discharge=8, tailwater=10 + offset)
        result = ScenarioResult(crossing.name, "Design", hydraulic, crossing_definition=crossing)
        criteria = DesignCriteria(minimum_freeboard=0, maximum_roadway_discharge=0)
        checks = scenario_criterion_checks(result, crossing, criteria)
        reasons = tuple(check.failure_reason for check in checks if check.failure_reason is not None)
        assessment = CandidateAssessment(
            DesignCandidate("CSP", crossing), (result,), False, reasons, criterion_checks=checks
        )
        path = export_design_result_json(
            DesignResult((assessment,)), tmp_path / f"design-{offset}.json", criteria=criteria
        )
        report = json.loads(path.read_text())
        assert report["recommended_candidate"] is None
        assert report["design_criteria"]["maximum_roadway_discharge_m3s"] == 0
        record = report["assessments"][0]
        solved = record["scenario_results"][0]
        group = solved["group_results"][0]
        freeboard = 11 + offset - solved["headwater_elevation_m"]
        assert freeboard < 0
        # HDS-5 Eq. 3.9, constant-width free overtopping. Tailwater is below the crest.
        expected_road_q = 1.6 * 20 * (-freeboard) ** 1.5
        assert solved["roadway_discharge_m3s"] == pytest.approx(expected_road_q, rel=0, abs=1e-9)
        assert solved["culvert_discharge_m3s"] + solved["roadway_discharge_m3s"] == pytest.approx(8, rel=0, abs=1e-9)
        assert group["barrel_discharge_m3s"] * 2 == pytest.approx(solved["culvert_discharge_m3s"], rel=0, abs=1e-9)
        assert group["quantity"] == 2
        assert group["adopted_roughness_manning_n"] == expected_n
        assert group["roughness_selection_basis"] == basis
        if supplied_n is None:
            assert group["roughness_source"]["source_id"] == "MRWA-CULVERT-DESIGN-PROCEDURE-TABLE-2.2"
        assert record["crossing_definition"]["groups"][0]["barrel"]["roughness"] == supplied_n
        assert record["crossing_definition"]["roadway"]["crest_elevation_m"] == 11 + offset
        saved_checks = {check["criterion"]: check for check in record["criterion_checks"]}
        assert set(saved_checks) == {"require_resolved_result", "minimum_freeboard", "maximum_roadway_discharge"}
        for name, value, unit, operator in (
            ("minimum_freeboard", freeboard, "m", ">="),
            ("maximum_roadway_discharge", expected_road_q, "m3/s", "<="),
        ):
            check = saved_checks[name]
            assert check["measured_value"] == pytest.approx(value, rel=0, abs=1e-9)
            assert check["threshold"] == 0
            assert check["units"] == unit
            assert check["comparison"] == operator
            assert not check["passed"]
            assert check["failure_reason"]
        exported.append((solved["headwater_elevation_m"], solved["roadway_discharge_m3s"]))
    (base_headwater, base_roadway_q), (shifted_headwater, shifted_roadway_q) = exported
    assert shifted_headwater - base_headwater == pytest.approx(20, rel=0, abs=1e-9)
    assert shifted_roadway_q == pytest.approx(base_roadway_q, rel=0, abs=1e-9)


@pytest.mark.parametrize(
    ("discharge", "status", "warnings"),
    [(0.2, "valid", []), (0.6, "unresolved", ["control_transition_unresolved"])],
)
def test_transition_hold_survives_criteria_override_and_export(
    tmp_path: Path, discharge: float, status: str, warnings: list[str]
) -> None:
    # The overlap case uses 0.30 m3/s per barrel from ryan-culverts#50.
    barrel = CircularBarrelDefinition(1000, 25, 50, 49.5, 0.012)
    crossing = CrossingDefinition("Overlap", (CulvertGroupDefinition("Pipe", barrel, 2),))
    hydraulic = solve_crossing_hydraulics(build_solver_crossing(crossing), total_discharge=discharge, tailwater=50.4)
    result = ScenarioResult(crossing.name, "Design", hydraulic, crossing_definition=crossing)
    (default_check,) = scenario_criterion_checks(result, crossing, DesignCriteria())
    assert default_check.measured_value == status
    assert default_check.passed == (status == "valid")

    criteria = DesignCriteria(maximum_barrel_count=2, require_resolved_result=False)
    (count_check,) = scenario_criterion_checks(result, crossing, criteria)
    assert count_check.criterion == "maximum_barrel_count"
    assert count_check.passed
    assessment = CandidateAssessment(
        DesignCandidate("Overlap", crossing), (result,), True, criterion_checks=(count_check,)
    )
    path = export_design_result_json(DesignResult((assessment,)), tmp_path / "transition.json", criteria=criteria)
    record = json.loads(path.read_text())
    assert record["design_criteria"]["require_resolved_result"] is False
    saved = record["assessments"][0]
    assert saved["worst_status"] == status
    assert saved["scenario_results"][0]["warning_codes"] == warnings
    assert saved["scenario_results"][0]["roadway_discharge_m3s"] == 0
