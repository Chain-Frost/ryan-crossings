# ryan-crossings

Culvert alternatives, uncertainty analysis, floodway assessment and adapters for hydraulic solvers.

## Install from PyPI

Use Python 3.11 or later. The CI runtime matrix covers Python 3.11, 3.13 and 3.15.

```console
python -m pip install ryan-crossings
```

See [release 26.12.28.1 on PyPI](https://pypi.org/project/ryan-crossings/26.12.28.1/) for release files and metadata.

```python
from ryan_crossings.functions.culvert import assess_scenario

assert callable(assess_scenario)
```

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

## Install offline

Put the selected wheel and its Python dependencies for your platform and
Python version in `wheelhouse`. Provision any native or separately managed
requirements for the features you use.

```console
python -m pip install --no-index --find-links ./wheelhouse "ryan-crossings==26.12.28.1"
```

Add an extra inside the package requirement when needed, for example
`ryan-crossings[full]==26.12.28.1`.

## API and development

This repository owns the assessment and adapter interfaces. Solver implementations belong in [ryan-culverts](https://github.com/Chain-Frost/ryan-culverts) and [run-hy8](https://github.com/Chain-Frost/run-hy8). The [source API](src/ryan_crossings/functions/culvert) uses the `ryan_crossings` namespace.
[Ryan Tools](https://github.com/Chain-Frost/ryan-tools) owns full workflows, scripts, MCP integration and
legacy import compatibility. See the [compatibility map](https://github.com/Chain-Frost/ryan-tools/blob/main/repo-scripts/migration/compatibility-map.tsv)
for existing imports and their owners.

See [AGENTS.md](AGENTS.md) for installed-wheel validation and the
[CI workflow](.github/workflows/ryan-crossings-ci.yml) for exact job setup.
See [LICENSE](LICENSE) and [NOTICES.md](NOTICES.md) before redistribution.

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
