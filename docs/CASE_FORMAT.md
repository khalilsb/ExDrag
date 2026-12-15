# Case format and output contract

[README](../README.md) · [Machine-readable input schema](case.schema.json) · [Inventory example](../cases/aircraft_inventory.yaml)

## Inputs

The source-only [v0.5 inventory format](ATR42_INVENTORY.md) is a study plan. Use `python -m examples.atr42_inventory` or `exdrag-study inventory plan.yaml -o folder` to compile it. The resulting snapshots work with the standard case CLI.

The reader accepts UTF-8 YAML and JSON. Use quoted `schema_version: "0.2"`. Version 0.1 files are rejected. Replace the old `operating_point` text with the [typed record](#operating-point) and rerun. The case format and package version have separate identities. Use SI units and angles in degrees. Duplicate mapping keys and unexpected fields cause validation errors. Quote text that YAML might interpret as a date, number or boolean.

| Field | Meaning |
|---|---|
| `baseline` | Stable ID, positive `S_ref_m2`, transition state and optional globally qualified `embedded_effects`. Transition may be `fully_turbulent`, `specified` or `unknown`. |
| `case` | Operating point ID, nonnegative `q_inf_Pa`, optional `V_inf_m_s` and named `local_flow` stations. Cooling requires freestream speed. |
| `study` | Optional configuration record. If present, supply `configuration`, `geometry_revision`, `operating_point`, `flow_reference`, `scope_reference` and unique `expected_effects`. Optional `applicability` and `purpose` describe the intended comparison. |
| `features` and `components` | At least one feature in the combined inventory. Components group features under `door`, `window`, `access_panel`, `control_surface` or `nacelle`. Geometry and flow still come from explicit feature inputs. |
| `method_cards` and `expected` | Legacy example annotations. The calculation uses the packaged coefficient records and the selected geometry. |

Use letters or digits at the start of IDs. Subsequent characters may include underscores, periods and hyphens. Use revision-specific output paths that are legal on the target OS. Keep the survey and evidence references accessible to future reviewers.

## Operating point

`study.operating_point` declares the flight condition. Plans use the same record for each phase.

| Field | Meaning |
|---|---|
| `altitude_ft`, `ktas`, `source` | Required. Pressure altitude up to 11 km, true airspeed and the origin of the values. Zero airspeed declares a ground state, for example a static cooling run. Comparisons ignore `source`. |
| `isa_offset_K` | Temperature offset from standard at that pressure altitude. Defaults to 0. |
| `mass_kg`, `lift_over_weight` | Together give lift and $C_L$ on the reference area |
| `reference_length_m` | Gives the study Reynolds number |
| `elevator_deg`, `trim_reference` | Declared trim state |
| `power_per_prop_W`, `prop_rpm` | Symmetric propeller state |
| `cooling_schedule` | Name of the cooling configuration |

```yaml
operating_point:
  source: Cruise condition table, revision B
  altitude_ft: 24000
  ktas: 289
  mass_kg: 17670
  lift_over_weight: 1
```

`case.q_inf_Pa` and `V_inf_m_s` must agree with this condition within 0.01%. Trim, power and cooling constrain matching only. They do not change the drag methods.

Fields after `isa_offset_K` are optional in a case. An omitted field stays null and appears in `undeclared_conditions` in the report. Inventory plans require every field. The report's `flight_state` gives SI speed, pressure, density, viscosity, Mach, lift, $C_L$ and Reynolds number, with null where an input is undeclared.

## Feature ownership

Use the component ID as a prefix for the feature ID, effect and local `covers` entries. For example, component `door_L` with feature `aft_edge` and effect `aft_edge_drag` produces row `door_L.aft_edge` and physical key `door_L.aft_edge_drag`. A component supplies the zone. Flow stations and cooling circuit IDs use the global namespace. To cover keys across components, use a top-level row with fully qualified `covers`.

| Action | Requirement | Counts in subtotal | Satisfies presence check |
|---|---|---|---|
| `add` | Owner `exdrag`, eligible method and inputs | Yes when evaluated | Yes, with unresolved status if unsupported |
| `included` | External owner and evidence string | No | Yes |
| `comparison` | Alternative method or scenario | No | No |
| `unresolved` | Use a reason or evidence to record the gap | No | Yes, with incomplete coverage |

A physical key may appear once among primary rows, including keys in `covers`. The baseline blocks additions that overlap its embedded keys. An embedded key alone cannot satisfy a study's expected list. Include an explicit external-owner row. The expected list is a minimum inventory. Additional keys remain permitted. The software cannot infer duplicates with different names.

`count` defaults to one and multiplies a per-item force. Use one primary row per air circuit and one row per physical transition strip. The optional `method` asserts the expected method ID. Use `geometry.type` to choose a calculation. For missing dimensions use an explicit placeholder.

```yaml
- id: hinge
  effect: hinge_drag
  action: unresolved
  owner: flight_sciences
  geometry:
    type: unmodeled
    reason: Awaiting matched-lift sealed and open measurements
```

## Flow and geometry

For a surveyed smooth datum, `smooth_wall` accepts `Ue_m_s`, `rho_kg_m3`, `mu_Pa_s`, `tau_wall_Pa` and `source` on an attached turbulent `delta99` station. Supply positive values and consistent edge pressure. This input supplies the local smooth friction coefficient to the rough-wall method. See the [profile and flow study](LOCAL_FLOW.md) for source data and normalization.

Supply a positive local edge pressure and a state from `attached_turbulent`, `laminar`, `separated` or `unknown`. `drag_projection` defaults to 1 and accepts 0–1. Supply measured `thickness_m` and `thickness_definition` or an analytic `flat_plate` definition. Only methods that need thickness consume the thickness label. See [methods](METHODS.md) for recognized conventions. A positive step height rises looking downstream. Transverse joints have `edge_to_flow_deg: 90`.

| Quantity | Native convention |
|---|---|
| `length_m`, `width_m`, `depth_m` | Length along a feature, opening width in the flow direction for a transverse slot, positive depth into the skin |
| `frontal_area_m2` | Per-head projected area for TN 695 |
| `area_m2` | Affected wetted patch or full-chord strip area |
| `delta_drag_area_m2` | Signed installed force increment divided by freestream dynamic pressure |
| `p_exit_minus_ambient_Pa` | Signed static pressure difference at the exit |
| `V_exit_x_m_s`, `exit_normal_x` | Downstream velocity component and outward-normal component |

## Output and replay

| File | How to use it |
|---|---|
| `report.json` | Authoritative numerical output for analysis, including identity, boundary layers, signed rows, zone totals and coverage. |
| `ledger.csv` | Spreadsheet review. Per-item native pressure, coefficient and reference area precede count-weighted force and counts. Formula-like strings gain a protective apostrophe. |
| `summary.html` | Local human-readable overview sorted by absolute force. Open the ledger to examine excluded alternatives in detail. |
| `case.snapshot.json` | Validated inputs with defaults. The input hash covers this file. Retain original YAML separately for its comments. |
| `catalog.json` | Coefficient and benchmark records used by the package. The catalog hash covers this file. |
| `manifest.json` | SHA-256 hashes of the other five files. Verification checks the input and catalog references inside the report. |

`evaluated_subtotal` includes supplied and screening additions. Empty groups yield null. `unresolved` identifies unpriced primary rows. `missing_effects` identifies absent expected keys, which have no calculation row. Check both, including on a JSON handoff. The default CLI can exit successfully with gaps. `--strict` rejects incomplete coverage. An excluded comparison may fail independently.

When freestream dynamic pressure is zero, normalized quantities remain null. Installed drag-area estimates require positive pressure. Force-based calculations can still yield a force if their other inputs apply.

`--verify` checks saved-file consistency. A verified folder may still have incomplete engineering coverage. Store the manifest or its hash in the controlled review record if tamper detection matters. Exact numerical replay also needs the matching software, dependencies and case. An archived catalog documents what the run used. A new evaluation reads the installed catalog.

```sh
python -m exdrag --verify results/demo-r01
python -m exdrag results/demo-r01/case.snapshot.json --archive -o results/replay-r01
```

On the same software and environment, compare the two report JSON objects. Across versions, compare the physical rows, coverage and numerical deltas under review. Keep the original result folder intact.

### Troubleshooting

- **Missing effect** — Compare the fully qualified effect with the survey and check for an accidental comparison-only row.
- **Missing or mismatched manifest** — Treat the folder as unverified. Recreate it at a fresh path using the original inputs and matching software. A stale `.exdrag-writing` marker can remain after an interrupted process. Confirm that no writer is active before clearing it.
- **Unresolved groove** — Inspect the section, angle, width/depth ratios and boundary-layer convention. Supply a matched curve where available.
- **Version mismatch** — Recreate the archived environment and inspect the [changelog](../CHANGELOG.md). Historical v0.2 runs lack the new manifest.

## Selecting a printed Hoerner joint

```yaml
geometry: {type: sheet_joint, sketch: d, matched_profile: true, signed_height_m: 0.0008, length_m: 5.0, edge_to_flow_deg: 90}
```

Use the positive sheet thickness shown in Fig. 10. Match the forward-facing sketch c, d, e or g and set the flag only after checking the section. An unconfirmed profile remains unresolved. The [data register](HOERNER.md) distinguishes approximate legacy values from individual printed labels.
