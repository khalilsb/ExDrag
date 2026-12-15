# Using ExDrag through the aircraft program

[README](../README.md) · [Case format](CASE_FORMAT.md) · [Review template](REVIEW_RECORD.md)

Use one review record for a decision, with one or more case files and a frozen output directory per operating point. A product-support engineer should be able to reconstruct the aircraft, flow state and model versions that produced the released number.

## 1. Establish the datum

Choose the aerodynamic datum first. Record the baseline identifier, revision, mesh or test article, reference area, symmetry, force axes, pressure planes, trim convention and transition state. Describe what happens to each of the following in that datum.

| Physical contribution | Evidence to check | Example disposition |
|---|---|---|
| Panel or antenna geometry | Mesh image, CAD revision, test article photo, installed A/B balance | Put an explicitly resolved detail in `embedded_effects` and log an `included` row. |
| Paint or composite finish | Wall law, surface preparation, metrology and transition observations | Use one differential finish correction per affected patch. |
| Lost laminar flow | Clean and disturbed transition lines by surface and span | Use one disturbed footprint per strip. Suppress duplicate credit loss in an already tripped baseline. |
| Propeller installation | Powered baseline, local flow, engine deck and thrust axis | Apply local loading only to newly modeled features. Check separately booked scrubbing terms. |
| Cooling | Lip, spillage, core, exit, plane forces, heat load and fan power | Assign external geometry and air-stream force independently. Count each physical duct once. |
| Trim and mission | Matched lift, power state, control settings, force and moment handoff | Identify which solver trims and which one consumes each increment. |

Historical program allowances are comparison data. For example, the earlier 47-count estimate in the [original study](Excrescence_Drag_Plan.md) includes cooling and external fittings. Reconstruct its scope and any blended drag correction before replacing it with explicit terms. Keep unallocated allowances visible in the review record.

## 2. Freeze scope independently of the model

Start from the [survey checklist](../cases/Feature_Survey.csv). For each applicable physical instance, maintain a stable effect key, zone, side, drawing feature, owner, evidence revision, uncertainty and reason for including or excluding it. Preserve the inventory revision in a controlled project location.

A feature ID identifies a calculation row. An effect key identifies the physical penalty. A single installed estimate can cover multiple keys. Keep the effect key through a method change. Split or retire it only with a documented mapping. Choose a common convention for side, component and repeated items. A mirrored item needs either a count of two or two rows.

Copy the approved keys into `study.expected_effects` and set `scope_reference` to the survey revision. This checks inventory omissions against a declared list. The list itself needs independent review. A misspelled new key, a renamed old key or a deliberate removal can change the interpretation of a comparison. Review additional keys as well as missing ones.

## 3. Manage the operating points

