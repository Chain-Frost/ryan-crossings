"""Focused tests for the initial floodway hydraulic-demand primitives."""

from math import sqrt

import pytest

from ryan_crossings.classes.floodway import FloodwayApplicabilityStatus, FloodwayZone
from ryan_crossings.functions.floodway import (
    build_zone_demand,
    calculate_mrwa_submerged_pavement_velocity,
    calculate_mrwa_surface_velocity,
    dynamic_pressure,
    froude_number_rectangular,
    momentum_flux_per_width,
    mrwa_appendix_submergence_reached,
    mrwa_figure_4_6_k,
    mrwa_simplified_free_flow_applicable,
    mrwa_specific_energy,
    mrwa_steady_state_velocity,
    mrwa_transition_submergence_ratio,
    rectangular_critical_depth,
    velocity_head,
)


def test_mrwa_equation_4_and_6_are_recomputed_directly() -> None:
    unit_discharge = 2.5
    slope = 0.05
    roughness = 0.03

    velocity = mrwa_steady_state_velocity(unit_discharge, slope, roughness)
    expected_velocity = ((1.0 / roughness) * unit_discharge ** (2.0 / 3.0) * slope**0.5) ** (3.0 / 5.0)

    assert velocity == pytest.approx(expected_velocity)
    assert mrwa_specific_energy(unit_discharge, velocity) == pytest.approx(
        velocity**2 / (2.0 * 9.80665) + unit_discharge / velocity
    )


@pytest.mark.parametrize(
    ("delta_p_over_head", "graph_k"),
    [
        (0.104, 3.50),
        (0.150, 3.70),
        (0.307, 4.20),
        (0.318, 4.25),
    ],
)
def test_figure_4_6_reconstruction_matches_published_worked_example_graph_reads(
    delta_p_over_head: float,
    graph_k: float,
) -> None:
    assert mrwa_figure_4_6_k(delta_p_over_head) == pytest.approx(graph_k, abs=0.03)


def test_figure_4_6_reconstruction_rejects_extrapolation() -> None:
    with pytest.raises(ValueError, match=r"outside the MRWA Figure 4\.6 domain"):
        mrwa_figure_4_6_k(1.81)


def test_figure_4_5_digitisation_matches_worked_example_transition_anchors() -> None:
    assert mrwa_transition_submergence_ratio(0.10) == pytest.approx(0.60)
    assert mrwa_transition_submergence_ratio(1.48 / 9.0) == pytest.approx(0.673, abs=0.01)


def test_figure_4_5_digitisation_rejects_extrapolation() -> None:
    with pytest.raises(ValueError, match=r"outside the digitised MRWA Figure 4\.5 domain"):
        mrwa_transition_submergence_ratio(0.21)


def test_mrwa_velocity_rejects_zero_slope_with_positive_flow_explicitly() -> None:
    with pytest.raises(ValueError, match="zero slope"):
        calculate_mrwa_surface_velocity(
            zone=FloodwayZone.PAVEMENT,
            unit_discharge=1.0,
            slope=0.0,
            roughness=0.015,
        )


def test_mrwa_velocity_requires_source_data_before_equation_7_is_claimed() -> None:
    result = calculate_mrwa_surface_velocity(
        zone=FloodwayZone.DOWNSTREAM_BATTER,
        unit_discharge=3.0,
        slope=0.1,
        roughness=0.05,
    )

    assert result.maximum_attainable_velocity is None
    assert result.applicability is FloodwayApplicabilityStatus.SOURCE_DATA_REQUIRED
    assert result.adopted_velocity == result.steady_state_velocity


def test_mrwa_velocity_uses_lesser_of_steady_and_maximum_attainable() -> None:
    result = calculate_mrwa_surface_velocity(
        zone=FloodwayZone.DOWNSTREAM_BATTER,
        unit_discharge=3.0,
        slope=0.1,
        roughness=0.05,
        total_head=1.2,
        coefficient_k=3.5,
    )

    assert result.maximum_attainable_velocity == pytest.approx(3.5 * 1.2**0.5)
    assert result.maximum_attainable_velocity is not None
    assert result.adopted_velocity == min(result.steady_state_velocity, result.maximum_attainable_velocity)
    assert result.applicability is FloodwayApplicabilityStatus.LEGACY_REPRODUCTION


def test_mrwa_velocity_can_reconstruct_figure_4_6_from_head_drop() -> None:
    result = calculate_mrwa_surface_velocity(
        zone=FloodwayZone.DOWNSTREAM_BATTER,
        unit_discharge=1.443,
        slope=1.0 / 3.0,
        roughness=0.04,
        total_head=0.90,
        delta_p=0.135,
    )

    assert result.coefficient_k == pytest.approx(3.70, abs=0.03)
    assert result.maximum_attainable_velocity == pytest.approx(3.51, abs=0.03)
    assert result.adopted_velocity == pytest.approx(3.51, abs=0.03)
    assert result.applicability is FloodwayApplicabilityStatus.LEGACY_REPRODUCTION


def test_physical_demands_remain_separate_quantities() -> None:
    result = calculate_mrwa_surface_velocity(
        zone=FloodwayZone.PAVEMENT,
        unit_discharge=2.0,
        slope=0.02,
        roughness=0.016,
        total_head=1.0,
        coefficient_k=4.0,
    )
    demand = build_zone_demand(result)

    assert demand.dynamic_pressure_pa == pytest.approx(dynamic_pressure(demand.velocity))
    assert demand.momentum_flux_per_width_npm == pytest.approx(momentum_flux_per_width(2.0, demand.velocity))
    assert demand.depth_m == pytest.approx(2.0 / demand.velocity)
    assert demand.froude_number is not None
    assert demand.velocity_head_m == pytest.approx(demand.velocity**2 / (2.0 * 9.80665))
    # Different physical dimensions can have the same numerical value.
    assert demand.source_id == result.source_id


