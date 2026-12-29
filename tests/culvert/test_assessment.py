"""Criterion evidence from fixed hydraulic results and crossing geometry."""

from math import nextafter

import pytest
from culvert_solver import CrossingHydraulicResult

from ryan_crossings.classes.culvert import (
    CircularBarrelDefinition,
    CrossingDefinition,
    CulvertGroupDefinition,
    DesignCriteria,
    DesignCriterionCheck,
    RectangularBarrelDefinition,
    RoadwayDefinition,
    ScenarioResult,
)
from ryan_crossings.functions.culvert.assessment import assess_scenario, scenario_criterion_checks

_BOX = CulvertGroupDefinition("Box", RectangularBarrelDefinition(1200, 1000, 40, 10, 9.5, 0.015))
_PIPE = CulvertGroupDefinition("Pipe", CircularBarrelDefinition(750, 40, 10.25, 9.75, 0.013), 2)


@pytest.mark.parametrize(
    ("headwater", "depth", "ratio", "freeboard"),
    [
        pytest.param(10.5, 0.5, 0.5, 2.5, id="box-governs-ratio"),
        pytest.param(12.0, 2.0, 7 / 3, 1.0, id="pipe-governs-ratio"),
    ],
)
def test_criterion_evidence_for_mixed_geometry(headwater: float, depth: float, ratio: float, freeboard: float) -> None:
    crossing = CrossingDefinition("Mixed", (_PIPE, _BOX), roadway=RoadwayDefinition(13, 20, 1.7))
    hydraulic = CrossingHydraulicResult(
        headwater_elevation=headwater, total_discharge=0.0, tailwater_elevation=headwater, group_results=()
    )
    result = ScenarioResult(crossing.name, "Design", hydraulic)
    elevation_limit = nextafter(headwater, 0.0)
    criteria = DesignCriteria(
        maximum_barrel_count=3,
        maximum_total_structure_width=2.7,
        maximum_headwater_elevation=elevation_limit,
        maximum_headwater_depth=depth,
        maximum_headwater_ratio=ratio,
        minimum_freeboard=freeboard,
        maximum_outlet_velocity=0.0,
        maximum_roadway_discharge=0.0,
    )
    reason = f"Design: headwater elevation {headwater:.3f} m exceeds {elevation_limit:.3f} m"

    checks = scenario_criterion_checks(result, crossing, criteria)

    assert checks == (
        DesignCriterionCheck("Design", "maximum_barrel_count", 3, 3, "<="),
        DesignCriterionCheck("Design", "maximum_total_structure_width", 2.7, 2.7, "<=", "m"),
        DesignCriterionCheck("Design", "require_resolved_result", "valid", "unresolved", "!="),
        DesignCriterionCheck("Design", "maximum_headwater_elevation", headwater, elevation_limit, "<=", "m", reason),
        DesignCriterionCheck("Design", "maximum_headwater_depth", depth, depth, "<=", "m"),
        DesignCriterionCheck("Design", "maximum_headwater_ratio", ratio, ratio, "<="),
        DesignCriterionCheck("Design", "minimum_freeboard", freeboard, freeboard, ">=", "m"),
        DesignCriterionCheck("Design", "maximum_outlet_velocity", 0.0, 0.0, "<=", "m/s"),
        DesignCriterionCheck("Design", "maximum_roadway_discharge", 0.0, 0.0, "<=", "m3/s"),
    )
    assert [check.criterion for check in checks if not check.passed] == ["maximum_headwater_elevation"]
    assert assess_scenario(result, crossing, criteria) == (reason,)


def test_freeboard_without_crest_retains_missing_measurement() -> None:
    crossing = CrossingDefinition("No Crest", (_BOX,))
    hydraulic = CrossingHydraulicResult(
        headwater_elevation=10.5, total_discharge=0.0, tailwater_elevation=10.5, group_results=()
    )
    result = ScenarioResult(crossing.name, "Design", hydraulic)
    criteria = DesignCriteria(minimum_freeboard=0.0, require_resolved_result=False)
    reason = "Design: minimum freeboard criterion requires a roadway crest"

    (check,) = scenario_criterion_checks(result, crossing, criteria)

    assert check == DesignCriterionCheck("Design", "minimum_freeboard", None, 0.0, ">=", "m", reason)
    assert not check.passed
    assert assess_scenario(result, crossing, criteria) == (reason,)
