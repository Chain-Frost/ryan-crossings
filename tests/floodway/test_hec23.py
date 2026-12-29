"""Regression tests for FHWA HEC-23 Volume II Design Guideline 5."""

from math import inf, nextafter

import pytest

from ryan_crossings.functions.floodway import (
    evaluate_hec23_overtopping_riprap,
    hec23_allowable_surface_depth,
    hec23_overtopping_riprap_d50,
)

_COMMON = {
    "unit_discharge": 0.186,
    "uniformity_coefficient": 2.1,
    "porosity": 0.45,
    "specific_gravity": 2.65,
    "angle_of_repose_degrees": 42.0,
}


def test_equation_5_2_matches_mild_and_steep_source_vectors() -> None:
    mild = hec23_overtopping_riprap_d50(
        unit_discharge=0.186,
        slope=0.20,
        uniformity_coefficient=2.1,
        specific_gravity=2.65,
        angle_of_repose_degrees=42.0,
    )
    steep = hec23_overtopping_riprap_d50(
        unit_discharge=0.186,
        slope=0.50,
        uniformity_coefficient=2.1,
        specific_gravity=2.65,
        angle_of_repose_degrees=42.0,
    )

    assert mild == pytest.approx(0.09416, rel=2e-3)
    assert steep == pytest.approx(0.2890, rel=2e-3)


def test_mild_slope_example_uses_selected_class_for_capacity_checks() -> None:
    result = evaluate_hec23_overtopping_riprap(
        **_COMMON,
        slope=0.20,
        selected_d50_m=0.15,
    )

    assert result.minimum_d50_m == pytest.approx(0.09416, rel=2e-3)
    assert result.selected_d50_m == pytest.approx(0.15)
    assert result.meets_minimum_d50
    assert result.is_sufficient
    assert result.interstitial_velocity_ms == pytest.approx(0.228, rel=0.01)
    assert result.average_interstitial_velocity_ms == pytest.approx(0.103, rel=0.01)
    assert result.all_flow_interstitial_depth_m == pytest.approx(1.81, rel=0.02)
    assert result.allowable_surface_depth_m == pytest.approx(0.069, rel=0.02)
    assert result.surface_unit_discharge_m2s == pytest.approx(0.172, rel=0.02)
    assert result.required_interstitial_unit_discharge_m2s == pytest.approx(0.0143, rel=0.03)
    assert result.two_d50_sufficient
    assert result.four_d50_sufficient
    assert result.recommended_thickness_m == pytest.approx(0.30)
    assert not result.requires_larger_gradation


def test_steep_slope_first_selected_class_requires_larger_gradation() -> None:
    result = evaluate_hec23_overtopping_riprap(
        **_COMMON,
        slope=0.50,
        selected_d50_m=0.3048,
    )

    assert result.minimum_d50_m == pytest.approx(0.289, rel=2e-3)
    assert result.meets_minimum_d50
    assert not result.is_sufficient
    assert result.interstitial_velocity_ms == pytest.approx(0.552, rel=0.02)
    assert result.average_interstitial_velocity_ms == pytest.approx(0.249, rel=0.02)
    assert result.all_flow_interstitial_depth_m == pytest.approx(0.748, rel=0.02)
    assert result.allowable_surface_depth_m is None
    assert not result.two_d50_sufficient
    assert result.four_d50_sufficient
    assert result.recommended_thickness_m is None
    assert result.requires_larger_gradation


def test_steep_slope_next_class_is_sufficient_at_two_d50() -> None:
    result = evaluate_hec23_overtopping_riprap(
        **_COMMON,
        slope=0.50,
        selected_d50_m=0.381,
    )

    assert result.meets_minimum_d50
    assert result.is_sufficient
    assert result.interstitial_velocity_ms == pytest.approx(0.618, rel=0.02)
    assert result.average_interstitial_velocity_ms == pytest.approx(0.278, rel=0.02)
    assert result.all_flow_interstitial_depth_m == pytest.approx(0.669, rel=0.02)
    assert result.two_d50_sufficient
    assert result.four_d50_sufficient
    assert result.recommended_thickness_m == pytest.approx(0.762)
    assert not result.requires_larger_gradation


def test_selected_gradation_smaller_than_equation_5_2_minimum_is_failed_design_check() -> None:
    result = evaluate_hec23_overtopping_riprap(
        **_COMMON,
        slope=0.20,
        selected_d50_m=0.05,
    )

    assert not result.meets_minimum_d50
    assert not result.is_sufficient
    assert result.requires_larger_gradation
    assert result.recommended_thickness_m is None
    assert result.minimum_d50_m == pytest.approx(0.09416, rel=2e-3)


@pytest.mark.parametrize(
    ("slope", "allows_surface_flow"),
    [
        pytest.param(nextafter(0.25, 0.0), True, id="immediately-below"),
        pytest.param(0.25, False, id="exactly-at"),
        pytest.param(nextafter(0.25, inf), False, id="immediately-above"),
    ],
)
def test_surface_flow_applicability_at_one_in_four(slope: float, allows_surface_flow: bool) -> None:
    result = evaluate_hec23_overtopping_riprap(**_COMMON, slope=slope, selected_d50_m=0.15)
    depth_args = {"d50_m": 0.15, "slope": slope, "specific_gravity": 2.65, "angle_of_repose_degrees": 42.0}

    assert result.minimum_d50_m == pytest.approx(0.11294359, rel=1e-6)
    assert result.meets_minimum_d50
    assert not result.two_d50_sufficient
    assert result.surface_unit_discharge_m2s + result.required_interstitial_unit_discharge_m2s == pytest.approx(0.186)
    if allows_surface_flow:
        # DG5 Equations 5.1 and 5.3 with SI Manning flow give these boundary values.
        assert hec23_allowable_surface_depth(**depth_args) == pytest.approx(0.05513814, rel=1e-6)
        assert result.allowable_surface_depth_m == pytest.approx(0.05513814, rel=1e-6)
        assert result.surface_unit_discharge_m2s == pytest.approx(0.13234515, rel=1e-6)
        assert result.four_d50_sufficient
        assert result.recommended_thickness_m == pytest.approx(0.45989686, rel=1e-6)
        assert not result.requires_larger_gradation
    else:
        with pytest.raises(ValueError, match=r"less than 0\.25"):
            hec23_allowable_surface_depth(**depth_args)
        assert result.allowable_surface_depth_m is None
        assert result.surface_unit_discharge_m2s == 0.0
        assert result.required_interstitial_unit_discharge_m2s == 0.186
        assert result.required_interstitial_thickness_m == result.all_flow_interstitial_depth_m
        assert result.recommended_thickness_m is None
        assert result.requires_larger_gradation
