# Filled review record: tighter limits on the ATR-scale inventory

[Docs](../README.md) · [Template](../guide/review-record.md) · [Program workflow](../guide/program-workflow.md) · [Inventory example](atr42-inventory.md)

An illustration of the [template](../guide/review-record.md), filled from a run you can repeat. The aircraft is a demonstrator with assumed geometry, limits and flow. Nothing here is measured, and the roles stand in for names.

```sh
python -m examples.atr42_inventory
python -m exdrag --compare results/atr42_inventory/atr42_inventory.cruise.nominal \
                           results/atr42_inventory/atr42_inventory.cruise.low -o results/cruise-review-01
python -m exdrag --verify results/cruise-review-01
```

| Field | Entry |
|---|---|
| Decision, intended use and acceptance criterion | Whether to carry the `low` manufacturing limits into the next trade study. Use: ranking only. Criterion: a saving on unchanged scope, with its sensitivity to the roughness closure stated. |
| Study ID, author, reviewer and date | CRUISE-REVIEW-01. Author: aerodynamics engineer. Reviewer: aerodynamics lead. 2026-12-24. |
| Aircraft, geometry revision, serial range or modification applicability | ATR 42-600 scale demonstrator, clean, gear retracted. DEMO-A.nominal to DEMO-A.low. No serial applicability. |
| Survey ID, inspection date, drawing and measurement references | SURVEY-39-A. No inspection. Drawing references DEMO-BARREL-A, -DOOR-A, -COVER-A, -TAIL-A, -COWL-A, -COATING-A. |
| Baseline CFD, test or polar revision and force surface set | `smooth_clean_proxy`: no CFD or test behind it. Cowl outer shapes are held by the baseline (`embedded_effects`). |
| Reference area, axes, symmetry, trim and lift matching | 54.5 m². Both runs use the same operating point: lift equal to weight at 17,670 kg, assumed neutral trim. |
| Operating points, power, thermal demand, configuration and atmosphere | Cruise: FL240 ISA, 289 KTAS, Mach 0.478, 1,100 kW at 950 rpm each side, assumed normal cooling, flap 0°. |
| Transition, finish, contamination and local-flow evidence | Fully turbulent. Flow reference ISA-FREESTREAM-PLATE-A: freestream plate proxies, no extracted lines. Finish as equivalent sand-grain inputs. |
| ExDrag version, source revision or wheel hash, Python and dependencies | 0.13.0.dev0 at `7236b20`. Python 3.13.5, Pydantic 2.10.3, PyYAML 6.0.2. |
| Run path, manifest hash, catalog version and input hash | `results/atr42_inventory/`. Catalog 2026.12.5. A: manifest `b3995c28aae6…`, input `309889a3d4f5…`. B: manifest `e54386b90de2…`, input `dee66737b787…`. |
| Previous accepted run, change reason and rollback location | A, the nominal limits. Change: tolerance limits only. Rollback: keep A and drawing limits as they are. |

## Scope reconciliation

No key changes owner or method. Counts are B minus A.

| Physical effect key | Old owner and method | New owner and method | Evidence or reason | Difference in counts | Open issue and responsible person |
|---|---|---|---|---:|---|
| `body.rings` | ExDrag, `hoerner_fig10_c_v1` | Same | Step 0.8 → 0.6 mm | −0.073230 | |
| `cowl_L.finish`, `cowl_R.finish` | ExDrag, `rough_wall_v1` | Same | $k_s$ 10 → 5 µm | −0.078218 | Both $k_s^+$ below 5. Aerodynamics: confirm the closure. |
| `access_L.laps`, `access_R.laps` | ExDrag, `hoerner_fig10_c_v1` | Same | Edge 0.5 → 0.4 mm | −0.011489 | |
| `door_L.leading_edge`, `door_R.leading_edge` | ExDrag, `hoerner_fig10_c_v1` | Same | Edge 0.6 → 0.4 mm | −0.010466 | |
| `cowl_L.joint`, `cowl_R.joint` | ExDrag, `hoerner_fig10_c_v1` | Same | Lap 0.5 → 0.3 mm | −0.007163 | |
| `tail_L.inspection_lap`, `tail_R.inspection_lap` | ExDrag, `hoerner_fig10_c_v1` | Same | Edge 0.3 → 0.2 mm | −0.001188 | |

**Missing or unresolved.** No expected effect is missing. 50 rows are unresolved in both runs, among them door seals, waviness, control gaps, the cooling stream and the fittings. They are excluded from both subtotals, not counted as zero. `ledger.csv` lists each with its reason; each row's `owner` holds the action. No allowance changes, and nothing transfers to CFD, propulsion, thermal or performance models.

## Matched comparison

| Point and configuration | Baseline counts | Supplied | Screening | Other owned terms | Reconstructed counts | Uncertainty or range |
|---|---:|---:|---:|---:|---:|---|
| A · released | — | none | 0.756008 | none | not formed | not run |
| A · recalculated with current method | — | none | 0.756008 | none | not formed | not run |
| B · proposed with current method | — | none | 0.574253 | none | not formed | not run |

The difference on unchanged scope (`fixed_scope_delta`) is −0.181755 counts, or −6.22498 N, with no blockers. There is no baseline polar, so no aircraft total is formed. Both subtotals are incomplete. A was not released by a program; it is the reference of this example.

## Evidence and disposition

- **Integrity.** `--verify` passes on the comparison, and the comparison checks both run folders as it reads them.
- **Validation.** Screening correlations with no holdout for these installations. No measured dimension, so no metrology uncertainty.
- **Limitations.** The cowl finish saving, 43% of the total, is zero under the [critical-onset](../theory/flow.md#rough-wall) closure, leaving −0.103537 counts. Limits are deterministic and carry no probability. Cruise only.
- **Disposition.** Accepted for ranking in the next trade study. Not accepted as a performance benefit. Aerodynamics lead, 2026-12-24; evidence in `results/cruise-review-01`.
- **Repeat review on** a measured finish or step, a local-flow update, a catalog or method change, or a change of scope.