Use one case per configuration and operating point. Record the atmosphere, speed, Mach, target lift, incidence, sideslip, weight/CG if relevant, control state, power per propeller, transition scenario, heat rejection, door schedule and flow source. Enter altitude, airspeed, mass, trim, power and cooling in the typed [operating point](CASE_FORMAT.md#operating-point). Use a referenced condition table for values beyond it, such as incidence, sideslip and CG. Define separate points for powered climb, cruise and low-power descent. Check changes in propeller loading and cooling between electric and hybrid operation.

Keep aircraft inputs separate from the reusable package. One possible folder convention is `<aircraft>/<configuration>/<study-revision>/<point>/<run-id>/`. Use a fresh output path for each review. Retain the exact wheel or source revision, dependency versions, original case, survey and external evidence alongside the run. The manifest covers only the generated files.

## 4. Review changes in three passes

1. **Replay the released case.** Use the archived software and evidence. Check the manifest for v0.3+ runs. Confirm coverage and per-effect values. Document any difference before evaluating the design change.
2. **Isolate method changes.** If the code or empirical data changed, run the old configuration with the new method. Record its delta as a method revision. Reconcile normalization and coverage before proceeding.
3. **Change the design.** Run the proposed configuration with the same new method. Match the conditions, physical scope and sign conventions. Where a new baseline takes ownership, include its own force change. For a common reference area, compare the full reconstructed coefficient.

$$
\Delta C_{D,\mathrm{change}} =
(C_{D,\mathrm{base},B}-C_{D,\mathrm{base},A}) +
(\Delta C_{D,\mathrm{added},B}-\Delta C_{D,\mathrm{added},A}).
$$

Include any external-owner terms outside both baselines exactly once. With different aircraft reference areas, first convert each coefficient to drag area using its original area. Match the actual operating states before attributing differences to geometry.

### Compare saved runs

From the source checkout, run the [expanded inventory](ATR42_INVENTORY.md) and compare two saved bundles. The command takes the before folder first. A negative change means a reduction on the indicated scope.

```sh
python -m exdrag --compare results/atr42_inventory/atr42_inventory.cruise.nominal results/atr42_inventory/atr42_inventory.cruise.low -o results/cruise-review-01
python -m exdrag --verify results/cruise-review-01
```

Omit `-o` for a console review. An export requires a fresh folder. Inspect `comparison.json` for the two input identities, expected lists, missing and unresolved items, baseline evidence, blockers and signed totals. The `effects.csv` table displays both owners, methods, quantities, evidence and individual deltas. Verification checks the export manifest. From Python, `verify_comparison(folder, runs=(before, after))` also repeats the comparison against the original bundles.

The comparator verifies both input manifests and reads their saved ledger values. It requires study records, an identical configuration and typed operating point, the same flow reference and resolved station inputs, positive freestream pressure, equal area and transition datum, and matching solver and catalog identities. Record symmetry explicitly in the configuration. A mismatch is rejected before export and names each differing field with both values. Fields undeclared in both runs are listed as `undeclared_conditions`. Reviewers must establish that those states matched.

| Output | Interpretation |
|---|---|
| `matched_effect_delta` | Sum over comparable evaluated additions only. May be a subset even when the two subtotals are available. |
| `fixed_scope_delta` | Change in evaluated additions at unchanged scope and baseline. Requires no blockers and no bridge. |
| `reconstructed_delta` | Change in baseline plus evaluated additions using an explicit bridge. Excludes unresolved and separately owned terms. |

Keys come from both expected lists and both primary ledgers. Comparison alternatives never supply coverage. A combined estimate carries its force only on the primary key. Added, removed, regrouped, newly resolved, newly unpriced and reclassified effects have blank individual differences. Those changes, missing keys, changed scope references and changed multiplicity block a fixed-scope total. An unchanged unresolved item remains blank and permits a partial comparison. Fig. 10 sketch changes retain the sheet-joint family and report both method IDs.

Use `--strict` to return exit 2 after reporting an incomplete scope or blocked aggregate. Invalid or unmatched inputs stop before export. Repeating an export to an existing folder also returns 2.

### Example of a CFD ownership transfer

Assume identical operating points, a common reference area and no other changes. All values are synthetic drag counts.

| Quantity | A · simplified mesh | B · resolved mount |
|---|---:|---:|
| Baseline CFD | 250.0 | 250.5 |
| Antenna mount in ExDrag | 0.5 | Included in CFD |
| Other evaluated additions | 4.0 | 4.0 |
| Reconstructed drag | **254.5** | **254.5** |

The ExDrag subtotal falls by 0.5 counts while aircraft drag stays constant. In B, preserve the mount key, list it in the baseline and use an included row with the mesh evidence. For a supplier assembly that covers a blade and a mount, obtain the blade-only increment or a matched installation delta before adding it to B.

Use `--bridge baseline.yaml` with `--compare` when the baseline changes. Bind both input hashes from the respective saved reports in the same order. Supply baseline counts on the common aircraft reference area, excluding ExDrag additions. Replace the placeholders and synthetic values with reviewed evidence.

```yaml
version: "1"
before_input_sha256: "<before input_sha256>"
after_input_sha256: "<after input_sha256>"
before_counts: 250.0
after_counts: 250.5
evidence: Synthetic matched mesh A and B example
```

An embedded key must have an explicit included row. A transfer to or from a priced addition remains individually blank. The reconstructed difference includes the signed baseline change exactly once. A bridge cannot resolve unrelated scope or eligibility changes. The [transfer test](../tests/test_comparison.py) exercises both the zero reconstructed change and rejection of reversed hashes.

### Example of a manufacturing trade

In the supplied lap case, reducing the step from 0.6 to 0.3 mm saves about 0.06336 counts in direct drag at fixed local conditions. The scope excludes changes in transition, nearby joints and pressure response. A tolerance decision on the laminar wing needs the actual location, manufacturing distribution, pressure gradient and evidence of transition response. Use signed as-built offsets and common panel-level shifts when modeling correlated edges.

## 5. Update evidence through service

| Stage | Update the record | Review before handoff |
|---|---|---|
| Preliminary design | Nominal, adverse and improved scenarios, analog sources and unresolved areas | Check sensitivity to high-value assumptions and chart applicability. |
| Detail design | Actual edge lengths, loaded geometry, seals, finishes, build tolerances, circuit layout | Trace each controlling input to an accountable team and revision. |
| First article | Tail number, installation deviations, inspection date, instrument and measurement resolution | Compare nominal with as-built at the same conditions and software release. |
| Wind tunnel and flight test | Scale, support corrections, reduced air data, thrust uncertainty, trim, surface state, propeller and cooling settings | Keep calibration points distinct from independent checks. Examine residuals at matched lift, speed and power. |
| Production | Serial range, manufacturing batch, concessions and modification status | Retain a frozen standard and document effectivity of new parts and processes. |
| In service | Repair station, seal wear, finish aging, contamination, inspection findings and maintenance state | Compare before and after the change. Preserve the prior configuration for unaffected aircraft. |

For flight correlation, estimate a residual using measured drag minus the consistent baseline, supported ExDrag increments and any other owned increments. Inspect correlated errors in thrust, airspeed, weight, lift and trim. Assign a residual to a feature only when an isolated test or other evidence identifies the mechanism. Keep an unexplained residual with its uncertainty in the review record.

## 6. Hand off to performance

Export the evaluated increment with coverage, missing items, uncertainties, applicable conditions, reference area, ownership and exact model revision. At static conditions hand off force. Where a downstream consumer requires a complete polar, resolve open terms or record the separate allowance and authorized use. Record who accepted the handoff and where it enters the performance build. Preserve an earlier accepted release for rollback.
