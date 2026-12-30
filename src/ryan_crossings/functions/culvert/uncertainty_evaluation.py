"""Apply hydraulic samples to public crossing inputs without reproducing hydraulics."""

from dataclasses import replace

from culvert_solver import (
    ConvergenceError,
    CulvertBarrel,
    CulvertCrossing,
    EntranceLossCoefficient,
    EvaluationFailureKind,
    HydraulicEvaluationFailure,
    HydraulicSample,
    HydraulicUncertaintyParameter,
    InvalidInputError,
    RoughnessSelectionBasis,
    TailwaterInput,
    solve_crossing_hydraulics,
)

from ...classes.culvert.alternative import Alternative
from ...classes.culvert.crossing import CrossingDefinition
from ...classes.culvert.results import ScenarioResult
from ...classes.culvert.scenario import Scenario
from ...classes.culvert.uncertainty_results import StudyEvaluation
from .adapter import build_solver_crossing


def _sample_barrel(barrel: CulvertBarrel, sample: HydraulicSample) -> CulvertBarrel:
    for parameter in sample.parameters:
        if parameter.parameter is HydraulicUncertaintyParameter.MANNING_ROUGHNESS:
            barrel = replace(
                barrel,
                roughness=parameter.value,
                roughness_selection_basis=RoughnessSelectionBasis.USER_OVERRIDE,
                roughness_source=parameter.source,
                roughness_selection=None,
                parameter_set_id=None,
            )
        elif parameter.parameter is HydraulicUncertaintyParameter.ENTRANCE_LOSS_COEFFICIENT:
            barrel = replace(
                barrel,
                entrance_loss_coefficient=EntranceLossCoefficient(
                    name="Sampled entrance loss",
                    ke=parameter.value,
                    reference=parameter.source,
                ),
            )
    return barrel


def sampled_crossing_inputs(
    crossing: CrossingDefinition, scenario: Scenario, sample: HydraulicSample
) -> tuple[CulvertCrossing, float, TailwaterInput]:
    """Apply one hydraulic sample to solver-ready crossing inputs.

    Parameters
    ----------
    crossing : CrossingDefinition
        Base crossing and barrel-group definitions.
    scenario : Scenario
        Scenario with a base discharge and downstream boundary condition.
    sample : HydraulicSample
        Absolute parameter values in SI. Total discharge is in m³/s, tailwater
        elevation is in metres, and Manning n and entrance-loss coefficient
        use the solver's SI conventions.

    Returns
    -------
    crossing_input : CulvertCrossing
        Solver input with sampled Manning roughness and entrance loss
        applied to every barrel group.
    discharge : float
        Total discharge in m³/s.
    tailwater : TailwaterInput
        Tailwater condition, or the sampled absolute elevation in metres.

    Notes
    -----
    Ryan Culverts allocates total discharge to barrel groups and roadway.
    Unvaried downstream conditions are resolved by the solver at the
    resulting discharge.

    Examples
    --------
    >>> from culvert_solver import HydraulicUncertaintyParameter, SampledParameter, SourceReference
    >>> from ryan_crossings.classes.culvert import CulvertGroupDefinition, RectangularBarrelDefinition
    >>> source = SourceReference("demo", "Example", "1", "flow", None, "Illustrative discharge")
    >>> barrel = RectangularBarrelDefinition(1000, 1000, 40, 10, 9.5, 0.015)
    >>> crossing = CrossingDefinition("Box", (CulvertGroupDefinition("A", barrel),))
    >>> scenario = Scenario("Design", 2.0, 9.5)
    >>> value = SampledParameter(HydraulicUncertaintyParameter.DISCHARGE, 4.0, "m3/s", source)
    >>> sample = HydraulicSample((value,), "flow")
    >>> _, discharge, tailwater = sampled_crossing_inputs(crossing, scenario, sample)
    >>> (discharge, tailwater)
    (4.0, 9.5)
    """
    base = build_solver_crossing(crossing)
    varied = CulvertCrossing(
        groups=tuple(replace(group, barrel=_sample_barrel(group.barrel, sample)) for group in base.groups),
        roadway=base.roadway,
    )
    discharge = scenario.discharge
    tailwater = scenario.tailwater
    for parameter in sample.parameters:
        if parameter.parameter is HydraulicUncertaintyParameter.DISCHARGE:
            discharge = parameter.value
        elif parameter.parameter is HydraulicUncertaintyParameter.TAILWATER_ELEVATION:
            tailwater = parameter.value
    return varied, discharge, tailwater


def evaluate_crossing_sample(
    crossing: CrossingDefinition,
    scenario: Scenario,
    sample: HydraulicSample,
    *,
    alternative: Alternative | None = None,
) -> StudyEvaluation:
    """Solve one sampled hydraulic state and retain its outcome.

    Parameters
    ----------
    crossing : CrossingDefinition
        Base crossing and barrel-group definitions.
    scenario : Scenario
        Scenario with a base discharge and downstream boundary condition.
    sample : HydraulicSample
        Absolute parameter values in SI. Total discharge is in m³/s, tailwater
        elevation is in metres, and Manning n and entrance-loss coefficient
        use the solver's SI conventions.
    alternative : Alternative or None, optional
        Alternative associated with the crossing, if applicable.

    Returns
    -------
    StudyEvaluation
        Evaluation with the solved scenario and hydraulic status, or a
        structured invalid-input or convergence failure.

    Notes
    -----
    The public Ryan Culverts solver performs the calculation. Unhandled
    exceptions propagate to the caller. A sampled tailwater elevation
    supersedes any original scenario tailwater override metadata.
    """
    try:
        varied, discharge, tailwater = sampled_crossing_inputs(crossing, scenario, sample)
        hydraulic = solve_crossing_hydraulics(varied, total_discharge=discharge, tailwater=tailwater)
    except ConvergenceError as exc:
        failure = HydraulicEvaluationFailure(
            kind=EvaluationFailureKind.CONVERGENCE,
            exception_type=type(exc).__name__,
            message=str(exc),
            bracket=exc.bracket,
            iterations=exc.iterations,
        )
    except InvalidInputError as exc:
        failure = HydraulicEvaluationFailure(
            kind=EvaluationFailureKind.INVALID_INPUT, exception_type=type(exc).__name__, message=str(exc)
        )
    else:
        return StudyEvaluation(
            sample=sample,
            crossing=crossing,
            scenario=scenario,
            alternative=alternative,
            result=ScenarioResult(
                crossing_name=crossing.name,
                scenario_name=scenario.name,
                alternative_name=None if alternative is None else alternative.name,
                hydraulic_result=hydraulic,
                aep_percent=scenario.aep_percent,
                source=scenario.source,
                notes=scenario.notes,
                target_headwater_elevation=scenario.target_headwater_elevation,
                tailwater_override_elevation=(
                    None
                    if any(
                        parameter.parameter is HydraulicUncertaintyParameter.TAILWATER_ELEVATION
                        for parameter in sample.parameters
                    )
                    else scenario.tailwater_override_elevation
                ),
            ),
        )
    return StudyEvaluation(
        sample=sample, crossing=crossing, scenario=scenario, alternative=alternative, failure=failure
    )