def test_rectangular_critical_depth_is_diagnostic_primitive() -> None:
    assert rectangular_critical_depth(0.0) == 0.0
    assert rectangular_critical_depth(2.0) == pytest.approx((4.0 / 9.80665) ** (1.0 / 3.0))


@pytest.mark.parametrize(("expected_depth_m", "gravity_ms2"), [(0.5, 9.80665), (2.0, 12.0)])
def test_rectangular_specific_energy_has_critical_minimum(expected_depth_m: float, gravity_ms2: float) -> None:
    # At critical flow the mean velocity equals the long-wave speed.
    unit_discharge = expected_depth_m * sqrt(gravity_ms2 * expected_depth_m)
    critical_depth = rectangular_critical_depth(unit_discharge, gravity=gravity_ms2)
    critical_velocity = unit_discharge / critical_depth

    assert critical_depth == pytest.approx(expected_depth_m, rel=1e-12)
    assert froude_number_rectangular(critical_velocity, critical_depth, gravity=gravity_ms2) == pytest.approx(1.0)
    assert velocity_head(critical_velocity, gravity=gravity_ms2) == pytest.approx(expected_depth_m / 2.0)

    shallow = mrwa_specific_energy(unit_discharge, 2.0 * critical_velocity, gravity=gravity_ms2)
    critical = mrwa_specific_energy(unit_discharge, critical_velocity, gravity=gravity_ms2)
    deep = mrwa_specific_energy(unit_discharge, critical_velocity / 2.0, gravity=gravity_ms2)

    assert (shallow, critical, deep) == pytest.approx(
        (2.5 * expected_depth_m, 1.5 * expected_depth_m, 2.125 * expected_depth_m), rel=1e-12
    )
    assert critical < min(shallow, deep)


def test_rectangular_alternate_depths_have_equal_energy_and_opposite_flow_regimes() -> None:
    # At depths of 1 m and 2 m, q²/(2g) = 4/3 m³ makes the specific energies equal.
    gravity_ms2 = 9.80665
    unit_discharge = sqrt(8.0 * gravity_ms2 / 3.0)
    shallow_depth = 1.0
    deep_depth = 2.0
    shallow_velocity = unit_discharge / shallow_depth
    deep_velocity = unit_discharge / deep_depth

    shallow_energy = mrwa_specific_energy(unit_discharge, shallow_velocity, gravity=gravity_ms2)
    deep_energy = mrwa_specific_energy(unit_discharge, deep_velocity, gravity=gravity_ms2)
    shallow_froude = froude_number_rectangular(shallow_velocity, shallow_depth, gravity=gravity_ms2)
    deep_froude = froude_number_rectangular(deep_velocity, deep_depth, gravity=gravity_ms2)

    assert (shallow_energy, deep_energy) == pytest.approx((7.0 / 3.0, 7.0 / 3.0), rel=1e-12)
    assert (shallow_froude, deep_froude) == pytest.approx((sqrt(8.0 / 3.0), sqrt(1.0 / 3.0)), rel=1e-12)
    assert deep_froude < 1.0 < shallow_froude
    assert shallow_depth < rectangular_critical_depth(unit_discharge, gravity=gravity_ms2) < deep_depth


def test_mrwa_submerged_pavement_velocity_uses_q_over_downstream_depth() -> None:
    result = calculate_mrwa_submerged_pavement_velocity(
        unit_discharge=1.2,
        downstream_depth=0.4,
    )

    assert result.velocity == pytest.approx(3.0)
    assert result.downstream_depth == pytest.approx(0.4)
    assert result.applicability is FloodwayApplicabilityStatus.LEGACY_REPRODUCTION


def test_mrwa_source_thresholds_remain_distinct() -> None:
    assert mrwa_simplified_free_flow_applicable(0.759)
    assert not mrwa_simplified_free_flow_applicable(0.76)
    assert not mrwa_appendix_submergence_reached(0.799)
    assert mrwa_appendix_submergence_reached(0.8)


@pytest.mark.parametrize("density_kg_m3", [1000.0, 1025.0])
def test_rectangular_jump_balances_momentum_and_dissipates_specific_energy(density_kg_m3: float) -> None:
    # Conjugate depths 1 m and 3 m require q²/g = y1 y2 (y1 + y2)/2 = 6 m³.
    # The specific force on each side is 6.5 m². The independent jump loss
    # (y2 - y1)³ / (4 y1 y2) is 2/3 m.
    gravity = 9.80665
    discharge = sqrt(6.0 * gravity)
    upstream_velocity = discharge
    downstream_velocity = discharge / 3.0
    for depth, velocity in ((1.0, upstream_velocity), (3.0, downstream_velocity)):
        flux = momentum_flux_per_width(discharge, velocity, density=density_kg_m3)
        hydrostatic_force = density_kg_m3 * gravity * depth**2 / 2.0
        assert flux + hydrostatic_force == pytest.approx(6.5 * density_kg_m3 * gravity, rel=1e-12)

    upstream_energy = mrwa_specific_energy(discharge, upstream_velocity, gravity=gravity)
    downstream_energy = mrwa_specific_energy(discharge, downstream_velocity, gravity=gravity)
    assert upstream_energy - downstream_energy == pytest.approx(2.0 / 3.0, rel=1e-12)
