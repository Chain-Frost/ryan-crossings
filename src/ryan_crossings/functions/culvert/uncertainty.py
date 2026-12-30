"""Sampling orchestration for project-level culvert uncertainty studies."""

from itertools import product

from culvert_solver import (
    BoundedParameterSpec,
    HydraulicSample,
    SampledParameter,
    UniformParameterSpec,
    sample_bounded_parameter,
    sample_uniform_parameter,
)

from ...classes.culvert.uncertainty import UncertaintySamplingMode, UncertaintyStudy


def _single_parameter(sample: HydraulicSample) -> SampledParameter:
    if len(sample.parameters) != 1:
        msg = "ryan-culverts single-parameter sampling primitive returned an unexpected sample shape."
        raise RuntimeError(msg)
    return sample.parameters[0]


def generate_study_samples(study: UncertaintyStudy) -> tuple[HydraulicSample, ...]:
    """Generate reproducible project-level hydraulic uncertainty samples.

    Parameters
    ----------
    study : UncertaintyStudy
        Sampling mode, ordered parameter specifications, count, evaluation
        limit and Monte Carlo seed. Bounds use the parameter's SI convention.

    Returns
    -------
    tuple of HydraulicSample
        Samples with deterministic IDs and parameters in study order.
        Bounded sweeps yield the Cartesian product of per-parameter sweeps.
        Monte Carlo yields one combined sample per requested draw.

    Raises
    ------
    ValueError
        If the sample count exceeds the evaluation limit or the required
        Monte Carlo seed is missing.
    TypeError
        If a parameter specification does not match the sampling mode.

    Notes
    -----
    Sampling delegates to ryan-culverts. Bounded sweeps include both endpoints
    when sampled with at least two points. Uniform Monte Carlo draws are
    aligned by draw index, using the study seed plus the zero-based parameter
    index. Parameter order therefore affects reproducibility.

    Examples
    --------
    >>> from culvert_solver import HydraulicUncertaintyParameter, ParameterBounds, SourceReference
    >>> source = SourceReference("demo", "Example", "1", "bounds", None, "Illustrative bounds")
    >>> parameter = HydraulicUncertaintyParameter.DISCHARGE
    >>> spec = BoundedParameterSpec(parameter, ParameterBounds(2.0, 4.0, parameter.unit), source)
    >>> study = UncertaintyStudy("Flow", UncertaintySamplingMode.BOUNDED_SWEEP, (spec,), 2)
    >>> [sample.parameters[0].value for sample in generate_study_samples(study)]
    [2.0, 4.0]
    """
    count = (
        study.sample_count ** len(study.parameters)
        if study.sampling_mode is UncertaintySamplingMode.BOUNDED_SWEEP
        else study.sample_count
    )
    if count > study.maximum_evaluations:
        msg = f"Study requires {count} samples, exceeding maximum_evaluations={study.maximum_evaluations}."
        raise ValueError(msg)
    if study.sampling_mode is UncertaintySamplingMode.BOUNDED_SWEEP:
        sampled_parameters: list[tuple[HydraulicSample, ...]] = []
        for spec in study.parameters:
            if not isinstance(spec, BoundedParameterSpec):
                msg = "bounded_sweep study contains a non-bounded parameter specification."
                raise TypeError(msg)
            sampled_parameters.append(sample_bounded_parameter(spec, count=study.sample_count))

        return tuple(
            HydraulicSample(
                parameters=tuple(_single_parameter(sample) for sample in combination),
                sample_id=f"{study.name}:bounded:{index}",
            )
            for index, combination in enumerate(product(*sampled_parameters))
        )

    if study.seed is None:
        msg = "monte_carlo study is missing its required seed."
        raise ValueError(msg)

    sampled_parameters: list[tuple[HydraulicSample, ...]] = []
    for parameter_index, spec in enumerate(study.parameters):
        if not isinstance(spec, UniformParameterSpec):
            msg = "monte_carlo study contains a non-uniform parameter specification."
            raise TypeError(msg)
        sampled_parameters.append(
            sample_uniform_parameter(
                spec,
                count=study.sample_count,
                seed=study.seed + parameter_index,
            )
        )

    return tuple(
        HydraulicSample(
            parameters=tuple(_single_parameter(samples[index]) for samples in sampled_parameters),
            sample_id=f"{study.name}:monte_carlo:{index}",
        )
        for index in range(study.sample_count)
    )
