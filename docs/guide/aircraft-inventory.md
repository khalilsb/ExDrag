# Full-aircraft input

[Docs](../README.md) · [Case format](cases.md) · [Studies](studies.md) · [Worked example](../examples/atr42-inventory.md)

Enter a whole aircraft as tables, in an Excel workbook or a folder of CSV files, and import them into an [inventory plan](studies.md#inventory-plans).

```mermaid
flowchart LR
    S["Feature survey<br/>Feature_Survey.csv"] --> T["Tables<br/>.xlsx or CSV folder"]
    T -->|"import: read, then check"| P["plan.yaml<br/>import.json"]
    P --> R["exdrag-study<br/>inventory · sensitivity · …"]
```

## Three commands

```sh
exdrag-study template -o aircraft.xlsx        # blank tables; a folder name gives CSV files
exdrag-study import aircraft.xlsx -o plan/    # writes plan/plan.yaml and plan/import.json
exdrag-study inventory plan/plan.yaml -o results/aircraft
```

A `.xlsx` workbook needs `openpyxl`: `pip install -e ".[excel]"`. A folder of CSV files needs nothing more.

The repository holds one filled-in set: [`atr42_inventory_tables`](../../cases/atr42_inventory_tables/README.md). It is synthetic. It imports to the same plan as [`atr42_inventory.yaml`](../../cases/atr42_inventory.yaml), and runs to 0.756008 counts at cruise with 50 rows unresolved.

```sh
exdrag-study import cases/atr42_inventory_tables -o results/plan
```

## Sheets

One fixed unit per column, written in its heading. Sheet names and headings are case-sensitive. CSV files take the sheet's name, such as `Features.csv`.

| Sheet | One row per | Columns | Needed |
|---|---|---|---|
| `Aircraft` | field | `field`, `value`: `id`, `configuration`, `applicability`, `geometry_revision`, `scope_reference`, `flow_reference`, `baseline_id`, `S_ref_m2`, `transition`, `embedded_effects` | yes |
| `Points` | operating point | `point`, the [operating point fields](cases.md#operating-point), and `propellers.<position>.power_W` and `.rpm` | yes |
| `Features` | feature | See [feature rows](#feature-rows) | yes |
| `Scope` | expected effect | `effect`, fully qualified, such as `door_L.leading_edge` | yes |
| `Stations` | flow station | `station`, `plate_x_m` or `historical_edge_m`, `speed_ratio`, `drag_projection` | with priced rows |
| `Tolerances` | tolerance group | `name`, `effects`, `dimension`, `low`, `nominal`, `high`, `drawing_revision`, `inspection_station`, and `scenario.<name>` | no |
| `Curves` | curve point or trip | `assembly`, `id`, then `depth_over_width`, `depth_over_diameter` or `h_over_delta` with `cd_edge`, or `trip_xc`, `trip_span_low`, `trip_span_high` | with curve rows |

- A cell that holds a list, such as `instances` or `effects`, separates its entries with `;`.
- A `scenario.<name>` cell picks `low`, `nominal` or `high` for that group. Blank leaves the group nominal. A column with no picks is ignored; `scenario.nominal` stays blank.
- `Scope` is typed separately on purpose. A feature missing from it, or a key with no feature, shows up.
- The template's `Types` sheet lists the columns each geometry type needs. The importer ignores it.

## Feature rows

| Column | Meaning |
|---|---|
| `assembly`, `zone`, `instances` | A reusable group and where it is installed. State `zone` and `instances` on one row of the assembly; other rows may leave them blank. |
| `id`, `effect` | Row name and physical key. Each instance qualifies both: `door_L.edge`, `door_L.leading_edge`. |
| `count` | Items per instance. Blank is 1. |
| `action`, `owner` | `add`, `included`, `comparison` or `unresolved`. `owner` may be blank only on an `add` row. |
| `station` | A name from `Stations` |
| `evidence`, `covers`, `method` | As for a [case](cases.md) |
| `type` | A `geometry.type`. A row that only gives a `reason` needs none: it is `unmodeled`. |
| The rest | One column per geometry field, such as `signed_height_mm`, `length_m`, `ks_um`, `frontal_area_mm2` |

Most rows of a first full-aircraft pass have no price. Give them `assembly`, `id`, `effect`, `action`, `owner` and `reason`.

## From the survey to feature rows

Start from the [feature checklist](../../cases/Feature_Survey.csv). Its `candidate` column becomes one or more effects, `zone` becomes the assembly's zone, the two sides become `instances`, and `survey_fields` lists what to measure.

| Survey `family` | Geometry types that can price it | Otherwise |
|---|---|---|
| `step` | `sheet_joint`, `plain_lap`, `forward_joint`, `step_curve` | Edges not at 90° have no method yet |
| `combined_joint` | The step part, as above. The gap part only with `groove`, `groove_range` or `groove_curve` inside their limits. | No method yet for the pair together |
| `panel` | One step row per edge, as above. Gaps across the flow: `groove_range`, inside its limits | Swept gaps have no method yet |
| `control_gap` | `groove_curve` with matched supplied data | No method yet under lift |
| `fastener` | `brazier_head`; `cavity` for an open round hole within its limits | Flush, countersunk and slotted heads have no method yet |
| `fitting` | `strut`, `rod`, `dome`, `blister`, `axial_body`, `wall_body`, `installed_area` | See [fittings](#fittings) |
| `finish_patch` | `rough_wall`, `finish_patch` | — |
| `cavity` | `cavity`, for a sharp circular blind hole; `cavity_curve` with supplied data | Other shapes have no method yet |
| `wave` | — | No method yet |
| `ridge` | `sharp_strip`, for a sharp-edged strip at 45° to 90° to the flow | Lengthwise and rounded ridges have no method yet |
| `vent` | `vent_pipe`, for an open pipe end; `strut` for a streamlined mast | A vent with flow through it is `cooling_stream` |
| `leak` | `cooling_stream`, when the leak flow is known | See [leaks](#leaks) |
| `air_path` | `cooling_stream` | An external owner |
| `inlet_external` | `installed_area` from a matched test | An external owner |
| `outlet_external` | `installed_area` from a matched test | An external owner |
| `propulsion` | `cooling_stream` for a circuit outside the engine deck | The propulsion owner |

`transition_strip` belongs to no checklist family: it prices the laminar flow lost behind disturbances, as [surfaces and transition](../theory/methods.md#surfaces-and-transition) describes.

`installed_area` takes a matched test result for any family. A method's domain still applies: read [methods](../theory/methods.md) before choosing. A feature with no price is entered as `unresolved` with its reason, or `included` with its external owner and evidence, so that it stays in the ledger.

## Fittings

| Fitting | Enter as |
|---|---|
| Pitot or pitot-static probe | Two rows: the head as [`axial_body`](../theory/methods.md#probe-heads-along-the-flow), the stem as `strut` |
| Nose boom | `axial_body` up to 15.6 diameters long; `unresolved` if longer; `included` if the clean airframe's wetted area already holds it |
| Beacon, dome light | `dome` |
| Faired light | `blister` |
| Flush light | Its steps and gaps, with the joint types. A lens in the wing-tip or tail contour belongs to the baseline. |
| Wiper blade parked at 45° to 90° to the local flow | `sharp_strip`, `section: square` or `plate`, if it is sharp-edged and no taller than the boundary layer. The arm, its mount and any windshield separation stay `unresolved`. |
| Wiper parked along the flow, or less than 45° to it | `unresolved` |
| Static wick | `unresolved`: no measurement of a wick was found, and `rod` stops at 20° to the flow |
| Interference with the body a fitting stands on | `unresolved` |

A matched test of the installed fitting, entered as `installed_area`, replaces all its rows.

## Leaks

ExDrag has no leak method and does not estimate a leak flow. Take the flow from the program's pressurization data.

| Leak | Enter as |
|---|---|
| Pressurized cabin, leak flow known | A priced `cooling_stream` row |
| Unpressurized bay, air driven through by outside pressure | `unresolved`, with the [upper bound](../theory/methods.md#systems) in its `reason` |
| Leak flow or openings unknown | `unresolved`, with a named `owner` |

For a known leak out of a wall that runs along the flow, set the exit's streamwise speed and normal to zero. The row then charges the whole momentum of the air, $\dot m\,V_\infty$. This synthetic 0.05 kg/s leak at 110 m/s gives 5.5 N:

```yaml
- id: door_leak
  effect: door_L.seal_leakage
  owner: exdrag
  action: add
  geometry: {type: cooling_stream, circuit_id: door_leak, mdot_kg_s: 0.05, V_exit_x_m_s: 0,
             exit_normal_x: 0, exit_area_m2: 0.001, p_exit_minus_ambient_Pa: 0,
             uniform_capture: true, source: Synthetic leak flow}
```

In the [tables](#feature-rows), the geometry fields are columns of the same names. Two limits apply:

- A circuit has exactly one row, so it cannot sit in an assembly installed more than once. Give the leak its own assembly, installed once, and list its effect in `Scope` in place of the per-door ones.
- The row holds one leak flow for every operating point. Set it for the point you quote.

Charge the air once:

- If an environmental-control row already carries the leaked mass, take that mass out of it.
- If the engine deck already charges the ram drag of that air, such as bleed air, enter the leak as `included` with the propulsion owner.

The row takes no thrust from the leaking air. NACA TN 3466 measured a thrust of about 0.2 on $q$ × outlet area from flush outlets discharging at right angles to the stream, at mass flow ratios above 0.5. At a ratio of 0.5 that is 20% of $\dot m\,V_\infty$, so the row can be high by about that much.

## When a cell is refused

Import lists every problem by sheet, row and column, and writes nothing.

```text
Features row 2, signed_height_mm: '0,6' is not a number with a decimal point
Features row 3: State the owner of a row with action unresolved
Features row 4, signed_height_mm: required; a blank is not zero
3 errors in results/broken
```

| Refused | Why |
|---|---|
| A formula | Its value depends on what Excel last calculated. Paste values. |
| A date or time | Excel turns entries such as `1-2` into dates. The template formats text columns as text. |
| Text where a number is required, and the reverse | Nothing is guessed |
| A blank where a number is required | A blank is never zero. Write `0` when zero is meant. |
| A value in a column the row's type does not use | It would be silently lost |
| An unknown sheet or heading | It would be silently lost |

A CSV file is comma-separated UTF-8 with a decimal point and one line per row. CSV holds no cell types, so a date that Excel wrote into a text column is read as that text.

Once the cells are right, import runs the same [check](studies.md#commands) as `exdrag-study check`, which names errors by feature.

## What the import writes

| File | Content |
|---|---|
| `plan.yaml` | The inventory plan. It is the stored, comparable form: keep it under version control. |
| `import.json` | The SHA-256 of the workbook or of each CSV file, the SHA-256 of `plan.yaml`, and the ExDrag version |

Import never overwrites. Edit the tables and import into a new folder.

Phase station overrides (`phase_stations`) and station reassignments (`effect_stations`) have no sheet. Add them to `plan.yaml` by hand.
