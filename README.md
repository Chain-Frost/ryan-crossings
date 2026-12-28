# ryan-crossings

Culvert alternatives, uncertainty analysis, floodway assessment and adapters for hydraulic solvers.

This package is staged with the Ryan Tools migration.
[Architecture and rollout status](https://github.com/Chain-Frost/ryan-tools/issues/449)

## Install from a local wheelhouse

Use Python 3.11 through 3.15. Put the reviewed wheel and its dependencies for
your platform and Python version in `wheelhouse`. The five Ryan specialist
packages in this migration use version `26.12.28.1`.

```console
python -m pip install --no-index --find-links ./wheelhouse "ryan-crossings==26.12.28.1"
```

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

To select an extra, use `ryan-crossings[full]==26.12.28.1` or replace `full` with the
extra you need. Ryan Tools installs `[full]` for the specialist packages.

## Validate the installed wheel

Run these commands from the repository root in a clean environment with the base
wheel installed.

```console
python -m pip check
python -I ci/smoke.py
```

Install `pytest` alongside the wheel with `[full]` and run
`python -m pytest -q tests` from the repository root. For native HY-8 parity
checks, also provision the supported HY-8 application.

See [LICENSE](LICENSE) and [NOTICES.md](NOTICES.md) before redistribution.
