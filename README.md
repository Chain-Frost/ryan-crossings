# ryan-crossings

Culvert alternatives, uncertainty, floodway assessment and solver adapters. This is an isolated migration candidate for [Ryan Tools #449](https://github.com/Chain-Frost/ryan-tools/issues/449). It has no authorised public release.

## Use the local wheel

With Python 3.11–3.15, place the five trial wheels and their third-party dependencies in a local wheelhouse. Select only the features you need. Ryan Tools selects all package-managed features.

```console
python -m pip install --no-index --find-links ./wheelhouse "ryan-crossings==26.12.28.1"
```

```python
from ryan_crossings.functions.culvert import assess_scenario
assert callable(assess_scenario)
```

The base dependencies are ryan-core==26.12.28.1, ryan-culverts>=26.12.21.4. Install `ryan-crossings[full]` for all package-managed profiles.

| Profile | Requirements |
|---|---|
| `plotting` | `matplotlib` |
| `spatial` | `geopandas`, `pandas` |
| `tuflow-engines` | `run-hy8>=2026.12.27.3` |
| `full` | `ryan-crossings[plotting,spatial,tuflow-engines]` |

Retain solver status, units and applicability. Delegate solving to ryan-culverts and native HY-8 operations to run-hy8. Keep spatial readers and plotting optional.

## Validation and ownership

Run `python -m pytest tests` with the full installed wheel and pytest. Use the shared test-data checkout at revision `b7fca6986abb870564452c6ed8f886461e2e8a10` under `tests/test_data` for file discovery tests. Core tests also need psutil. GIS tests may require external GDAL bindings. Native tools are qualified separately. The complete installer, copied wrappers, MCP, embedded initialiser and orchestration remain with Ryan Tools.

See [LICENSE](LICENSE) and [NOTICES.md](NOTICES.md) before redistribution.
