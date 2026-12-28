# ryan-crossings development

## Package requirements

- Preserve solver status, units, applicability limits and invalid-input behavior across the adapters.
- Use Ryan Culverts for solving and run-hy8 for HY-8 operations. Keep plotting, spatial readers and TUFLOW engine adapters behind their existing optional profiles.
- Validate adapter behavior in the package suite. Use the supported HY-8 executable for native parity checks.

## Shared development requirements

- Write Python 3.11-compatible code. Use built-in generics, explicit units and typed public functions.
- Keep imports independent of `ryan_library`. Put shared primitives in `ryan_core` and check the Ryan Tools legacy import map when changing an API.
- Keep diagnostics and provenance. Document changes to invalid-input behavior, output schemas or ordering.
- Validate the built wheel in clean environments. Run `python -m pip check`, `python -I ci/smoke.py` and the relevant installed-wheel and consumer compatibility tests.
- Use the checked-in Ruff configuration and run `pyright --project ci/pyrightconfig.json` with the CI typing dependencies. Validate runtime behavior on Windows Python 3.11 and 3.15 and on Linux as configured in CI.
- Preserve imported history and use squash merges for subsequent pull requests. Publication requires explicit authorization.
