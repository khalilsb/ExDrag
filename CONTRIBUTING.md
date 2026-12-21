# Contributing

[README](README.md) · [CLAUDE.md](CLAUDE.md) · [Architecture](docs/development/architecture.md) · [Validation](docs/development/validation.md) · [Changelog](CHANGELOG.md)

## Set up

```sh
python -m venv .venv
.venv/Scripts/activate              # Linux or macOS: source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m unittest discover -s tests
pyflakes exdrag examples tests
```

CI runs the same two checks on Linux and Windows with the oldest and newest supported Python.

## Make a change

1. Branch from `main`. One topic per branch and pull request.
2. Reproduce the issue or behavior with a small case and a test.
3. Put logic in the library, not in the CLI or the examples, so every route gives the same number. Respect the [layers](docs/development/architecture.md).
4. Update the docs in the same change: guide for usage, theory for equations, examples for results. Add new pages to [docs/README.md](docs/README.md).
5. Add a changelog line under *Unreleased*.
6. Fill in the pull request template, including the numerical impact.

## Add a geometry or correlation

1. Identify the domain, geometry, axes, units, pressure basis, force direction, reference area, interaction assumptions and source revision.
2. Add the geometry to `exdrag/schema.py` and its literal to `Geometry`. Write the method in `exdrag/methods/` using `coefficient(...)` or `Estimate`, raising `Unsupported` outside the domain. Return one item's force. Register it once in `methods.LOCAL`, stating whether it needs an edge thickness or the power-law edge.
3. Put coefficients in `exdrag/data/empirical.json` with source page, symbol, basis and geometry, and bump the catalog version. Keep unreviewed data under `benchmarks`. Check licensing before packaging.
4. Test an independent hand calculation, domain boundaries, wrong orientation, zero and reference limits, count and projection, ownership and a refusal. Inspect the ledger and HTML through the CLI.
5. Rerun matched cases and report force, count and coverage changes, including eligibility. Add the method to the [methods table](docs/theory/methods.md#summary).

## Change a figure

Figures in `docs/figures/` are built from the package by [`examples/figures.py`](examples/figures.py). Edit the script, then

```sh
python -m examples.figures
```

and inspect the SVGs in a browser. `tests/test_docs.py` fails if a committed figure differs from a fresh build, so a model change that moves a curve forces the figure, and the doc beside it, to be reviewed.

## Regenerate reference outputs

`sample_outputs/` holds frozen reference bundles. Regenerate them only for a stated reason, such as a format change, and record in the pull request what changed and why. Never regenerate to make a test pass.

```sh
python -c "import json, pathlib, exdrag; pathlib.Path('docs/case.schema.json').write_text(json.dumps(exdrag.Case.model_json_schema(), indent=2), encoding='utf-8')"
python -m exdrag cases/example_case.yaml --strict -o sample_outputs/example_case
python -m exdrag cases/step_curve.yaml --strict -o sample_outputs/step_curve
python -m exdrag cases/regional_cruise.yaml -o sample_outputs/regional_cruise
python -m exdrag cases/aircraft_inventory.yaml -o sample_outputs/aircraft_inventory
python -m exdrag --catalog > sample_outputs/empirical_catalog.json
python -m examples.sweep
python -c "import shutil; shutil.copyfile('results/lap_sensitivity.csv','sample_outputs/lap_sensitivity.csv')"
```

After a catalog change, rebuild the Hoerner review with `python -c "from examples.hoerner import make, Path; make(Path('sample_outputs/hoerner'))"` and inspect the CSV differences. `sample_outputs/atr42_inventory/matrix.csv` is a frozen file from before the 0.2 format change. Do not regenerate it.

## Release

1. Set the version in `exdrag/version.py`. The case schema and catalog have their own identifiers.
2. Move *Unreleased* in the changelog under the new version. Describe changed inputs or outputs and the migration.
3. Build with `python -m pip wheel --no-deps --wheel-dir dist .`.
4. Install the wheel into a clean environment and run from outside the checkout: `python -m exdrag --version`, `--catalog`, the four reference cases and `--verify` on each. `aircraft_inventory --strict` must exit 2 with two open effects. Replay a fresh archived case and compare with its original.
5. Record the wheel SHA-256, dependency versions, operating system and evidence in the [release record](docs/development/release-record.md#releases).

Ship the wheel, sources, cases, docs, tests and sample outputs. Never ship build caches, virtual environments, user results or controlled data.
