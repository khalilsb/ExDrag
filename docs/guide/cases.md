# Case format

[Docs](../README.md) · [JSON schema](../case.schema.json) · [Force accounting](../theory/accounting.md) · [Methods](../theory/methods.md)

A case is one configuration at one operating point: a smooth baseline, a freestream, named flow stations and a list of features. The reader accepts UTF-8 YAML or JSON. Unknown fields and duplicate keys are errors.

## Minimal case

```yaml
schema_version: "0.3"           # quoted. Earlier versions are rejected.
baseline:
  id: synthetic_smooth
  S_ref_m2: 60.0
  transition: fully_turbulent   # fully_turbulent | specified | unknown
  embedded_effects: []          # keys the baseline already contains
case:
  id: example_01
  q_inf_Pa: 5000.0
  local_flow:
    station_01:
      q_edge_Pa: 6000.0
      state: attached_turbulent # attached_turbulent | laminar | separated | unknown
      thickness_m: 0.010
      thickness_definition: historical_power_law_edge
      velocity_profile: one_seventh_power
features:
  - id: panel_01_aft
    effect: direct_lap
    owner: exdrag
    action: add
    station: station_01
    geometry: {type: plain_lap, profile: inside_intended_contour,
               signed_height_m: -0.0006, length_m: 10.0, edge_to_flow_deg: 90.0}
```

