# Architecture

[Docs](../README.md) · [Contributing](../../CONTRIBUTING.md) · [Validation](validation.md) · [Roadmap](roadmap.md)

## Package layers

A module imports only from its own layer or a lower one. [`tests/test_layout.py`](../../tests/test_layout.py) enforces this, requires a layer for every new module and checks that each geometry type has exactly one method route.

```mermaid
flowchart TB
    L5["5 · Entry points<br/>cli · studies.cli · study · __main__"]
    L4["4 · Studies<br/>studies/"]
    L3["3 · Saved runs<br/>io · tables · svg · artifacts · report · comparison · check"]
    L2["2 · Solver<br/>methods/ · accounting · matching"]
    L1["1 · Inputs<br/>schema · conditions · provenance"]
    L0["0 · Foundations<br/>records · boundary_layer · profiles · roughness · empirical · version"]
    L5 --> L4 --> L3 --> L2 --> L1 --> L0
```

| Layer | Responsibility |
|---|---|
| 5 · Entry points | Commands, plus `exdrag.study`, the released import path for the sweep |
| 4 · Studies | Compile plans into many cases, rank, report and replay a batch |
| 3 · Saved runs | Load inputs, read delimited exports, check inputs, write and verify bundles, compare two runs, draw the SVG charts in their pages |
| 2 · Solver | Force per feature, the ledger and the matched-case rule |
| 1 · Inputs | Case format, flight state, input and catalog identity |
| 0 · Foundations | Strict record base, boundary-layer, profile-reduction and roughness relations, source data |

`empirical.groove_reference` imports an interpolation helper from `methods` when called. It is a reference reading, outside the ledger.

### Inside `studies/`

| Module | Role |
|---|---|
| `plan` | Versioned inventory plan. Expands assemblies, applies tolerances, compiles each phase and scenario to a case. |
| `local_flow` | Prescribed stations, supplied velocity profiles and extracted CFD lines by phase |
| `ranking` | Isolated limits, ranges and combined-scenario reconciliation |
| `sweep` | One dimension of one feature |
| `common` | Matched differences by effect |
| `check` | Every error of a plan before a study runs. The case half and the error lines are in `exdrag/check.py`. |
| `workbook` | Input tables to a plan: one description of the columns drives the reader and the blank template |
| `uncertainty` | Uncertainty statements, batches, resampled as-built readings and gauge bias, seeded draws per source, separation by kind and by source |
| `as_built` | Measurement records and instruments, bias correction, reduction, tolerance link, pricing by reading |
| `increments` | Flight-condition grid, blank points, held inputs, table identity |
| `inventory`, `sensitivity`, `flow`, `uncertainty`, `as_built`, `increments` | Runners, each with `run(out, ...)` and `verify(out)` |
| `cli` | `exdrag-study` |

## Where a change belongs

| Change | Location | Also update |
|---|---|---|
| New geometry and method | Geometry in `schema.py`, function in `methods/`, one entry in `methods.LOCAL` | [Methods](../theory/methods.md), JSON schema, tests |
| Flight-state field | `conditions.py` | [Case format](../guide/cases.md#operating-point), [flow theory](../theory/flow.md#flight-condition) |
| What makes two cases comparable | `matching.py` | [Accounting](../theory/accounting.md#comparing-two-saved-runs) |
| Plan or geometry field | Its column follows from the schema in `studies/workbook.py`; give a new dimension its table unit | [Full-aircraft input](../guide/aircraft-inventory.md) |
| Saved file or manifest | `artifacts.py` writes and checks. The owning module lists its files. | Output tables in the guides |
| New batch study | A runner in `studies/` with `run` and `verify`, and a command in `studies/cli.py` | [Studies](../guide/studies.md) |
| Coefficient or source data | `exdrag/data/empirical.json`, new catalog version | [Sources](../theory/sources.md) |
| Aircraft or program content | Plans and cases outside the library. Synthetic examples in `cases/` and `examples/`. | — |

## Repository layout

| Path | Contents | Rule |
|---|---|---|
| `exdrag/` | The package | No program names or program data |
| `cases/` | Synthetic and published-data example inputs | Comment each file with its source and its doc page |
| `examples/` | Runnable drivers, and `figures.py` for the doc figures | Thin wrappers over `exdrag` |
| `tests/` | `unittest` suite, including layout and docs checks | Every change adds or updates a test |
| `sample_outputs/` | Frozen reference bundles | Regenerate only with a stated reason. Never to make a test pass. |
| `docs/` | Guide, theory, worked examples, development, history | Links and figures are checked by `tests/test_docs.py` |
| `docs/figures/` | SVGs built by `python -m examples.figures` | Never edit by hand |
| `docs/case.schema.json` | JSON schema of the case format | Regenerate on a schema change |

## Known gaps for program use

These need a design decision or format change before the related [milestone](roadmap.md#program-milestones).

- The reader accepts only the current schema. Until controlled program data exist, a format change regenerates the examples. After that, archived versions need a reader and a documented migration.
- Serial and modification applicability is free text.
- The empirical catalog is packaged. Controlled program data needs a separate, identified source recorded in provenance.
- The flow variants are fixed by the flow-study format: three, and a fourth when an extracted line has a coarse mesh.
- Extracted CFD lines are read from YAML or JSON in solver units. There is no reader for solver output files, and none is planned: the [standard CFD output](../guide/cfd-output.md) writes the entries (see the [roadmap](roadmap.md)).
