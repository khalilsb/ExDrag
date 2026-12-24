# Program workflow

[Docs](../README.md) · [Case format](cases.md) · [Review record](review-record.md) · [Force accounting](../theory/accounting.md)

ExDrag is meant to stay in use from preliminary design to in-service support. A product-support engineer years later should be able to rebuild the aircraft state, flow state and software that produced a released number. Use one [review record](review-record.md) per decision, with its case files and one frozen output folder per operating point.

```mermaid
flowchart LR
    D["1 · Datum<br/>baseline and ownership"] --> S["2 · Scope<br/>survey → expected_effects"]
    S --> P["3 · Operating points<br/>one case per point"]
    P --> R["4 · Review<br/>three passes"]
    R --> E["5 · Evidence<br/>updated through service"]
    E --> H["6 · Hand-off<br/>to performance"]
    E -. new revision .-> S
```

## 1. Establish the datum

Choose the aerodynamic baseline first. Record its identifier and revision, mesh or test article, reference area, symmetry, force axes, pressure planes, trim convention and transition state. Export each CFD case as the [standard CFD output](cfd-output.md). Then decide where each contribution is held:

| Contribution | Evidence | Typical disposition |
|---|---|---|
| Panel or antenna geometry | Mesh image, CAD revision, test article, installed A/B balance | List resolved details in `embedded_effects` with an `included` row |
| Paint or composite finish | Wall law, surface preparation, metrology, transition observations | One differential finish correction per patch |
| Lost laminar flow | Clean and disturbed transition lines by surface and span | One row per strip listing every trip and its span band. Overlapping footprints count once. No loss in an already tripped baseline. |
| Propeller installation | Powered baseline, local flow, engine deck, thrust axis | Local loading only on newly modeled features. Check scrubbing terms booked elsewhere. |
| Cooling | Lip, spillage, core, exit, plane forces, heat load, fan power | External geometry and stream force assigned separately. Each duct once. |
| Trim and mission | Matched lift, power, controls, force and moment hand-off | Name which solver trims and which consumes each increment |

Historical allowances are comparison data. The 47-count estimate in the [original plan](../history/excrescence-drag-plan.md) includes cooling and external fittings. Reconstruct its scope before replacing it with explicit terms, and keep unallocated allowances visible.

## 2. Freeze scope independently of the model

Start from the [survey checklist](../../cases/Feature_Survey.csv). For each physical instance keep a stable effect key, zone, side, drawing feature, owner, evidence revision, uncertainty and the reason it is in or out.

- A **feature ID** names a calculation row. An **effect key** names the physical penalty. Keep the key through a method change. Split or retire it only with a documented mapping.
- A mirrored item is either a count of two or two rows. Pick one convention for side, component and repeats.
- Copy the approved keys into `study.expected_effects` and set `scope_reference` to the survey revision. ExDrag then reports omissions. The list itself still needs independent review, since a misspelled or renamed key changes what a comparison means.

## 3. Manage operating points

