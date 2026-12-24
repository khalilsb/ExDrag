# ExDrag documentation

| Section | Page | Read it to |
|---|---|---|
| **Guide** | [Getting started](guide/getting-started.md) | Install, run a case, read the output |
| | [Case format](guide/cases.md) | Write a case: fields, units, ownership, outputs |
| | [Full-aircraft input](guide/aircraft-inventory.md) | Enter a whole aircraft as a workbook or CSV tables, from the survey checklist to a plan |
| | [Studies](guide/studies.md) | Run inventory plans, sensitivity rankings, local-flow variants and increment tables; commands and outputs for every study |
| | [Uncertainty studies](guide/uncertainty.md) | State distributions and read the spread by source |
| | [As-built studies](guide/as-built.md) | Rebuild a measured article, with bias, guard bands, repeats and area weights |
| | [Inspection exports](guide/inspection-exports.md) | Read readings straight from an inspection system's CSV |
| | [Standard CFD output](guide/cfd-output.md) | Set up the FUN3D export for a bare-airframe case |
| | [Program workflow](guide/program-workflow.md) | Use ExDrag through design, test and service |
| | [Review record](guide/review-record.md) | Record a drag decision and its evidence |
| | [Glossary](glossary.md) | Look up a term: one name per thing |
| **Theory** | [Force accounting](theory/accounting.md) | Follow how features become counts, coverage and comparisons |
| | [Methods](theory/methods.md) | Check each correlation's equations, basis and limits |
| | [Flow and atmosphere](theory/flow.md) | Check flight conditions, plates, profiles and roughness |
| | [Study equations](theory/studies.md) | Check the ranking, sampling and as-built arithmetic |
| | [Sources](theory/sources.md) | Trace the Hoerner readings and other references |
| **Worked examples** | [ATR 42 joints](examples/atr42-joints.md) | Follow one aircraft-scale case by hand |
| | [ATR 42 inventory](examples/atr42-inventory.md) | Review a 70-effect plan and its tolerance ranking |
| | [ATR 42 local flow](examples/atr42-local-flow.md) | See how local flow assumptions move the ranking |
| | [ATR 42 uncertainty](examples/atr42-uncertainty.md) | See how stated uncertainty spreads the counts, by source kind and by source, and what a shared paint lot does |
| | [ATR 42 as built](examples/atr42-as-built.md) | Rebuild one wing from measured readings, and see how firmly the readings fix it |
| | [ATR 42 increment table](examples/atr42-increments.md) | Read a drag-increment table over altitude and Mach |
| | [Filled review record](examples/review-record.md) | See the template completed for one limit change |
| **Development** | [Architecture](development/architecture.md) | Find where a change belongs in the code |
| | [Validation](development/validation.md) | See what has been checked and what remains open |
| | [Release record](development/release-record.md) | See what each refactor and release was checked against |
| | [Roadmap](development/roadmap.md) | Plan capability against program milestones |
| | [Contributing](../CONTRIBUTING.md) and [changelog](../CHANGELOG.md) | Make a change, add a method, cut a release; see what each release changed |
| **History** | [Original design plan](history/excrescence-drag-plan.md) | Read the research proposal that started the project |

## Where to start

| You are | Read in this order |
|---|---|
| New to ExDrag | [Getting started](guide/getting-started.md) → [case format](guide/cases.md) → [inventory example](examples/atr42-inventory.md) → [full-aircraft input](guide/aircraft-inventory.md) → [studies](guide/studies.md) → [program workflow](guide/program-workflow.md) |
| Checking the equations | [Force accounting](theory/accounting.md) → [flow and atmosphere](theory/flow.md) → [methods](theory/methods.md) → [study equations](theory/studies.md) → [sources](theory/sources.md) → [validation](development/validation.md) |
| Changing the code | [Contributing](../CONTRIBUTING.md) → [architecture](development/architecture.md) → [validation](development/validation.md) → [release record](development/release-record.md) |

## Conventions used throughout

- **SI inside the solver.** Altitude in feet and speed in knots appear only in flight-condition inputs.
- **Positive force is drag.** Negative increments are kept, never clipped.
- **One count** is $\Delta C_D = 10^{-4}$ on the case's reference area $S_{ref}$.
- **Missing is null.** An unavailable estimate stays blank and is listed. It is never treated as zero.
- **Symbols.** $q$ is dynamic pressure, $\delta$ boundary-layer thickness, $h$ feature height, $C$ a method coefficient on its stated basis, $N$ the item count.

Figures in `figures/` are generated from the package by `python -m examples.figures`. The documentation tests fail if a committed figure differs from a fresh build or if any relative link is broken.
