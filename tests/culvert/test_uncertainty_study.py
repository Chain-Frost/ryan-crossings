"""Focused tests for project-level uncertainty study sampling."""

import pytest
from culvert_solver import (
    BoundedParameterSpec,
    HydraulicUncertaintyParameter,
    ParameterBounds,
    SourceReference,
    UniformParameterSpec,
)

from ryan_crossings.classes.culvert import (
    CircularBarrelDefinition,
    CrossingDefinition,
    CulvertGroupDefinition,
    Scenario,
    UncertaintySamplingMode,
    UncertaintyStudy,
)
from ryan_crossings.functions.culvert import (
    aggregate_study_evaluations,
    evaluate_crossing_sample,
    generate_study_samples,
)


def _source() -> SourceReference:
    return SourceReference(
        source_id="TEST-UNCERTAINTY",
        publication="Synthetic uncertainty test basis",
        edition="1",
        locator="test fixture",
        url=None,
        applicability="Synthetic values used only for deterministic unit tests.",
    )


def test_bounded_study_uses_cartesian_product_and_includes_bounds() -> None:
    source = _source()
    study = UncertaintyStudy(
        name="Bounds",
        sampling_mode=UncertaintySamplingMode.BOUNDED_SWEEP,
        parameters=(
            BoundedParameterSpec(
                parameter=HydraulicUncertaintyParameter.MANNING_ROUGHNESS,
                bounds=ParameterBounds(
                    lower=0.012,
                    upper=0.016,
                    unit=HydraulicUncertaintyParameter.MANNING_ROUGHNESS.unit,
                ),
                source=source,
            ),
            BoundedParameterSpec(
                parameter=HydraulicUncertaintyParameter.DISCHARGE,
                bounds=ParameterBounds(
                    lower=2.0,
                    upper=4.0,
                    unit=HydraulicUncertaintyParameter.DISCHARGE.unit,
                ),
                source=source,
            ),
        ),
        sample_count=2,
    )

    samples = generate_study_samples(study)

    assert len(samples) == 4
    values = {tuple(parameter.value for parameter in sample.parameters) for sample in samples}
    assert values == {(0.012, 2.0), (0.012, 4.0), (0.016, 2.0), (0.016, 4.0)}


def test_seeded_monte_carlo_study_is_reproducible() -> None:
    source = _source()
    parameters = (
        UniformParameterSpec(
            parameter=HydraulicUncertaintyParameter.MANNING_ROUGHNESS,
            bounds=ParameterBounds(
                lower=0.012,
                upper=0.016,
                unit=HydraulicUncertaintyParameter.MANNING_ROUGHNESS.unit,
            ),
            source=source,
        ),
        UniformParameterSpec(
            parameter=HydraulicUncertaintyParameter.DISCHARGE,
            bounds=ParameterBounds(
                lower=2.0,
                upper=4.0,
                unit=HydraulicUncertaintyParameter.DISCHARGE.unit,
            ),
            source=source,
        ),
    )
    study = UncertaintyStudy(
        name="Monte Carlo",
        sampling_mode=UncertaintySamplingMode.MONTE_CARLO,
        parameters=parameters,
        sample_count=5,
        seed=42,
    )

    assert generate_study_samples(study) == generate_study_samples(study)

    changed_seed = UncertaintyStudy(
        name="Monte Carlo",
        sampling_mode=UncertaintySamplingMode.MONTE_CARLO,
        parameters=parameters,
        sample_count=5,
        seed=43,
    )
    assert generate_study_samples(study) != generate_study_samples(changed_seed)


def test_routed_discharge_percentiles_retain_sample_identity() -> None:
    """Check flow conservation and interpolation against four prescribed inflows."""
    parameter = HydraulicUncertaintyParameter.DISCHARGE
    study = UncertaintyStudy(
        name="Discharge bounds",
        sampling_mode=UncertaintySamplingMode.BOUNDED_SWEEP,
        parameters=(BoundedParameterSpec(parameter, ParameterBounds(1.0, 4.0, parameter.unit), _source()),),
        sample_count=4,
        percentiles=(0, 25, 50, 95, 100),
    )
    barrel = CircularBarrelDefinition(1200, 40, 10, 9.5, 0.013)
    crossing = CrossingDefinition("Outlet", (CulvertGroupDefinition("Pair", barrel, quantity=2),))
    scenario = Scenario("Design", 2.0, 10.0)
    samples = generate_study_samples(study)
    evaluations = [evaluate_crossing_sample(crossing, scenario, sample) for sample in reversed(samples)]
    for evaluation, expected in zip(evaluations, (4, 3, 2, 1), strict=True):
        assert evaluation.result is not None
        flow = evaluation.result.hydraulic_result
        assert flow.roadway_discharge == 0
        assert flow.culvert_discharge == pytest.approx(expected)
        assert sum(group.total_discharge for group in flow.group_results) == pytest.approx(expected)

    (summary,) = aggregate_study_evaluations(evaluations, study)
    assert summary.eligible_count == summary.evaluation_count == 4
    discharge = next(metric for metric in summary.metrics if metric.metric == "total_discharge_m3s")
    assert discharge.unit == "m3/s"
    assert discharge.mean == 2.5
    assert discharge.maximum_sample_id == samples[-1].sample_id
    # Positions 0, 0.75, 1.5, 2.85 and 3 in sorted [1, 2, 3, 4].
    assert dict(discharge.percentiles) == pytest.approx({0: 1, 25: 1.75, 50: 2.5, 95: 3.85, 100: 4})
