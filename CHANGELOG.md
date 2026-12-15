# Release history

## Unreleased · v0.5 development

- Replaced the free-text `study.operating_point` with a typed [flight condition](docs/CASE_FORMAT.md#operating-point) shared by cases and plans. It covers altitude, airspeed, ISA temperature offset, mass, lift, trim, propeller state and cooling schedule. Cases whose freestream disagrees with the declared condition are rejected. Comparisons name each differing physical field and ignore the `source` note. Reports list undeclared fields. A zero-airspeed ground state is accepted.
- **Format change.** The case schema is 0.2 and the inventory plan version is 2. Earlier cases, plans and saved runs are not read. The source version is 0.5.0.dev0. Reference bundles were regenerated. Their ledgers are byte-identical and no drag value changed.
- Arranged the package in [enforced layers](docs/ARCHITECTURE.md). Plan, local-flow, ranking and sweep code moved into `exdrag.studies`. `exdrag.study` still works. The development-only paths `exdrag.inventory`, `exdrag.local_flow` and `exdrag.sensitivity` became `exdrag.studies.plan`, `.local_flow` and `.ranking`.
- Replaced three matched-condition checks with `exdrag.matching`. Error messages now name the first differing field. Local methods register once with their thickness requirement.
- Study reports take their heading from the plan configuration, with no aircraft names in the library. Only the study `index.html` pages and the manifests that hash them changed. All numerical files are byte-identical.
- Shared one spreadsheet-safe CSV writer and one manifest writer and checker (`exdrag.artifacts`) across runs, comparisons and studies. Outputs are byte-identical.
- Moved the inventory, sensitivity and local-flow study engines into the `exdrag.studies` package and added the `exdrag-study` command. The example runners keep their commands, defaults and importable names. Regenerated studies are byte-identical to the previous source revision. No solver, catalog, input or reference output changed.

- Added a [local-flow sensitivity study](docs/LOCAL_FLOW.md) with prescribed phase-specific edge speeds, upstream profile reduction, optional supplied smooth-wall shear and manufacturing rankings for three flow assumptions.

- Added [manufacturing sensitivity rankings](docs/ATR42_INVENTORY.md#rank-manufacturing-tolerances) for isolated tolerance groups, including signed slopes, combined-scenario checks, linked case reports and replay. The existing inventory and solver inputs remain unchanged.

- Added [saved-run comparisons](docs/PROGRAM_WORKFLOW.md#compare-saved-runs), coverage classifications, explicit baseline reconciliation and verifiable CSV and JSON exports. Run this command from source. The archived wheel still supports its original CLI.

- Added the [ATR-scale assembly study](docs/ATR42_INVENTORY.md) with versioned inventory and operating point inputs, deterministic manufacturing limits, matched effect deltas and batch replay. The study compiles to ordinary schema 0.1 cases.
- Shared the first matrix's ISA calculation and isolated geometry copies for repeated components. Existing inputs and snapshots need no migration. No drag correlations, catalog entries, reference outputs or release binaries changed.

## 0.4.0 · Hoerner register and ATR 42-600

- Added manual readings of 17 figures in chapter V, a CSV export, original numerical plots and two bounded reference lookups. The catalog revision is 2026.12.2.
- Added `sheet_joint` with individually identified figures. Earlier cases keep their prior numerical path. The input schema stays at 0.1 with a new geometry discriminator. Older releases cannot load the new example. Reruns change package and catalog identities.
- Added a public-datum ATR case with assumed details, fixed-flow comparisons and explicit missing effects. See [case notes](docs/ATR42.md).


## 0.3.0 · Program traceability review

- Added optional `study` context and expected effects. Missing expected keys appear in `missing_effects`, the CLI and HTML. The strict exit condition covers these gaps. Existing inputs may omit the record.
- Added per-run software and catalog versions and deterministic checksums. The writer checks the result against the current input. The output includes a catalog snapshot and a manifest. Added `--archive`, `--verify` and `--version`.
- Corrected the TN 695 interpretation of measured `delta99`. With the same height and thickness value, a case inside the domain now uses $0.99^2$ times the previous top pressure, a 1.99% reduction. At the immersion boundary, the conversion can also change eligibility. Other recognized full-edge inputs retain their interpretation.
- Restricted thickness-dependent methods to `delta99`, `historical_power_law_edge` and `one_seventh_power_edge`. Check legacy free-text labels against the originating flow data. Unsupported labels remain visible as unresolved.
- Reworked the README and added the program workflow, input and methods references, review template, validation status, contributor guidance, CLAUDE.md and roadmap. Added an expected inventory to the synthetic assembly example.

### Migrating a previous run

1. Preserve the old wheel, dependency versions and archived inputs. The package release is 0.3.0. The input still uses `schema_version: "0.1"`. The older reader may reject the new optional study block.
2. Reproduce the prior result in its original environment. For pre-0.3 runs retain the original report and snapshot together. The new verification command expects a manifest.
3. Review the units and thickness labels before rerunning. Assign an independent survey scope and record the applicable geometry, flow and configuration. Recompute any historical TN 695 result based on delta99 and inspect changes to unresolved rows.
4. Write to a new output path. Compare signed effects, coverage and model-owner transfers. Update JSON consumers to tolerate additive fields and inspect `missing_effects` as well as `unresolved`. Keep the prior handoff available.

## 0.2.0 · Inventory and local flow

Added component records, analytic plate estimates, roughness screening, a circular cavity curve adapter and an empirical source catalog. The catalog distinguishes active historical coefficients and approximate comparison readings.

## 0.1.0 · Initial calculation library

Introduced typed cases, a force ledger, joint and groove screening, installed drag areas, transition strips, cooling streams, one-at-a-time sweeps and output reports.
