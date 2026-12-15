# ExDrag roadmap

The program needs to answer three questions at every design review. Which physical features changed? What changed in the drag model? How much of the reported difference can the available evidence support?

The sequence below proposes priorities and exit criteria. Milestone names identify decision points. Dates, acceptance tolerances and organizational ownership belong to the program.

## Current release · 0.4.0

The [critical review](docs/VALIDATION.md) records the current limits. The tool runs individual cases, supplied curves, prescribed cooling states and fixed-flow sensitivity sweeps. It tracks explicit scope, external ownership, input and catalog identity, and run integrity. Screening estimates still depend on independently reviewed geometry and local-flow assumptions.

## Next engineering releases

The [v0.5 development inventory](docs/ATR42_INVENTORY.md) exercises prescribed operating conditions and illustrative drawing limits. [Saved-run comparisons](docs/PROGRAM_WORKFLOW.md#compare-saved-runs) flag coverage changes and reconcile a synthetic CFD transfer. Measured surveys, externally validated ownership transfers and powered flow validation remain open.

The [manufacturing sensitivity study](docs/ATR42_INVENTORY.md#rank-manufacturing-tolerances) ranks isolated changes within each phase. The leading assumptions for measurement review are equivalent sand-grain height on the cowls and partial ring seam thickness on the barrel. Survey import, calibrated texture response and production distributions remain open.

The [local-flow study](docs/LOCAL_FLOW.md) exercises prescribed slipstream and supplied profile inputs. Direct CFD ingestion, mesh sensitivity and validation of the powered local flow remain open.

| Priority | Proposed deliverable | Completion evidence |
|---|---|---|
| P0 · Source quality | Independently repeat the [Hoerner readings](docs/HOERNER.md) and reconcile them with NACA TM 1299. Seek a separate matched test for the cruise groove at e/δ = 0.30. Record axis transforms, pressure basis, test geometry and reading precision. | Two independent readings or source tables agree within a documented reading tolerance. Hold back a series or condition. Report force and count errors and rejected cases. |
| P0 · Configuration differences | Extend the fixed-scope ATR example to compare two saved runs by physical effect, including added, removed, reclassified, newly resolved or transferred effects. Check reference area, operating point, symmetry and baseline ownership. | A known transfer into CFD changes the ledger owner without changing reconstructed total drag. An unmatched operating point blocks a like-for-like savings claim. |
| P0 · Flight conditions | Implemented in v0.5 development as the typed [operating point](docs/CASE_FORMAT.md#operating-point), with batch runs through `exdrag-study`. Earlier case formats are not read. Remaining work covers incidence, sideslip, CG, flap setting and asymmetric power. | The nine-point ATR-scale matrix replays against archived values. A case with mismatched power or trim is rejected before export and names the field. |
| P1 · Flow interface | Import FUN3D wall fields and upstream profiles with units, surface IDs, interpolation error and edge-detection quality. Preserve the flat-plate fallback explicitly. | Recover known profiles, reject separated or ambiguous stations, and repeat at two meshes. Compare inboard, propwash and outboard stations. |
| P1 · Seals and cooling | Add matched-lift hinge and side-gap data, pressure-driven leakage paths and coupled heat-exchanger maps. Define interfaces with propulsion and thermal analysis. | Reconcile exterior force, stream force, pressure recovery, mass and heat at two flow settings. Demonstrate no duplicate ram drag, fan power or core loss. |
| P1 · Manufacturing | Import measured seams and texture surveys. Link a feature to drawing revision and inspection station. Add partially overlapping transition footprints and uncertain finish response. | Reconstruct one as-built wing strip from a controlled survey. Repeat with known perturbations and check transition area conservation. |
| P2 · Uncertainty and performance | Separate metrology, operating-point and model uncertainties. Represent shared tooling and finish batches. Export approved case increments for the performance model. | Reproduce seeded samples, demonstrate convergence, and reconcile integrated mission energy against independent phase calculations. |

## Program milestones

| Decision | Deliverable and proposed lead | Exit review |
|---|---|---|
| Concept and PDR | Aerodynamics owns a scoped drag budget, baseline bridge, uncertainty scenarios and unpriced items. | Trace every in-scope feature to a method, a responsible external model or a named open issue. Preserve one reproducible concept snapshot. |
| CDR and manufacturing release | Aerodynamics and manufacturing define joint tolerances and finish zones. Thermal and propulsion owners agree on force boundaries. | Review nominal and limiting tolerances against evidence at the controlling conditions. State which choices still depend on test. |
| First article and ground test | Quality and flight sciences link serial-specific surveys, rig data, seal state and actual hardware to each test case. | Recreate the as-flown inventory and explain differences from the released drawing configuration. |
| Flight test and performance release | Flight sciences maintains matched condition reductions, independent validation points, residuals and model versions. | Review bias and uncertainty by condition. Reproduce the performance handoff and retain the previous release for rollback. |
| Entry into service and continuing support | Product support tracks repairs, finish aging, seal wear and modifications by aircraft applicability. | Reproduce pre- and post-change totals, document inspection triggers and retain the release applicable to every affected aircraft. |

## Dependencies and deferrals

Source recovery and configuration comparison can proceed in parallel. Start the flow importer after station definitions and operating-point fields stabilize. Use measured uncertainties before publishing fleet percentiles. Defer automated tolerance optimization until the relevant method, transition behavior and cost assumptions have review evidence.

The [program workflow](docs/PROGRAM_WORKFLOW.md) describes how to manage revisions and comparisons manually with this release.
