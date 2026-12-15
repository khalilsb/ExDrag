# Developing and releasing ExDrag

[README](README.md) · [Validation](docs/VALIDATION.md) · [Change history](CHANGELOG.md)

## Reproduce a change

Install with `python -m pip install -e .` from the source root. Use `python -m unittest discover -s tests -v` for the complete suite. Give each correction a small reproducible input, expected behavior and the engineering reason for the change. Keep controlled aircraft inputs in the appropriate project record.

Follow the public path from `load_case` to `evaluate` to `write_results`. Preserve valid prior snapshots and report additions in the changelog. Keep business logic in the library so CLI and notebook calculations agree.

## Add a geometry or correlation

1. Identify the applicable domain, geometry, axes, input units, pressure basis, force direction, reference area, interaction assumptions and source revision. Check [validation guidance](docs/VALIDATION.md).
2. Define the discriminated geometry in `exdrag/schema.py` and add its literal to `Geometry`. Add the method under `exdrag/methods` and register it once in `exdrag.methods.LOCAL` with its thickness requirement. The [code layout](docs/ARCHITECTURE.md) shows where other changes belong. Use the existing `Estimate` and `Unsupported` paths. Return per-item force. Let the ledger apply multiplicity.
3. Preserve source readings and quality in `exdrag/data/empirical.json`. Bump the catalog revision when data change. Keep new comparison data under `benchmarks` until reviewed. A source page, symbol and geometry must identify every adopted coefficient. Check local licensing before packaging restricted data.
4. Exercise an independent hand calculation, domain boundaries, wrong orientation, zero/reference limits, count and projection, ownership and a case where the method must decline to calculate. Inspect the ledger and HTML through the CLI.
5. Recompute matched cases. Report changes in force, counts and coverage, including changes to eligibility. Record reviewer evidence and update [methods](docs/METHODS.md), [case guidance](docs/CASE_FORMAT.md) and [release notes](CHANGELOG.md).

## Prepare a release

The version in `exdrag/version.py` supplies package metadata and reports. The case schema and catalog use their own identifiers. Document changed input or output semantics and a migration path. Test the release on the Python versions and operating systems the program relies on. Retain a record of actual test environments.

From the project root regenerate the case schema, examples and packaged references. The example output directories are generated fixtures. Use dedicated locations for aircraft runs.

```sh
python -m unittest discover -s tests
python -c "import json, pathlib, exdrag; pathlib.Path('docs/case.schema.json').write_text(json.dumps(exdrag.Case.model_json_schema(), indent=2), encoding='utf-8')"
python -m exdrag cases/example_case.yaml --strict -o sample_outputs/example_case
python -m exdrag cases/step_curve.yaml --strict -o sample_outputs/step_curve
python -m exdrag cases/regional_cruise.yaml -o sample_outputs/regional_cruise
python -m exdrag cases/aircraft_inventory.yaml -o sample_outputs/aircraft_inventory
python -m exdrag --verify sample_outputs/aircraft_inventory
python -m exdrag --catalog > sample_outputs/empirical_catalog.json
python -m examples.sweep
python -m exdrag.studies inventory cases/atr42_inventory.yaml -o results/frozen-matrix
python -c "import shutil; shutil.copyfile('results/lap_sensitivity.csv','sample_outputs/lap_sensitivity.csv')"
python -m pip wheel --no-deps --wheel-dir dist .
```

Copy `matrix.csv` from `results/frozen-matrix` to `sample_outputs/atr42_inventory/` only after comparing its values with the archived file and recording the reason.

Inspect generated changes against the previous version. Clear stale wheels from the release staging area by selecting only the intended version when packaging. Include the current wheel, sources, cases, docs, tests and example outputs. Exclude build caches, virtual environments, user results and controlled datasets.

Install the wheel into a separate environment and run from outside the checkout. Confirm that `python -m exdrag --version`, `--catalog`, the four cases and verification work there. Check the inventory example with `--strict` for exit code 2 and two pending effects. Replay a fresh archived case, then compare the computed report with its original. Record the wheel SHA-256, dependency versions, operating system, validation evidence and release owner in the study or release record.

For v0.4 and later, run `python -c "from examples.hoerner import make, Path; make(Path('sample_outputs/hoerner'))"` after reviewing a catalog change. Inspect the CSV differences before running the export regression. Check all three ATR bundles and preserve their unresolved effects.