Use one case per configuration and operating point. Enter altitude, speed, mass, attitude, CG, flap, trim, power for each propeller and cooling in the typed [operating point](cases.md#operating-point). Reference a condition table for anything beyond it, such as gear position or bleed. Define separate powered-climb, cruise and low-power-descent points. Check propeller loading and cooling between electric and hybrid operation.

Keep aircraft inputs outside this repository. One folder convention is `<aircraft>/<configuration>/<study-revision>/<point>/<run-id>/`. Use a fresh output path per review. Keep the exact wheel or source revision, dependency versions, original case, survey and external evidence beside the run. The manifest covers only the generated files.

## 4. Review a change in three passes

```mermaid
flowchart LR
    A0["Released A<br/>old software"] -->|"1 · replay"| A0r["A, old software<br/>must reproduce"]
    A0r -->|"2 · method change"| A1["A, new software"]
    A1 -->|"3 · design change"| B1["B, new software"]
```

1. **Replay the released case** with the archived software and evidence. Check its manifest, coverage and per-effect values. Explain any difference before going on.
2. **Isolate method changes.** If code or catalog changed, run the old configuration with the new software. Book that delta as a method revision.
3. **Change the design.** Run the proposed configuration with the same new software at matched conditions, scope and sign conventions.

When the baseline itself changes, compare the reconstructed coefficient on a common reference area:

```math
\Delta C_{D,change} = \left(C_{D,base,B} - C_{D,base,A}\right) + \left(\Delta C_{D,added,B} - \Delta C_{D,added,A}\right).
```

Include external-owner terms outside both baselines exactly once. With different reference areas, convert each to drag area on its own area first.

### Compare saved runs

```sh
python -m examples.atr42_inventory
python -m exdrag --compare results/atr42_inventory/atr42_inventory.cruise.nominal \
                           results/atr42_inventory/atr42_inventory.cruise.low -o results/cruise-review-01
python -m exdrag --verify results/cruise-review-01
```

The before folder comes first. Negative means a reduction on the stated scope. Omit `-o` for a console review. `comparison.html` shows the totals, a waterfall of each priced change and every effect with no individual delta. `effects.csv` lists both owners, methods, quantities, evidence and individual deltas. `verify_comparison(folder, runs=(before, after))` repeats the comparison from the original bundles.

| Output | Meaning |
|---|---|
| `matched_effect_delta` | Sum over comparable priced additions only. May be a subset. |
| `fixed_scope_delta` | Change in priced additions at unchanged scope and baseline. Needs no blockers and no bridge. |
| `reconstructed_delta` | Baseline change plus priced additions, with an evidenced bridge. Excludes unresolved and externally owned terms. |
| `undeclared_conditions` | Operating-point fields undeclared in both runs. The reviewer must show they matched. |

The matching rule and change classes are defined in [force accounting](../theory/accounting.md#comparing-two-saved-runs). `--strict` exits 2 on an incomplete scope or blocked aggregate. Unmatched inputs stop before export.

### Example: CFD takes ownership of a mount

Synthetic counts at identical points and reference area:

| Quantity | A · simplified mesh | B · resolved mount |
|---|---:|---:|
| Baseline CFD | 250.0 | 250.5 |
| Antenna mount in ExDrag | 0.5 | Included in CFD |
| Other priced additions | 4.0 | 4.0 |
| **Reconstructed** | **254.5** | **254.5** |

The ExDrag subtotal falls by 0.5 counts but aircraft drag is unchanged. In B keep the mount key, list it in `embedded_effects` and give it an `included` row with the mesh evidence. Then compare with a bridge bound to both input hashes, in order:

```yaml
version: "1"
before_input_sha256: "<before input_sha256>"
after_input_sha256: "<after input_sha256>"
before_counts: 250.0
after_counts: 250.5
evidence: Synthetic matched mesh A and B example
```

| Bridge field | Meaning |
|---|---|
| `version` | `"1"` |
| `before_input_sha256`, `after_input_sha256` | `input_sha256` from each run's `report.json`. A bridge for other runs, or in the wrong order, is refused. |
| `before_counts`, `after_counts` | Signed baseline counts on the common reference area |
| `evidence` | Where the two baseline numbers come from |

Every field is required.

`python -m exdrag --compare A B --bridge baseline.yaml` then reports a reconstructed change of zero. `test_transfer_needs_bound_evidence_and_preserves_total` in [`test_comparison.py`](../../tests/test_comparison.py) checks this and the rejection of reversed hashes.

### Example: a manufacturing trade

In the lap case, the TN 695 force scales as $h \cdot h^{2/7} = h^{9/7}$. Halving the step from 0.6 to 0.3 mm saves

```math
0.107427 \times \left(1 - 0.5^{9/7}\right) = 0.06336\ \text{counts}
```

of direct drag at fixed local flow. It excludes transition, nearby joints and pressure response. A tolerance on a laminar surface needs the location, the manufacturing distribution, the pressure gradient and evidence of transition response. For a full tolerance ranking see [studies](studies.md#sensitivity-ranking).

![Drag counts of the example lap against aft-facing step height from 0.1 to 1.0 mm, from the sweep in sample_outputs/lap_sensitivity.csv.](../figures/lap_trade.svg)

## 5. Update evidence through service

| Stage | Record | Review before hand-off |
|---|---|---|
| Preliminary design | Nominal, adverse and improved scenarios, analog sources, open areas | Sensitivity to high-value assumptions and chart applicability |
| Detail design | Edge lengths, loaded geometry, seals, finishes, tolerances, circuits | Trace each controlling input to a team and revision |
| First article | Tail number, deviations, inspection date, instrument resolution | Nominal against as-built at the same conditions and software |
| Wind tunnel and flight test | Scale, support corrections, air data, thrust uncertainty, trim, surface state, power and cooling | Keep calibration points apart from independent checks. Residuals at matched lift, speed and power. |
| Production | Serial range, batch, concessions, modification status | A frozen standard, and effectivity of new parts and processes |
| In service | Repair, seal wear, finish aging, contamination, inspection findings | Before and after the change. Keep the prior configuration for unaffected aircraft. |

For flight correlation, the residual is measured drag minus the consistent baseline, priced ExDrag increments and other owned increments. Check correlated errors in thrust, airspeed, weight, lift and trim. Assign a residual to a feature only when an isolated test identifies the mechanism. Otherwise record it with its uncertainty.

## 6. Hand off to performance

Export the evaluated increment with coverage, missing items, uncertainty, applicable conditions, reference area, ownership and exact software revision. At static conditions hand off force, not counts. If the consumer needs a complete polar, resolve open terms or record a separate allowance and its authorized use. Record who accepted the hand-off and where it enters the performance build. Keep the previous accepted release for rollback.
