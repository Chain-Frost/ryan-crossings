# Ryan Crossings

Use Ryan Crossings to check culvert and floodway alternatives against design criteria.
Supply the design flow, geometry and downstream conditions. The assessment reports which
limits failed and retains the solver diagnostics for review.

| Task | Start here |
| --- | --- |
| Check a pipe against a headwater limit | [Design flow example](#assess-a-design-flow) |
| Explore sensitivity to uncertain inputs | [Uncertainty calculations](src/ryan_crossings/functions/culvert/uncertainty.py) |
| Assess a floodway | [Floodway functions](src/ryan_crossings/functions/floodway) |
| Build an HY-8 project from TUFLOW maximums | [Project and report exports](#tuflow-maximums-and-report-exports) · [Windows requirements](#native-hy-8-validation) |

The base wheel includes tested offline examples for scenario assessment, floodway velocity and
event import in [capabilities.json](src/ryan_crossings/capabilities.json). With Ryan Tools installed,
use `ryan-tools guide crossing.assess_scenario` or `ryan-tools guide crossing.load_event_csv`
to inspect assumptions, expected results and regression evidence.

## Install from PyPI

Use Python 3.11 or later. The first example uses the base package.

```console
python -m pip install ryan-crossings
```

[Optional features](#optional-features) · [Offline installation](#install-offline) ·
[PyPI releases](https://pypi.org/project/ryan-crossings/) · [Validation](#validation-and-related-projects)

## Assess a design flow

Can a 1,200 mm pipe carry 1 m³/s within a headwater limit of 12.0 m?
This example uses the [Ryan Culverts solver](https://github.com/Chain-Frost/ryan-culverts)
installed with the package. It runs without HY-8.

```python
from culvert_solver import solve_crossing_hydraulics

from ryan_crossings.classes.culvert import (
    CircularBarrelDefinition,
    CrossingDefinition,
    CulvertGroupDefinition,
    DesignCriteria,
    ScenarioResult,
)
from ryan_crossings.functions.culvert import assess_scenario
from ryan_crossings.functions.culvert.adapter import build_solver_crossing

barrel = CircularBarrelDefinition(
    diameter_mm=1200, length=40, inlet_invert=10.0, outlet_invert=9.5, roughness=0.013,
)
crossing = CrossingDefinition("Example", (CulvertGroupDefinition("Pipe", barrel),))
hydraulics = solve_crossing_hydraulics(
    build_solver_crossing(crossing), total_discharge=1.0, tailwater=9.9,
)
result = ScenarioResult(crossing.name, "Design", hydraulics)
criteria = DesignCriteria(maximum_headwater_elevation=12.0)
print(f"{hydraulics.headwater_elevation:.3f} m", hydraulics.status)
print(result.warning_codes, result.applicability_codes)
print(assess_scenario(result, crossing, criteria))
```

For this case the calculated headwater is approximately **10.767 m**. An empty tuple on the
last line means no enabled criterion failed. Only the headwater limit was specified.

See the [culvert crossing calculation evidence](ENGINEERING_EVIDENCE.md) for criterion
policies, roughness sources and limits on Maximums screening.

This synthetic case uses metres for length and elevations, millimetres for
pipe diameter and m³/s for discharge. Tailwater is an elevation on the same
datum as the inverts and the headwater limit. Before accepting a result,
review solver status, `result.warning_codes` and `result.applicability_codes`
alongside any failed criteria. This assessment checks a supplied design flow.

## Import external event targets

`load_event_csv` accepts `discharge_m3s` for canonical flow. To use a declared
scale, supply the `discharge` and `discharge_unit` columns together.

```csv
name,discharge,discharge_unit,source
Design,1000,L/s,Hydrology study
```

The effective discharge is 1 m³/s. The event retains the supplied 1,000 L/s in
`discharge_declaration` alongside the effective value. Each row may use only one
discharge representation. Headwater and tailwater elevations use the existing
metre fields and require the project's vertical datum.

## Optional features

| Extra | Adds |
| --- | --- |
| `plotting` | Matplotlib plots and exports |
| `spatial` | GeoPandas-backed TUFLOW attribute readers |
| `tuflow-engines` | Selectable TUFLOW culvert adapter using run-hy8 |
| `full` | All package-managed extras |

For example, install all package-managed features with
`python -m pip install "ryan-crossings[full]"`. Choose an individual extra for a
smaller environment. Ryan Tools installs the `full` profiles.

## Native HY-8 validation

The `tuflow-engines` extra installs [run-hy8](https://github.com/Chain-Frost/run-hy8).
Running that adapter requires a supported Windows HY-8 installation. Pass the
executable path through the adapter's `hy8` argument. The regular suite exercises
adapter behaviour with a mocked HY-8 solver. Actual executable parity is tracked
in the [Windows HY-8 qualification issue](https://github.com/Chain-Frost/ryan-tools/issues/102).

## TUFLOW maximums and report exports

Install `ryan-crossings[tuflow-engines]` for the HY-8 project builder.
The bridge and its tests originate in Chain-Frost/ryan-tools at
`9aeebdbe8369013bf340f6aceb11340a34860635`.

```python
from ryan_crossings.functions.culvert.run_hy8_bridge import maximums_dataframe_to_project

project = maximums_dataframe_to_project(maximums, project_title="Design flows")
```

Supply a pandas DataFrame with SI flow, geometry and tailwater. Display units
do not change authored values. The builder uses the supplied Manning roughness
or retains the HY-8 default and records its source. The engine comparison
adapter uses an explicit roughness and a high crest to isolate barrel flow.
The project builder derives a roadway from the input elevations and options.
Compare the two sets of roadway assumptions before interpreting results.

The scenario, rating, uncertainty, uncertainty summary and floodway governor
CSV exports preserve machine text by default. Use `spreadsheet_safe=True` for
an analyst copy that escapes formula-like strings with Ryan Core. Both modes
keep signed numerical values and the existing column order. A report replaces
its destination only after all rows have been written successfully.

Run HY-8 2026.12.29.1 or later validates the six-decimal cfs representation
of minimum, design and maximum flows. The bridge applies this rule to custom
range builders as well as default ranges. User-defined flow sequences retain
their own validation rules.

## Install offline

Put the selected wheel and its Python dependencies for your platform and
Python version in `wheelhouse`. Provision any native or separately managed
requirements for the features you use.

```console
python -m pip install --no-index --find-links ./wheelhouse "ryan-crossings"
```

Add an extra inside the package requirement when needed, for example
`ryan-crossings[full]`.

## Validation and related projects

This repository owns the [assessment and adapter interfaces](src/ryan_crossings/functions/culvert).
[ryan-culverts](https://github.com/Chain-Frost/ryan-culverts) owns the hydraulic solver,
and [run-hy8](https://github.com/Chain-Frost/run-hy8) owns the HY-8 project and execution APIs.
For design-flow estimation or frequency comparisons upstream of a crossing
assessment, see [ryan-hydrology](https://github.com/Chain-Frost/ryan-hydrology)
and [FFA Toolkit](https://github.com/Chain-Frost/ffa-toolkit).
[Ryan Tools](https://github.com/Chain-Frost/ryan-tools) owns full workflows, scripts, MCP integration and
legacy import compatibility. See the [compatibility map](https://github.com/Chain-Frost/ryan-tools/blob/main/repo-scripts/migration/compatibility-map.tsv)
for existing imports and their owners.

See [AGENTS.md](AGENTS.md) for installed-wheel validation and the
[CI workflow](.github/workflows/ryan-crossings-ci.yml) for exact job setup.
See [LICENSE](LICENSE) and [NOTICES.md](NOTICES.md) before redistribution.
