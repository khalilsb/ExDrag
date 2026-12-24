# Getting started

[Docs](../README.md) · [Case format](cases.md) · [Studies](studies.md)

## Install

ExDrag needs Python 3.10 or later, Pydantic 2 and PyYAML 6. Install from the repository root into a project environment.

```sh
python -m venv .venv
.venv/Scripts/activate              # Linux or macOS: source .venv/bin/activate
python -m pip install -e ".[dev]"   # dev adds the lint tool used by the tests and CI
python -m unittest discover -s tests
```

To [read `.xlsx` input tables](aircraft-inventory.md), add the `excel` extra: `python -m pip install -e ".[excel]"`.

**Windows without a terminal.** Double-click `Run_ExDrag.cmd`. It creates `.venv`, installs the project, runs the nine-case ATR-scale matrix and opens `results/atr42_matrix/index.html`. The first run needs access to a package index. A frozen copy of that report is in [`sample_outputs/atr42_matrix`](../../sample_outputs/atr42_matrix/index.html).

## Run one case

```sh
python -m exdrag cases/example_case.yaml --strict -o results/lap
```

The console prints each ledger row with its status, force and counts. Open `results/lap/summary.html` for the readable report. The folder holds six files, described under [outputs and replay](cases.md#outputs-and-replay): the report, the ledger, the result as JSON, the validated input, the coefficients used and a manifest of hashes.

## Read the report

`summary.html` answers where the drag is before you open a CSV. This is drag by zone from `cases/regional_cruise.yaml`:

![Evaluated drag by zone, supplied and screening stacked](../figures/report_zones.svg)

| Section | What it tells you |
|---|---|
| Totals and coverage | The evaluated subtotal, and how many rows are priced, held elsewhere, unresolved or missing |
| Supplied and screening | How much of the subtotal comes from values you gave, and how much from screening methods |
| Where the drag is | The same subtotal by zone and by method. Past ten bars the smallest are summed |
| Open items | Every unresolved row with its zone, owner and reason, and every expected effect no row declares |
| Contributions and excluded rows | Each row with its method, source and note |

Printing the page gives one summary sheet: it lists the first eight open items and leaves the last section to `ledger.csv`.

## Check and verify

`python -m exdrag --check cases/example_case.yaml` [lists input errors](cases.md#check-before-running) without writing anything. `python -m exdrag --verify results/lap` confirms the folder is intact. `--strict` returns exit code 2 when coverage is incomplete, after writing the run.

## Choose an example

| Input | What it exercises | Result |
|---|---|---|
| [`example_case.yaml`](../../cases/example_case.yaml) | One lap, traceable by hand | 0.107427 counts |
| [`step_curve.yaml`](../../cases/step_curve.yaml) | A supplied edge-pressure curve | 0.012000 counts, invented data |
| [`regional_cruise.yaml`](../../cases/regional_cruise.yaml) | Several effects and a cooling stream | 3.750759 counts, one groove unresolved |
| [`aircraft_inventory.yaml`](../../cases/aircraft_inventory.yaml) | Components against an expected scope | 1.049309 counts, two effects unresolved |
| [`atr42_600.yaml`](../../cases/atr42_600.yaml) | Published ATR 42-600 area and cruise point | 0.505392 counts, four effects unresolved |
| [`atr42_inventory.yaml`](../../cases/atr42_inventory.yaml) | A 70-effect plan at three phases | 0.756008 counts at cruise, 50 unresolved |

Each subtotal covers only its own declared scope. Different examples cannot be compared with each other.

## Run the example studies

| Command | Cases | Open |
|---|---|---|
| `python -m examples.atr42_matrix` | 9: three ISA points, three scenarios | `results/atr42_matrix/index.html` |
| `python -m examples.atr42_inventory` | 9: three phases, three scenarios | `results/atr42_inventory/index.html` |
| `python -m examples.atr42_sensitivity` | 45: adds isolated tolerance limits | `results/atr42_sensitivity/index.html` |
| `python -m examples.atr42_flow` | 135: three flow assumptions | `results/atr42_flow/index.html` |
| `python -m examples.atr42_uncertainty` | 5,200 cruise samples: four source kinds, eight single sources and all together | `results/atr42_uncertainty/index.html` |
| `python -m examples.atr42_as_built` | 6: drawing and as built, three phases | `results/atr42_as_built/index.html` |
| `python -m examples.atr42_as_built_uncertainty` | 4,400 cruise samples of the as-built wing, by record, surface and instrument | `results/atr42_as_built_uncertainty/index.html` |
| `python -m examples.atr42_increments` | 126 grid points: three phases, six altitudes, seven Mach numbers | `results/atr42_increments/index.html` |
| `python -m examples.atr42` | 3 joint profiles at cruise | `results/atr42/comparison.csv` |
| `python -m examples.hoerner` | Source chart review | `results/hoerner/Hoerner_Review.html` |

For your own inputs use `exdrag-study`. See [studies](studies.md).

## Use from Python

```python
from exdrag import evaluate, load_case, verify_results, write_results
from exdrag.studies.sweep import sweep

case = load_case("cases/example_case.yaml")
result = evaluate(case)
print(result["evaluated_subtotal"]["counts"])          # 0.107427...
print(sweep(case, "panel_01_aft", "signed_height_m", [-0.0003, -0.0006]))
write_results(case, result, "results/python-lap")
assert verify_results("results/python-lap") == result
```

`evaluate` returns a JSON-compatible dictionary. `write_results` recomputes before saving and refuses a result that does not match its case.

## Next steps

- Write your own case with the [case format](cases.md).
- Enter a whole aircraft as [workbook or CSV tables](aircraft-inventory.md).
- Set up a controlled study with the [program workflow](program-workflow.md).
- Check whether a method applies with [methods](../theory/methods.md).
