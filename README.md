# ExDrag

**Development workspace** · [Start here](START_HERE.md) · [Nine-case study](sample_outputs/atr42_matrix/index.html) · [Codex project guidance](AGENTS.md)

**Aircraft excrescence drag buildup · v0.5 development · Python 3.10+**

The [v0.5 development study](docs/ATR42_INVENTORY.md) expands the ATR-scale example to 70 physical keys with reusable assemblies, six groups of manufacturing limits and three matched ISA conditions. Run it from the source checkout.

```sh
python -m examples.atr42_inventory
python -m examples.atr42_inventory --verify results/atr42_inventory
```

Open `results/atr42_inventory/index.html` for the nine scenarios and per-effect comparisons. Nominal cruise evaluates 0.756008 counts with 50 open effects. This synthetic inventory is separate from the original 0.505392-count study. The drag methods are unchanged from v0.4.0. The case format is now 0.2, which the released v0.4.0 wheel cannot read.

Run `python -m examples.atr42_sensitivity` for the [one-group-at-a-time study](docs/ATR42_INVENTORY.md#rank-manufacturing-tolerances). Open `results/atr42_sensitivity/index.html` to compare all six ranges within each phase and trace each result to its case. The largest sampled ranges come from cowl finish and fuselage ring thickness.

Run `python -m examples.atr42_flow` for the [local-flow study](docs/LOCAL_FLOW.md). Its separate report compares the freestream reference, station-specific surface flow and prescribed slipstream conditions across climb, cruise and descent.

The example runners supply the ATR inputs and default destinations. For another plan, the installed `exdrag-study` command takes explicit inputs and a destination. It also runs as `python -m exdrag.studies`.

```sh
exdrag-study inventory path/to/plan.yaml -o results/review-a
exdrag-study sensitivity path/to/plan.yaml -o results/review-b
exdrag-study flow path/to/plan.yaml path/to/flow.yaml -o results/review-c
exdrag-study flow --verify results/review-c
```

ExDrag estimates incremental streamwise force, drag area, aircraft $\Delta C_D$ and drag counts against a named baseline. Use it to rank manufacturing changes, check the effect of lost laminar flow and reconcile installation penalties with CFD, test data and the performance model. Each contribution carries its method, pressure and area convention, owner and disposition.

The current methods support screening and sensitivity analysis. The ATR 42-600 example combines a published reference area and cruise point with illustrative installation details. The other examples use synthetic inputs. Independent aircraft validation and the remaining chart extraction are open tasks in the [roadmap](ROADMAP.md).

## Run a reference case

From the extracted project root, use your Python environment. For a fresh environment, run `python -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on Linux or macOS.

```sh
python -m pip install -e .
python -m exdrag --version
python -m exdrag cases/example_case.yaml --strict -o results/lap
python -m exdrag --verify results/lap
```

The v0.4.0 release wheel installs with `python -m pip install dist/exdrag-0.4.0-py3-none-any.whl`. It reads only the earlier 0.1 case format, so use the source install for the cases in this checkout. Both installation paths use Pydantic 2.8–2.x and PyYAML 6.x. The wheel contains the calculation library and empirical data. The source bundle also contains cases, examples, tests and guides.

The 0.6 mm aft-facing lap should give **3.222796 N**, **0.0006445593 m²** and **0.107427 counts**. Open `results/lap/summary.html` in a browser. One count equals $10^{-4}$ of drag coefficient on the specified reference area.

## Hoerner data and ATR 42-600

[Source register](docs/HOERNER.md) · [144 CSV records](sample_outputs/hoerner/Hoerner_Data.csv) · [Charts and data tables](sample_outputs/hoerner/Hoerner_Review.html) · [ATR study](docs/ATR42.md)

Run `python -m examples.hoerner` to rebuild the review under `results/hoerner`. Run `python -m examples.atr42` for the three joint treatments alone. The direct CLI input is `cases/atr42_600.yaml`. Its 0.50539 counts cover five assumed contributions. Four effects remain open. Historical chart readings are reference data unless explicitly enabled by the method.

## Choose an example

| Input | Purpose | Expected behavior |
|---|---|---|
| [Single lap](cases/example_case.yaml) | Trace a calculation by hand | 0.107427 counts |
| [Step interpolation](cases/step_curve.yaml) | Exercise a supplied edge-pressure curve | 0.012000 counts using invented interpolation data |
| [Regional cruise](cases/regional_cruise.yaml) | Review multiple effects and a cooling stream | 3.750759 counts evaluated, one unresolved groove |
| [Aircraft inventory](cases/aircraft_inventory.yaml) | Track five assemblies against an expected scope | 1.049309 counts evaluated, door seal and elevator hinge pending |

Each subtotal belongs to its own example. The two inventory examples have different input scopes. See the [precomputed report](sample_outputs/aircraft_inventory/summary.html) and [ledger](sample_outputs/aircraft_inventory/ledger.csv).

## Start an aircraft study

1. Choose a baseline and a matched operating point. Record geometry revision, lift and trim convention, power, cooling demand and resolved force boundaries. Follow the [program workflow](docs/PROGRAM_WORKFLOW.md).
2. Review the [survey checklist](cases/Feature_Survey.csv) with design, manufacturing, thermal and flight sciences. Assign stable physical effect keys. Copy the inventory example into a controlled case folder and enter the applicable effects in `study.expected_effects`.
3. Assign each effect to ExDrag or the model that already captures it. A missing measurement can stay `unresolved`. Document the evidence for every external owner. See the [input guide](docs/CASE_FORMAT.md).
4. Save a revision-specific run. For an example, use the commands below once with a fresh destination.

```sh
python -m exdrag cases/aircraft_inventory.yaml --archive -o results/demo-r01
python -m exdrag --verify results/demo-r01
```

The archive option requires a new path. Default runs reuse `results/<case id>` and replace generated files. Use distinct paths for reviews. `--strict` returns exit code 2 after writing an incomplete run. Invalid inputs and file errors also return 2. Inspect the diagnostic and verify the intended run before consuming any saved output.

**Coverage has a defined scope.** `unresolved` lists feature IDs that lack estimates. `missing_effects` lists expected keys absent from the inventory. `declared_scope_only` means the declared inventory passed those checks. The engineering review determines whether the scope covers the aircraft. Omitting the optional study record removes the independent list check.

## Compare saved runs

To review two saved runs from the source checkout, see [matched comparisons](docs/PROGRAM_WORKFLOW.md#compare-saved-runs). For example, use the archived joint treatments with a fresh destination.

```sh
python -m exdrag --compare sample_outputs/hoerner/atr42/sharp sample_outputs/hoerner/atr42/rounded -o results/joints-review-01
python -m exdrag --verify results/joints-review-01
```

The three changed joint profiles give −0.26961 counts on the evaluated scope. Four effects remain open.

## Use from Python

```python
from exdrag import evaluate, load_case, verify_results, write_results
from exdrag.studies.sweep import sweep

case = load_case("cases/example_case.yaml")
result = evaluate(case)
print(result["evaluated_subtotal"])
print(sweep(case, "panel_01_aft", "signed_height_m", [-0.0003, -0.0006]))
write_results(case, result, "results/python-lap")
saved = verify_results("results/python-lap")
assert saved == evaluate(load_case("results/python-lap/case.snapshot.json"))
```

For a ten-point sweep run `python -m examples.sweep` at the project root. It holds the other case inputs fixed. The [methods guide](docs/METHODS.md) explains which physical changes require a new flow field or operating point.

## Find the right document

| Task | Document |
|---|---|
| Compare design revisions, flight-test configurations, repairs or fleet changes | [Program workflow](docs/PROGRAM_WORKFLOW.md) |
| Define a case, select units, interpret status or replay a run | [Case format and output contract](docs/CASE_FORMAT.md) |
| Check a coefficient, model assumption or data source | [Methods](docs/METHODS.md) and [original research](docs/Excrescence_Drag_Plan.md) |
| Assess the evidence and remaining risks | [Validation and critical review](docs/VALIDATION.md) |
| Record a decision and its limitations | [Review record template](docs/REVIEW_RECORD.md) |
| Plan capability development | [Roadmap](ROADMAP.md) |
| Change the code, test or package a release | [Contributing](CONTRIBUTING.md) and [Claude Code instructions](CLAUDE.md) |
| Upgrade a previous study | [Changelog](CHANGELOG.md) |
