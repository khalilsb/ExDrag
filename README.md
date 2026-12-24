# ExDrag

**Traceable excrescence drag buildup for aircraft programs · v0.12.0 · Python 3.10+**

ExDrag estimates the drag of small surface features: steps, gaps, fasteners, finish, lost laminar flow and cooling flows. Each feature is reported as force, drag area, $\Delta C_D$ and drag counts against a named aerodynamic baseline. Every row keeps its method, pressure and area basis, owner and coverage status. Engineers can then explain each change in drag between design revisions, production surveys and flight-test configurations.

```mermaid
flowchart LR
    C["Case<br/>baseline · flight condition<br/>stations · features"] --> M["Methods<br/>force per item"]
    M --> L["Ledger<br/>× count · signed · owner"]
    L --> N["Normalize<br/>ΔCD = ΣD / (q∞ S_ref)"]
    N --> R["Verified run<br/>report · ledger · HTML · manifest"]
    R --> X["Compare runs<br/>matched condition and scope"]
```

The methods are historical correlations and engineering closures for screening and sensitivity studies. Their limits and validation status are documented. Independent aircraft-level validation is still open.

## Install and run a first case

```sh
python -m venv .venv
.venv/Scripts/activate        # Windows. On Linux or macOS: source .venv/bin/activate
python -m pip install -e .
python -m exdrag cases/example_case.yaml --strict -o results/lap
python -m exdrag --verify results/lap
```

The 0.6 mm aft-facing lap gives **3.222796 N**, **0.0006445593 m²** and **0.107427 counts**. One count is $10^{-4}$ in aircraft drag coefficient. Open `results/lap/summary.html` for the report. On Windows, double-clicking `Run_ExDrag.cmd` sets up the environment and opens a nine-case study. See [getting started](docs/guide/getting-started.md).

## What it does

| Task | Command or entry point |
|---|---|
| Evaluate one configuration at one flight condition | `python -m exdrag case.yaml -o folder` |
| List every input error before running | `python -m exdrag --check case.yaml`, `exdrag-study check plan.yaml` |
| Check a saved run has not changed | `python -m exdrag --verify folder` |
| Compare two saved runs by physical effect | `python -m exdrag --compare before after -o folder` |
| [Enter a whole aircraft as a workbook or CSV tables](docs/guide/aircraft-inventory.md) | `exdrag-study template -o aircraft.xlsx`, `exdrag-study import aircraft.xlsx -o plan` |
| Run every phase and scenario of an inventory plan | `exdrag-study inventory plan.yaml -o folder` |
| Rank manufacturing tolerances one at a time | `exdrag-study sensitivity plan.yaml -o folder` |
| Repeat the ranking under prescribed local flow | `exdrag-study flow plan.yaml flow.yaml -o folder` |
| Sample stated uncertainty by source kind and by source, with shared batches | `exdrag-study uncertainty plan.yaml uncertainty.yaml -o folder` |
| Rebuild a measured article and compare it with the drawing | `exdrag-study as-built plan.yaml measurements.yaml -o folder` |
| Show how firmly the readings fix the as-built drag | `exdrag-study uncertainty plan.yaml uncertainty.yaml --measurements measurements.yaml -o folder` |
| Tabulate the increment over flight conditions for a performance model | `exdrag-study increments plan.yaml grid.yaml -o folder` |
| Use from Python | `from exdrag import load_case, evaluate, write_results` |

## Documentation

The [documentation index](docs/README.md) lists every page.

| Start here | |
|---|---|
| [Getting started](docs/guide/getting-started.md) | Install, run, read the output |
| [Case format](docs/guide/cases.md) | Every input field and output file |
| [Studies](docs/guide/studies.md) | Inventory plans, sensitivity ranking, local-flow variants, uncertainty, as-built rebuilds and increment tables |
| [Program workflow](docs/guide/program-workflow.md) | Using ExDrag from concept to service |
| [Force accounting](docs/theory/accounting.md) and [methods](docs/theory/methods.md) | Equations, figures, sources and domain limits |
| [Validation](docs/development/validation.md) | What has been checked and what remains open |
| [Contributing](CONTRIBUTING.md) | Development workflow, tests and releases |

## Repository layout

| Path | Contents |
|---|---|
| `exdrag/` | The library: case schema, methods, ledger, saved runs, comparisons and `studies/` |
| `cases/` | Example inputs. All geometry is illustrative. |
| `examples/` | Scripts that run the example studies and build the documentation figures |
| `sample_outputs/` | Frozen reference results used by the tests |
| `tests/` | Unit, regression, layout and documentation tests |
| `docs/` | Guides, theory, worked examples, development records and figures |

[Changelog](CHANGELOG.md) · [Roadmap](docs/development/roadmap.md) · [Guidance for Claude Code](CLAUDE.md)