This is [`example_case.yaml`](../../cases/example_case.yaml) without its annotations. It gives 0.107427 counts, checked by hand in [force accounting](../theory/accounting.md#worked-example).

## Top-level fields

| Field | Meaning |
|---|---|
| `schema_version` | `"0.3"` |
| `baseline` | Smooth reference: `id`, positive `S_ref_m2`, `transition` and `embedded_effects` |
| `case` | `id`, nonnegative `q_inf_Pa`, optional `V_inf_m_s` (required for cooling) and named `local_flow` stations |
| `study` | Optional. Makes the case comparable: `configuration`, `geometry_revision`, `operating_point`, `flow_reference`, `scope_reference`, unique `expected_effects`, and optional `applicability` and `purpose` |
| `features` | Feature rows. At least one feature in total, here or in components. |
| `components` | Optional groups of features with `id`, `kind` (`door`, `window`, `access_panel`, `control_surface`, `nacelle`) and `zone` |
| `method_cards`, `expected` | Annotations kept in the example cases. They do not change any calculation. |

IDs start with a letter or digit and may then contain underscores, periods and hyphens. Units are SI and angles are in degrees. Quote any text YAML could read as a date, number or boolean.

## Operating point

`study.operating_point` declares the flight condition. The equations are in [flow and atmosphere](../theory/flow.md#flight-condition).

| Field | Meaning |
|---|---|
| `altitude_ft`, `ktas`, `source` | Required. Pressure altitude up to 11 km, true airspeed and where the values came from. Zero airspeed is a ground state. |
| `isa_offset_K` | Temperature offset from standard. Default 0. |
| `mass_kg`, `lift_over_weight` | Together give lift and $C_L$ |
| `reference_length_m` | Gives the reference Reynolds number |
| `alpha_deg`, `beta_deg`, `angle_reference` | Angle of attack, positive nose up, and sideslip, positive with the relative wind from the right. Both within ±90°. `angle_reference` names the datum line and axes, and is required with either angle. |
| `cg_percent_mac` | Centre of gravity, in percent of the mean aerodynamic chord aft of its leading edge |
| `flap_deg` | Flap deflection, positive trailing edge down |
| `elevator_deg`, `trim_reference` | Declared trim state |
| `propellers` | Power `power_W` and speed `rpm` for each propeller, keyed by position, such as `left` and `right` seen from the cockpit. Unequal values declare asymmetric power. Zero is a declared value. |
| `cooling_schedule` | Name of the cooling configuration |

```yaml
operating_point:
  source: Cruise condition table, revision B
  altitude_ft: 24000
  ktas: 289
  mass_kg: 17670
  lift_over_weight: 1
  alpha_deg: 1
  beta_deg: 0
  angle_reference: Fuselage reference line, body axes
  cg_percent_mac: 25
  flap_deg: 0
  propellers:
    left: {power_W: 1100000, rpm: 950}
    right: {power_W: 1100000, rpm: 950}
```

`case.q_inf_Pa` and `V_inf_m_s` must match the condition to 0.01%. An omitted optional field stays null and is listed in the report's `undeclared_conditions`. Comparisons require every physical field to match, including each propeller's values. A mismatch names the field, such as `propellers.right.power_W (1100000.0 / 0.0)`, before anything is written. Comparisons ignore `source`. Attitude, CG, flap, trim, power and cooling constrain matching only. They do not enter any method.

## Features

| Field | Meaning |
|---|---|
| `id` | Unique row ID |
| `effect` | Stable physical key. Keep it unchanged across revisions. |
| `covers` | Further keys represented by this row, for a combined estimate |
| `owner` | `exdrag` for additions, and it may be left out there. Every other row states the owning team or source. |
| `action` | `add`, `included`, `comparison` or `unresolved` |
| `count` | Identical items, default 1. Methods return one item's force. |
| `station` | Key in `case.local_flow`, for local methods |
| `geometry` | The geometry record. `type` selects the method. |
| `method` | Optional assertion of the expected method ID |
| `evidence`, `zone` | Free-text evidence and zone label |

| Action | Requirement | In subtotal | Declares its keys |
|---|---|---|---|
| `add` | Owner `exdrag`, a method and its inputs | Yes, when priced | Yes. Unresolved if outside the method. |
| `included` | External owner and evidence | No | Yes |
| `unresolved` | A reason, in `evidence` or an `unmodeled` geometry | No | Yes, and coverage is incomplete |
| `comparison` | An alternative method or scenario | No | No |

```yaml
- id: hinge
  effect: hinge_drag
  action: unresolved
  owner: flight_sciences
  geometry: {type: unmodeled, reason: Awaiting matched-lift sealed and open measurements}
```

**Components.** A component prefixes its features' `id`, `effect` and `covers` and supplies the zone. Component `door_L` with feature `aft_edge` and effect `aft_edge_drag` gives row `door_L.aft_edge` and key `door_L.aft_edge_drag`. Stations and cooling circuit IDs stay global. To cover keys across components, use a top-level row with fully qualified `covers`.

The ownership rules are in [force accounting](../theory/accounting.md#ownership-and-the-baseline). The expected list is a minimum. Extra keys are allowed, but the software cannot detect one effect entered under two names.

## Stations

| Field | Meaning |
|---|---|
| `q_edge_Pa` | Local edge dynamic pressure, positive |
| `state` | `attached_turbulent`, `laminar`, `separated` or `unknown` |
| `thickness_m`, `thickness_definition` | A measured thickness and its definition. See [thickness conventions](../theory/flow.md#station-thickness). |
| `velocity_profile` | `one_seventh_power` or `unspecified`. TN 695 methods require the former. |
| `flat_plate` | Instead of a thickness: `x_m`, `Ue_m_s`, `rho_kg_m3`, `mu_Pa_s` |
| `smooth_wall` | A supplied smooth-wall state on a `delta99` station: `Ue_m_s`, `rho_kg_m3`, `mu_Pa_s`, `tau_wall_Pa`, `source` |
| `drag_projection` | Fraction 0–1 of the local force along the freestream, default 1 |
| `unresolved_reason` | Set by a flow study when a supplied flow state is rejected. Requires `state: unknown` and no flow inputs. Every method on the station is then unresolved with this reason. |

Give either a measured thickness or a flat plate, not both. Plate and smooth-wall inputs must reproduce `q_edge_Pa` to 0.1%.

## Geometry

Each `geometry.type` and its method are listed in [methods](../theory/methods.md#summary). The field conventions are:

| Quantity | Convention |
|---|---|
| `signed_height_m` | Positive rises looking downstream (forward-facing). Negative is an aft-facing step. |
| `edge_to_flow_deg` | 90 for a transverse edge, the only supported angle except for `sharp_strip`, which takes 45 to 135 |
| `length_m` | Span of the feature normal to the flow; for a `sharp_strip`, its own length along the strip |
| `width_m`, `depth_m` | Groove opening in the flow direction, and depth into the skin. `cavity` takes `diameter_m` and `depth_m`. |
| `frontal_area_m2` | Projected area of one head (TN 695), or of one supplied wall body normal to the flow |
| `height_m` | Height of a head, wall body, dome, blister, strut or sharp strip above the surface; for a vent pipe, from the wall to the pipe's axis at the end |
| `axis_to_flow_deg` | `rod`: angle between its axis and the local flow, 90 when upright. `length_m` is along the axis. `vent_pipe`: 90 when upright, 30 when swept aft. |
| `diameter_m`, blister `length_m` and `width_m` | Rod or dome diameter at the surface; blister length along the flow and width across it; vent pipe width across the flow; `axial_body` largest diameter |
| `chord_m`, `thickness_m`, `build` | `strut`: mean streamwise chord, mean maximum thickness, and `fabricated` (default) or `smooth` |
| `section` | `sharp_strip`: `plate`, `square`, `triangle`, `vertical_front` or `vertical_back` ([shapes](../theory/methods.md#sharp-strips-across-the-flow)) |
| `section`, `end` | `vent_pipe`: `round` or `elliptical`, and `square` or `chamfer` ([shapes](../theory/methods.md#open-pipe-ends-vents-and-drains)) |
| `nose_length_m`, `base_diameter_m`, `clearance_m` | `axial_body`: nose length, part of the overall `length_m`; diameter of the blunt end, 0 when faired to a point; gap to the surface, left out for a body ahead of the aircraft |
| `shape`, `cd_independent` | Wall body: `square_plate` uses Hoerner's 1.16 on $h^2$. `supplied` needs `frontal_area_m2`, a free-flow `cd_independent` on that area and a `source`. |
| `area_m2` | Affected wetted patch, or full strip area for transition |
| `clean_xc`, `trips` | Clean transition as a chord fraction. Each trip has `xc` and `span`, the band `[start, end]` it disturbs as fractions of the strip width. |
| `delta_drag_area_m2` | Signed installed force increment divided by $q_\infty$ |
| `V_exit_x_m_s`, `exit_normal_x`, `p_exit_minus_ambient_Pa` | Cooling exit velocity component, outward normal component and signed static pressure difference |

```yaml
geometry: {type: sheet_joint, sketch: d, matched_profile: true,
           signed_height_m: 0.0008, length_m: 5.0, edge_to_flow_deg: 90}
```

Set `matched_profile` only after checking the section against Hoerner Fig. 10. Use the positive sheet thickness. See [sources](../theory/sources.md) for the printed values.

A transition strip lists every trip on it. Overlapping footprints count once ([union](../theory/methods.md#surfaces-and-transition)):

```yaml
geometry: {type: transition_strip, area_m2: 10.0, clean_xc: 0.6, delta_cf: 0.002,
           trips: [{xc: 0.2, span: [0.0, 0.5]}, {xc: 0.3, span: [0.4, 1.0]}],
           source: Observed wedges}     # lost fraction 0.35, so 42 N at q_e 6000 Pa
```

## Check before running

```sh
python -m exdrag --check case.yaml
```

Lists every input error, one line each, named by feature, and writes nothing. The exit code is 0 with no errors and 1 with errors; `--strict` and usage errors use 2. Rows that will be unresolved and missing expected effects are listed as `Open` and are not errors.

```text
door_L.aft_edge: geometry.length_m: Input should be greater than 0, got -1
access_01.aft_edge: effect: Field required
2 errors in case.yaml
```

Errors come in two passes. The first lists every field error: types, ranges and unknown names. Once the fields are right, the second lists every broken rule across rows: ownership, stations and repeated keys. A plain run prints the same lines.

## Outputs and replay

| File | Use |
|---|---|
| `report.json` | Authoritative result: identity, flight state, boundary layers, rows, subtotals, zones and coverage |
| `ledger.csv` | Spreadsheet review. Per-item pressure, area and coefficient precede count-weighted force and counts. Formula-like text gets a leading apostrophe. |
| `summary.html` | [Readable report](getting-started.md#read-the-report): totals, coverage, the supplied and screening split, drag by zone and by method, open items, then every row by absolute force. Prints as one summary page. |
| `case.snapshot.json` | Validated input with defaults. `input_sha256` covers it. Keep the original YAML for its comments. |
| `catalog.json` | Coefficients used. `catalog_sha256` covers it. |
| `manifest.json` | SHA-256 of the other five files |

Check both `unresolved` (rows without a price) and `missing_effects` (expected keys with no row). The default CLI exits 0 with gaps. `--strict` exits 2. At $q_\infty = 0$ the normalized fields are null.

```sh
python -m exdrag --verify results/demo-r01                                   # files intact
python -m exdrag results/demo-r01/case.snapshot.json --archive -o results/replay-r01   # replay
```

`--verify` checks file consistency, not engineering coverage. Exact replay needs the same package version, catalog and case. Across versions, compare the physical rows, coverage and deltas under review.

## Troubleshooting

| Symptom | Check |
|---|---|
| Missing effect | The fully qualified key against the survey, and accidental comparison-only rows |
| Missing or mismatched manifest | Treat the folder as unverified and rerun into a fresh path. A stale `.exdrag-writing` marker can remain after an interrupted run. |
| Unresolved groove | Section, angle, width and depth ratios and thickness definition. Supply a matched curve. |
| `case.q_inf_Pa disagrees` | The freestream and the declared operating point. Recompute $q_\infty$ from the condition. |
| Version mismatch | The [changelog](../../CHANGELOG.md). Rerun in the archived environment. |

Study plans compile to cases in this format. See [studies](studies.md).
