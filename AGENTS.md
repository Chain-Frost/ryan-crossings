# ryan-crossings development

## Package requirements

- Preserve solver status, units, applicability limits and invalid-input behavior across the adapters.
- Use Ryan Culverts for solving and run-hy8 for HY-8 operations. Keep plotting, spatial readers and TUFLOW engine adapters behind their existing optional profiles.
- Validate adapter behavior in the package suite. Use the supported HY-8 executable for native parity checks.

## Shared development requirements

- Write Python 3.11-compatible code. Use built-in generics, explicit units and typed public functions.
- Keep imports independent of `ryan_library`. Put shared primitives in `ryan_core`. Ryan Tools owns compatibility shims and full workflows. Check the [API manifest guidance](https://github.com/Chain-Frost/ryan-tools/blob/main/repo-scripts/migration/API.md) and [compatibility map](https://github.com/Chain-Frost/ryan-tools/blob/main/repo-scripts/migration/compatibility-map.tsv) before changing a supported API.
- Keep diagnostics and provenance. Document changes to invalid-input behavior, output schemas or ordering.
- Preserve imported history and use squash merges for subsequent pull requests. Publication requires explicit authorization.

## Validate changes

Use the [CI workflow](.github/workflows/ryan-crossings-ci.yml) for the exact setup and
dependency pins. From the repository root, run the style and wheel checks.

```console
ruff check src tests ci
ruff format --check src tests ci
python -m build --wheel
python -m twine check --strict dist/*
python ci/policy.py ryan-crossings --wheel
```

Install the built base wheel in a clean environment and check the installed package.

```console
python -m pip check
python -I ci/smoke.py
```

In a separate clean runtime environment, install the built wheel with `[full]`,
the dependencies in `ci/test-requirements.txt`. Use the supported Windows HY-8 executable for native parity. The runtime suite uses mocks for the HY-8 adapter.

```console
python -m pip check
python -I ci/smoke.py
python -m pytest -q tests
```

Run the installed runtime checks on Windows Python 3.11 and 3.15 and Ubuntu
Python 3.13 as configured in CI. Exercise affected Ryan Tools compatibility
imports in the installed consumer when changing the supported API.

Run strict typing on Python 3.14. Use the CI-pinned Ryan Tools checkout for the shared
[typing constraints](https://github.com/Chain-Frost/ryan-tools/blob/28ea377ac759845e9d0ec039b5754648ad40224e/repo-scripts/ci-typing-constraints.txt)
and [stubs](https://github.com/Chain-Frost/ryan-tools/tree/28ea377ac759845e9d0ec039b5754648ad40224e/typings). Follow the Strict typing job for dependency
installation and copy the shared `typings` directory to the repository root.

```console
pyright --project ci/pyrightconfig.json
```

## Scientific docstrings

Follow the [shared NumPy documentation standard](https://github.com/Chain-Frost/ryan-tools/blob/main/docs/DEVELOPMENT_GUIDE.md#scientific-documentation-standard).
Document only applicable units, assumptions, evidence, bounds and result interpretation.
Update the API and passing example minimums when expanding the reviewed scope.
Keep deterministic examples small and use regression tests for numerical qualification.
Add import-safe modules to both the scientific-docstrings list in pyproject.toml and the Ruff NumPy
scope in ruff.toml. The pinned specialist runtime action checks public functions and runs those
examples against the installed wheel once on Windows Python 3.11. Keep numpydoc out of runtime extras.
