# Roadmap

[Docs](../README.md) · [Validation](validation.md) · [Architecture](architecture.md)

At every design review the program needs three answers. Which physical features changed? What changed in the drag model? How much of the reported difference does the evidence support?

The priorities below set exit criteria. Dates, acceptance tolerances and ownership belong to the program.

## Status · 0.10.0

| Capability | State |
|---|---|
| Single cases, supplied curves, cooling streams, sweeps | Released in 0.1 and 0.2 |
| Scope, ownership, input and catalog identity, run integrity | Released in 0.3 |
| Inventory plans with phases, scenarios and tolerances | Released in 0.5. See [studies](../guide/studies.md). |
| Saved-run comparison by physical effect, with baseline bridge | Released in 0.5. See [program workflow](../guide/program-workflow.md#compare-saved-runs). |
| Manufacturing sensitivity ranking | Released in 0.5. See the [inventory example](../examples/atr42-inventory.md#tolerance-ranking). |
| Prescribed local flow and supplied profiles | Released in 0.5. See the [local-flow example](../examples/atr42-local-flow.md). |
| Typed flight condition (introduced with schema 0.2), with attitude, CG, flap and power per propeller | Released in 0.5. See [operating point](../guide/cases.md#operating-point). |
| CFD profile reduction: edge, thickness, quality, and mesh checks on the station and on the drag | Released in 0.5. See [extracted CFD profiles](../theory/flow.md#extracted-cfd-profiles). Edge stability added in 0.9. |
| Bodies on walls: effective pressure below and above the layer, Hoerner's square plate, supplied coefficients | Released in 0.6. See [wall body](../theory/methods.md#bodies-on-walls). Plane-wall drag only; installed antenna and probe data are still needed. |
| Partially overlapping transition footprints (schema 0.3) | Released in 0.6. See [transition strip](../theory/methods.md#surfaces-and-transition). Known perturbations conserve transition area. |
| Critical-onset comparison for rough walls | Released in 0.5. See the [onset regime](../theory/flow.md#rough-wall). The priced closure is unchanged until coupon data decide the onset. |
| `exdrag-study` command and layered package | Released in 0.5 |
| Format-neutral increment table over altitude, speed and ISA offset, by phase | Released in 0.7. See [increment tables](../guide/studies.md#increment-tables). Phases with fixed station overrides are refused; power reaches the table only as a label. |
| As-built rebuild from measured readings, linked to drawing revision and inspection station | Released in 0.6. See [as-built studies](../guide/studies.md#as-built-studies). The link is checked only where the plan has a tolerance for the key. The example readings are synthetic. |
| Seeded uncertainty: metrology, operating point and model, separated by kind, with convergence | Released in 0.6. See [uncertainty studies](../guide/studies.md#uncertainty-studies). The distributions in the example are synthetic. The [increment table](../guide/studies.md#increment-tables) is the performance export; an adapter to a performance tool's format is not started. |
| Shared tooling and finish batches, and sets by single source | Released in 0.7. A batch moves whole rows; scatter between the items of one row is not represented. |
| Listed values as an uncertainty distribution | Released in 0.8. See [uncertainty studies](../guide/studies.md#uncertainty-studies). |
| Inspection exports read directly, pinned by SHA-256 | Released in 0.9. See [inspection exports](../guide/studies.md#inspection-exports). An export in another layout maps its headings and states its delimiter, decimal mark and heading line, and from 0.10 its last line of data, so a trailer is cut off. Spreadsheet workbooks and text aligned without a delimiter are not read. |
| Instrument bias correction and gauge uncertainty, one draw per instrument | Released in 0.8. See [as-built studies](../guide/studies.md#as-built-studies). In the draws, repeatability comes from the scatter of the readings. Limits are also decided with a [guard band](../guide/studies.md#as-built-studies) from the remaining bias and, from 0.9, a stated repeatability. From 0.10 it can also be computed from repeats marked in an export, pooled within points. |
| Gap widths checked against their limits | Released in 0.10. See [as-built studies](../guide/studies.md#as-built-studies). A measured width is classified and guard-banded but not priced: no gap method takes it. Pricing one needs a 2-D groove curve or traceable gap data. |
| As-built uncertainty from resampled readings | Released in 0.7. See [how firmly the readings fix it](../examples/atr42-as-built.md#how-firmly-the-readings-fix-it). Gauge bias is added in 0.8, and from 0.10 a stated `representativeness` spread for readings that may not represent the whole surface. Also from 0.10, readings can be weighted by the area each stands for. Nothing splits a surface into regions. |

## Priorities

| Priority | Deliverable | Completion evidence |
|---|---|---|
| P0 · Source quality | Independently repeat the [Hoerner readings](../theory/sources.md) and reconcile them with TM 1299. Find a matched test for the cruise groove at $e/\delta = 0.30$. Record transforms, pressure basis, geometry and reading precision. | Two independent readings agree within a documented tolerance. A held-back series reports force and count errors. |
| P1 · Flow interface, remainder | The [standard CFD output](../guide/cfd-output.md) has run on one airframe, with and without power. Its sampler writes each line as a `kind: extracted` entry, and the stations behind the propeller as `powered` slipstream entries, so ExDrag needs no solver reader. Remaining: bind the entries to an inventory phase, assemble the per-case entries into a flow study with a coarse-mesh line in each entry, and add wing stations in the propwash. | A flow study priced from one real solution at inboard, propwash and outboard stations, with ExDrag's mesh check applied on two meshes |
| P1 · Seals and cooling | Matched-lift hinge and side-gap data, leakage paths, coupled heat-exchanger maps, interfaces to propulsion and thermal | Exterior force, stream force, recovery, mass and heat reconcile at two flow settings, with no duplicate ram drag, fan power or core loss |
| P1 · Manufacturing, remainder | Measured waviness and seam gaps once methods exist for them. | Rebuild one as-built wing strip from a controlled survey. |
| P1 · Archived formats | A reader for archived case schemas once controlled program data exist | Every archived bundle replays after a format change |
| P2 · Uncertainty and performance, remainder | Measured gauge capability, air-data tolerance and method validation in place of the synthetic example; as-built readings, instrument bias and listed values can already carry them. An adapter from the increment table to the performance tool's input format. | Mission energy reconciles with independent phase calculations. |

## Program milestones

| Decision | Deliverable and lead | Exit review |
|---|---|---|
| Concept and PDR | Aerodynamics: scoped drag budget, baseline bridge, uncertainty scenarios, open items | Every in-scope feature traces to a method, an external owner or a named open issue. One reproducible concept snapshot. |
| CDR and manufacturing release | Aerodynamics and manufacturing: joint tolerances and finish zones. Thermal and propulsion agree force boundaries. | Nominal and limiting tolerances reviewed at the controlling conditions. Choices still depending on test are stated. |
| First article and ground test | Quality and flight sciences: serial surveys, rig data, seal state and hardware linked to each case | The as-flown inventory is rebuilt and differences from the drawing configuration explained |
| Flight test and performance release | Flight sciences: matched reductions, independent validation points, residuals, model versions | Bias and uncertainty reviewed by condition. The performance hand-off reproduces. The previous release is kept. |
| Entry into service | Product support: repairs, finish aging, seal wear, modifications by applicability | Pre- and post-change totals reproduce. Inspection triggers documented. |

## Dependencies

Source recovery and the flow interface can proceed in parallel. Use measured uncertainties before publishing fleet percentiles. Defer automated tolerance optimization until the method, transition behavior and cost assumptions have review evidence.
