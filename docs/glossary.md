# Glossary

[Docs](README.md) · [Getting started](guide/getting-started.md) · [Case format](guide/cases.md)

One name per thing. The other pages use these terms.

| Term | Meaning |
|---|---|
| Excrescence | A small departure from the smooth outer surface: a step, gap, fastener head, fitting, rough finish or opening |
| Count | One ten-thousandth of drag coefficient on the reference area, $10^{-4}$ in $C_D$ |
| Baseline | The smooth aerodynamic reference the buildup adds to, such as a CFD solution or a tunnel model. Also called the datum. |
| Embedded effect | A physical effect the baseline already contains. It is listed in `embedded_effects` and gets an `included` row, never an `add` row. |
| Owner | Who holds an effect's drag: `exdrag` for a priced `add` row, any other name for an external owner |
| Effect key | The stable name of one physical penalty, kept across revisions and method changes |
| Feature | One calculation row in a case. Its `effect` is the key it prices. |
| Station | A named local-flow state (edge pressure, boundary-layer thickness) that features point to |
| Unresolved | A row that is in scope but has no priced force, with a stated reason |
| Missing | An expected effect key with no row at all |
| Supplied | A row priced from data the user gave, such as a curve or a drag area |
| Screening | A row priced from a packaged historical coefficient |
| Case | One configuration at one operating point |
| Plan | An inventory plan: assemblies, operating points, tolerances and scenarios that compile into cases |
| Point, phase | A plan's `points` are its operating points. Each is one flight phase, and the prose calls it a phase. |
| Scenario | A named choice of tolerance limits, such as `nominal` or `low` |
| Sensitivity study | The ranking of tolerance groups by the drag range between their limits |
| Flow study | The same plan priced on different local-flow assumptions (variants) |
| Uncertainty statement | The file given to an uncertainty study: its `sources` and sampling settings |
| Measurement file | The file given to an as-built study: instruments, records and readings, or the exports that hold them |
| Guard band | The margin taken off a tolerance limit for measurement uncertainty before a reading is called conforming |
| Increment table | Drag increments over altitude, speed and ISA offset, by phase, for a performance model |
