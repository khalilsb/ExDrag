# Code layout

[README](../README.md) · [Methods](METHODS.md) · [Contributing](../CONTRIBUTING.md) · [Roadmap](../ROADMAP.md)

The package is arranged in layers. A module imports from its own layer or a lower one. The [layout tests](../tests/test_layout.py) enforce this, require a layer for every new module and check that each geometry has one method route.

| Layer | Modules | Responsibility |
|---|---|---|
| 5 · Entry points | `cli`, `studies.cli`, `study` | Commands, plus the released import path for the sweep |
| 4 · Studies | `studies/` | Compile plans into many cases, rank them, report and replay the batch |
| 3 · Saved runs | `io`, `artifacts`, `report`, `comparison` | Load inputs, write and verify bundles, compare two runs |
| 2 · Solver | `methods/`, `accounting`, `matching` | Force per feature, the ledger and the rule for matched cases |
| 1 · Inputs | `schema`, `conditions`, `provenance` | Case format, flight state, input and catalog identity |
| 0 · Foundations | `records`, `boundary_layer`, `roughness`, `empirical`, `version` | Strict validation base, flow relations, source data |

`studies.cli` sits with the other study modules in the test. `empirical.groove_reference` imports an interpolation helper from `methods` when called. It is reference-only and stays outside the ledger.

## Inside `studies/`

| Module | Role |
|---|---|
| `plan` | Versioned inventory plan. Expands assemblies, applies tolerances and compiles each phase and scenario to an ordinary case. |
| `local_flow` | Prescribed stations and supplied velocity profiles by phase |
| `ranking` | Isolated tolerance limits, ranges and combined-scenario reconciliation |
| `sweep` | One dimension of one feature |
| `common` | Matched differences by effect |
| `inventory`, `sensitivity`, `flow` | Runners. Each has `run(out, ...)` and `verify(out)`. |

## Where a change belongs

| Change | Location |
|---|---|
| New geometry and method | Geometry class in `schema.py`, function in `methods/`, one entry in `methods.LOCAL` |
| Flight-state field | `conditions.py`. The schema can use it without an import cycle. |
| What makes two cases comparable | `matching.py`. Callers name the study fields and any narrower baseline rule. |
| Saved file or manifest | `artifacts.py` writes and checks. The owning module lists its files. |
| New batch study | A runner in `studies/` with `run` and `verify`, then a command in `studies/cli.py` |
| Aircraft or program content | Plans and cases. The library contains no program names. Examples belong in `examples/` and `cases/`. |

## Known gaps for program use

These need a design decision or a format change before the related [milestone](../ROADMAP.md#program-milestones).

- The case reader accepts only the current schema version. Before controlled program data exist, a format change regenerates the examples. After that, it needs a reader for archived versions and a documented migration.
- Operating points are symmetric. Incidence, sideslip, CG, flap setting and unequal propeller power have no fields.
- Serial and modification applicability is free text.
- The empirical catalog is packaged. Controlled program data needs a separate, identified source that enters the provenance record.
- The three flow variants are fixed by the flow study format.
