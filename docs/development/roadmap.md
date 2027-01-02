# Roadmap

[Docs](../README.md) · [Validation](validation.md) · [Architecture](architecture.md)

At every design review the program needs three answers. Which physical features changed? What changed in the drag model? How much of the reported difference does the evidence support?

This page states what is released, what makes a buildup complete, and what is left. Each row links to its [issue](https://github.com/khalilsb/ExDrag/issues) and [milestone](https://github.com/khalilsb/ExDrag/milestones). Dates, acceptance tolerances and ownership belong to the program.

## Status · 0.14.0

| Capability | Since | Limit |
|---|---|---|
| Single cases, supplied curves, cooling streams, sweeps | 0.1 | Each source's domain; see [methods](../theory/methods.md) |
| Scope, ownership, input and catalog identity, run integrity | 0.3 | — |
| [Inventory plans](../guide/studies.md) with phases, scenarios and tolerances | 0.5 | — |
| [Saved-run comparison](../guide/program-workflow.md#compare-saved-runs) by physical effect, with baseline bridge | 0.5 | Requires identical local flow |
| [Manufacturing sensitivity ranking](../examples/atr42-inventory.md#tolerance-ranking) | 0.5 | One group at a time; combined scenarios check additivity |
| [Prescribed local flow and supplied profiles](../examples/atr42-local-flow.md) | 0.5 | — |
| [Typed flight condition](../guide/cases.md#operating-point) with attitude, CG, flap and power per propeller | 0.5 | Power enters no method; it is a label |
| [CFD profile reduction](../theory/flow.md#extracted-cfd-profiles): edge, thickness, quality, mesh checks | 0.5 | Edge stability from 0.9 |
| [Critical-onset comparison](../theory/flow.md#rough-wall) for rough walls | 0.5 | Comparison only until coupon data decide the onset ([#6](https://github.com/khalilsb/ExDrag/issues/6)) |
| [Bodies on walls](../theory/methods.md#bodies-on-walls) | 0.6 | Plane-wall drag; no interference with the parent body |
| [Generic shapes for fittings](../theory/methods.md#generic-shapes-for-fittings): rod, dome, blister | 0.12 | Plane-wall drag; no interference with the parent body |
| [Strut shape](../theory/methods.md#generic-shapes-for-fittings) for blade antennas, masts and probe stems | 0.13 | Junction term tested near $\delta/c = 0.1$; no interference with the parent body |
| [Sharp strips](../theory/methods.md#sharp-strips-across-the-flow) across the flow | 0.14 | Only the thin plate has an independent check; oblique strips, 45° to 90° to the flow, are unreleased |
| [Open pipe ends](../theory/methods.md#open-pipe-ends-vents-and-drains) for vents and drains | 0.14 | Five tested shapes; no interpolation between them |
| [Grooves over a range of widths](../theory/methods.md#grooves-and-cavities) | Unreleased | Checked against the same laboratory only; across the flow |
| [Circular blind holes](../theory/methods.md#grooves-and-cavities) | Unreleased | $D/\delta$ 0.6 to 7.15; two laboratories measured 0.50 to 1.40 times it |
| [Probe heads along the flow](../theory/methods.md#probe-heads-along-the-flow) | Unreleased | 5.7 to 15.6 diameters long, clear of the boundary layer; the stem is a separate `strut` |
| [Transition footprint union](../theory/methods.md#surfaces-and-transition) (schema 0.3) | 0.6 | Uniform strip; the band includes any wedge spread |
| [As-built rebuild](../guide/as-built.md) from readings, linked to drawing revision and station | 0.6 | Link checked only where the plan has a tolerance |
| [Seeded uncertainty](../guide/uncertainty.md) by kind and source, with convergence | 0.6 | Example distributions are synthetic |
| [Increment table](../guide/studies.md#increment-tables) over altitude, speed and ISA offset | 0.7 | Phases with fixed station overrides are refused; no adapter to a performance tool |
| Shared tooling and finish batches | 0.7 | A batch moves whole rows |
| As-built uncertainty from resampled readings | 0.7 | Nothing splits a surface into regions |
| Listed values as a distribution; instrument bias and gauge uncertainty | 0.8 | One draw per instrument |
| [Inspection exports](../guide/inspection-exports.md), pinned by SHA-256 | 0.9 | No spreadsheet workbooks or fixed-width text |
| Repeats, guard bands from computed repeatability, area weights, representativeness | 0.10 | — |
| Gap widths checked against limits | 0.10 | Checked, not priced: a measured width is not applied to `groove_range` |
| Charts in run, study and comparison pages; result figures in the docs | 0.11 | — |
| [Run report](../guide/getting-started.md#read-the-report): supplied and screening split, open items, one-page print | 0.13 | The as-built readings have no chart |
| [Check command](../guide/cases.md#check-before-running) for cases and plans | 0.12 | Skips the isolated limits a ranking adds |
| [Full-aircraft input](../guide/aircraft-inventory.md) from an Excel workbook or CSV tables | 0.12 | Phase station overrides and station reassignments have no sheet |

## To a complete buildup

**Measure of complete.** Every family on the [feature checklist](../../cases/Feature_Survey.csv) is either priced by an ExDrag method or held by a named external owner. A family whose rows are only unresolved is a gap in the buildup, however small its drag.

The 39 checklist rows, by family, against what prices them today:

| Family | Rows | Priced today by | Left |
|---|---:|---|---|
| Step | 1 | `plain_lap`, `sheet_joint`, `forward_joint`, `step_curve` | Edges not at 90° ([#63](https://github.com/khalilsb/ExDrag/issues/63)) |
| Combined joint | 4 | The step part, as above | The gap part and swept edges ([#63](https://github.com/khalilsb/ExDrag/issues/63)) |
| Panel | 8 | The steps around a panel; `groove_range` for gaps across the flow | Swept gaps, and gaps wider than 2.3 layers or deeper than their width ([#63](https://github.com/khalilsb/ExDrag/issues/63)) |
| Control gap | 5 | `groove_curve` with matched supplied data only | Hinge and side gaps under lift ([#63](https://github.com/khalilsb/ExDrag/issues/63)) |
| Fastener | 1 | `brazier_head`; `cavity` for an open round hole | Flush and countersunk heads, slotted screws: [no usable check yet](../theory/sources.md#fasteners) ([#64](https://github.com/khalilsb/ExDrag/issues/64)) |
| Fitting | 6 | `strut`, `rod`, `dome`, `blister` and `wall_body` on a plane wall, `axial_body` for probe heads, `installed_area` from a matched test | No usable open source found for wicks, wiper arms, long booms or interference with the parent body ([#65](https://github.com/khalilsb/ExDrag/issues/65)) |
| Finish | 3 | `rough_wall`, `finish_patch` | Onset review ([#6](https://github.com/khalilsb/ExDrag/issues/6)) |
| Cavity | 1 | `cavity` for a sharp circular blind hole; `cavity_curve` with supplied data | Small holes, $D/\delta < 0.6$, and high Reynolds number ([#63](https://github.com/khalilsb/ExDrag/issues/63)) |
| Wave, ridge, vent, leak | 4 | `sharp_strip`, for sharp strips at 45° to 90° to the flow; `vent_pipe`, for open pipe ends | Waves and other ridges; a method for leaks, which are [entered by hand](../guide/aircraft-inventory.md#leaks) ([#66](https://github.com/khalilsb/ExDrag/issues/66)) |
| Air path, inlet, outlet, propulsion | 6 | `cooling_stream`, or an external owner | Coupled exchanger maps (P1 · Seals and cooling) |

Counted from `cases/Feature_Survey.csv`. A row's family says what kind of feature it is, not whether it applies to a given aircraft.

### Method work, in order

Each group starts with a source search and a go or no-go under the P0 source rules: two independent readings, the pressure and area basis, the geometry, the domain, and a held-back check. Only published sources are used. A group with no usable source stays supplied-curve or external-owner until one is found.

| Order | Group | Checklist rows | Open sources named in the repo | Issue |
|---|---|---:|---|---|
| 1 | Gaps over a range of widths; edges not at 90° | 13 (5 control gap, 8 panel) | Hoerner V Figs. 20–22 and 26–29; NACA TM 1299 | [#63](https://github.com/khalilsb/ExDrag/issues/63) |
| 2 | Flush, countersunk and recessed fasteners; screws | 1 row, most items | Hoerner V Figs. 14–17; NACA TN 695 | [#64](https://github.com/khalilsb/ExDrag/issues/64) |
| 3 | Fittings: antennas, probes, lights, wicks, wipers, with interference | 6 | Hoerner III, V, VI, VIII and XV; NACA TR 451, TN 3038 | [#65](https://github.com/khalilsb/ExDrag/issues/65) |
| 4 | Waviness, ridges, leakage, vents and drains | 4 | Hoerner V Figs. 9 and 12; Hoerner IX Figs. 30–31 | [#66](https://github.com/khalilsb/ExDrag/issues/66) |

Gap pricing is already blocked on this search: the cruise groove at $e/\delta = 0.30$ has no matched test (P0). `groove_range` can price it from tests at other widths, if its type is changed.

**Source policy.**

- Many checklist rows cite ESDU items. They are not open sources, so those rows have no open source yet and stay supplied-curve or external-owner.
- AGARDograph 264 is [background only](../theory/sources.md) today. Taking coefficients from it is a policy change, decided in a group's go or no-go and recorded in the source register. It is not assumed.

**Also needed for a complete buildup.**

- A stated compressibility limit. The plate, roughness and empirical methods are incompressible, and no method checks Mach number today.
- Interference between neighbouring features. Every method prices one item alone, apart from what a matched `installed_area` carries.

## Priorities

| Priority | Deliverable | Completion evidence | Issue |
|---|---|---|---|
| P0 · Source quality | Independently repeat the [Hoerner readings](../theory/sources.md) and reconcile them with TM 1299. Find a matched test for the cruise groove at $e/\delta = 0.30$. Record transforms, pressure basis, geometry and reading precision. | Two independent readings agree within a documented tolerance. A held-back series reports force and count errors. | [#5](https://github.com/khalilsb/ExDrag/issues/5) |
| P1 · Flow interface, remainder | Bind the [standard CFD output](../guide/cfd-output.md) entries to an inventory phase, assemble them into a flow study with a coarse-mesh line in each entry, and add wing stations in the propwash. ExDrag needs no solver reader. | A flow study priced from one real solution at inboard, propwash and outboard stations, with the mesh check on two meshes | [#7](https://github.com/khalilsb/ExDrag/issues/7) |
| P1 · Seals and cooling | Matched-lift hinge and side-gap data, leakage paths, coupled heat-exchanger maps, interfaces to propulsion and thermal | Exterior force, stream force, recovery, mass and heat reconcile at two flow settings, with no duplicate ram drag, fan power or core loss | [#5](https://github.com/khalilsb/ExDrag/issues/5) |
| P1 · Manufacturing, remainder | Pricing a measured gap width with `groove_range`; measured waviness once a method exists | One as-built wing strip rebuilt from a controlled survey | [#63](https://github.com/khalilsb/ExDrag/issues/63), [#66](https://github.com/khalilsb/ExDrag/issues/66) |
| P1 · Laminar protection | Tolerance allowables on laminar surfaces, with transition response | Allowables tied to location, distribution, pressure gradient and transition evidence | [#8](https://github.com/khalilsb/ExDrag/issues/8) |
| P1 · Archived formats | A reader for archived case schemas once controlled program data exist | Every archived bundle replays after a format change | — |
| P2 · Uncertainty and performance, remainder | Measured gauge capability, air-data tolerance and method validation in place of the synthetic example. An adapter from the increment table to the performance tool's input format. | Mission energy reconciles with independent phase calculations | [#9](https://github.com/khalilsb/ExDrag/issues/9) |

## Releases

| Release | Milestone | Content |
|---|---|---|
| 0.11.0 | [Docs, plots and report](https://github.com/khalilsb/ExDrag/milestones) | Docs corrections and structure, charts and the comparison page, result figures, this roadmap |
| 0.12.0 | [Full-aircraft input](https://github.com/khalilsb/ExDrag/milestones) | Check command, shared table reader, workbook input, generic fitting shapes |
| 0.13.0 | [Report and docs follow-ups](https://github.com/khalilsb/ExDrag/milestones) | One-page run report and study charts ([#57](https://github.com/khalilsb/ExDrag/issues/57)), study equations and field tables ([#56](https://github.com/khalilsb/ExDrag/issues/56)), strut shape |
| 0.14.0 | [Sharp strips and vent pipes](https://github.com/khalilsb/ExDrag/milestones) | `sharp_strip` and `vent_pipe` shapes, how to enter leaks ([#66](https://github.com/khalilsb/ExDrag/issues/66)), template fix for identifiers |

## Program milestones

| Decision | Deliverable and lead | Exit review |
|---|---|---|
| Concept and PDR | Aerodynamics: scoped drag budget, baseline bridge, uncertainty scenarios, open items | Every in-scope feature traces to a method, an external owner or a named open issue. One reproducible concept snapshot. |
| CDR and manufacturing release | Aerodynamics and manufacturing: joint tolerances and finish zones. Thermal and propulsion agree force boundaries. | Nominal and limiting tolerances reviewed at the controlling conditions. Choices still depending on test are stated. |
| First article and ground test | Quality and flight sciences: serial surveys, rig data, seal state and hardware linked to each case | The as-flown inventory is rebuilt and differences from the drawing configuration explained |
| Flight test and performance release | Flight sciences: matched reductions, independent validation points, residuals, model versions | Bias and uncertainty reviewed by condition. The performance hand-off reproduces. The previous release is kept. |
| Entry into service | Product support: repairs, finish aging, seal wear, modifications by applicability | Pre- and post-change totals reproduce. Inspection triggers documented. |

## Dependencies

Source recovery and the flow interface can proceed in parallel. The method groups wait on their source searches. Use measured uncertainties before publishing fleet percentiles. Defer automated tolerance optimization until the method, transition behavior and cost assumptions have review evidence.
