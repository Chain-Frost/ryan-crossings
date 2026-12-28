# ryan-crossings

Culvert alternatives, uncertainty, floodway assessment and solver adapters. This is a local migration rehearsal derived from Chain-Frost/ryan-tools at 28ea377a. It has no supported public release.

Import `ryan_crossings` from Python 3.11 or later. Install the local wheel with its declared dependencies in a clean environment. Run `python -m pytest --import-mode=importlib tests` against the installed package. GDAL features require the corresponding native runtime and Python bindings. Ryan Tools owns the end-user scripts, orchestration and complete installation.

## Included modules

- `ryan_crossings.classes.culvert.alternative`
- `ryan_crossings.classes.culvert.candidate`
- `ryan_crossings.classes.culvert.criteria`
- `ryan_crossings.classes.culvert.crossing`
- `ryan_crossings.classes.culvert.event`
- `ryan_crossings.classes.culvert.project`
- `ryan_crossings.classes.culvert.results`
- `ryan_crossings.classes.culvert.scenario`
- `ryan_crossings.classes.culvert.uncertainty`
- `ryan_crossings.classes.culvert.uncertainty_results`
- `ryan_crossings.classes.floodway.envelope`
- `ryan_crossings.classes.floodway.models`
- `ryan_crossings.classes.floodway.protection`
- `ryan_crossings.classes.floodway.results`
- `ryan_crossings.functions.culvert.adapter`
- `ryan_crossings.functions.culvert.assessment`
- `ryan_crossings.functions.culvert.candidate_generation`
- `ryan_crossings.functions.culvert.config`
- `ryan_crossings.functions.culvert.event_import`
- `ryan_crossings.functions.culvert.export`
- `ryan_crossings.functions.culvert.plotting`
- `ryan_crossings.functions.culvert.survey_review`
- `ryan_crossings.functions.culvert.tuflow_attributes`
- `ryan_crossings.functions.culvert.tuflow_configuration`
- `ryan_crossings.functions.culvert.tuflow_engines`
- `ryan_crossings.functions.culvert.uncertainty`
- `ryan_crossings.functions.culvert.uncertainty_evaluation`
- `ryan_crossings.functions.culvert.uncertainty_export`
- `ryan_crossings.functions.culvert.uncertainty_statistics`
- `ryan_crossings.functions.floodway.adapter`
- `ryan_crossings.functions.floodway.assessment`
- `ryan_crossings.functions.floodway.config`
- `ryan_crossings.functions.floodway.envelope`
- `ryan_crossings.functions.floodway.export`
- `ryan_crossings.functions.floodway.hec23`
- `ryan_crossings.functions.floodway.hydraulics`
- `ryan_crossings.functions.floodway.mrwa_protection`

## Reproducing the trial

Use the accepted PyTUFLOW build from Ryan Tools at revision 14b4bc08fe016c1f5af28be49954008a56d23e64 for integration tests that exercise the batch validation API. Some tests require the shared Ryan Tools test data at commit b7fca6986abb870564452c6ed8f886461e2e8a10 under tests/test_data. Keep that data outside distributions. Native ASC_to_ASC and Windows-only checks remain separate.
