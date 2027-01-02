# Studies

[Docs](../README.md) · [Case format](cases.md) · [Uncertainty](uncertainty.md) · [As built](as-built.md) · [Inspection exports](inspection-exports.md) · [Worked example](../examples/atr42-inventory.md)

A study compiles one plan into many ordinary cases, evaluates them, and saves a verifiable batch. Use studies to compare phases, manufacturing limits and local-flow assumptions at matched conditions, to propagate declared uncertainty, to rebuild a measured article, and to tabulate increments for a performance model.

```mermaid
flowchart LR
    P["Inventory plan<br/>assemblies · points<br/>tolerances · scenarios"] --> B["build(phase, scenario)"]
    F["Flow study<br/>(optional)"] --> B
    B --> C["Ordinary cases<br/>schema 0.3"]
    C --> E["evaluate"]
    E --> D["Matched differences<br/>by physical effect"]
    D --> R["Rankings and<br/>reconciliation"]
    U["Uncertainty statement<br/>measurements · grid"] --> B
    E --> T["Uncertainty, as-built<br/>and increment tables"]
    E --> S["Saved batch<br/>nested manifests"]
```

## Commands

```mermaid
flowchart TB
    PLAN["Inventory plan"]
    PLAN --> INV["inventory<br/>every phase and scenario"] --> O1["matrix.csv · effects.csv"]
    PLAN --> SEN["sensitivity<br/>one tolerance group at a time"] --> O2["rankings.csv · reconciliation.csv"]
    PLAN --> FLO["flow<br/>+ flow study file"] --> O3["rankings by variant · stations.csv"]
    PLAN --> UNC["uncertainty<br/>+ uncertainty statement"] --> O4["summary.csv · samples.csv"]
    PLAN --> ASB["as-built<br/>+ measurement file"] --> O5["summary.csv · records.csv · readings.csv"]
    PLAN --> INC["increments<br/>+ grid file"] --> O6["increments.csv · effects.csv"]
```

| Study | Command | Cases |
|---|---|---|
| Inventory | `exdrag-study inventory plan.yaml -o out` | phases × scenarios |
| Sensitivity | `exdrag-study sensitivity plan.yaml -o out` | phases × (scenarios + 2 per priced tolerance group) |
| Local flow | `exdrag-study flow plan.yaml flow.yaml -o out` | 3 flow variants × the sensitivity cases, or 4 when an extracted line has a coarse mesh |
| Uncertainty | `exdrag-study uncertainty plan.yaml uncertainty.yaml [--measurements measurements.yaml] -o out` | phases × (one set per source kind + one per source + `all`) × `samples` |
| As built | `exdrag-study as-built plan.yaml measurements.yaml -o out` | phases × (drawing + as built) |
| Increment table | `exdrag-study increments plan.yaml grid.yaml -o out` | phases × altitudes × speeds × ISA offsets |

`exdrag-study check plan.yaml` builds every phase and scenario, writes nothing, and lists every error by feature, tolerance or station. A line that holds for only some cases ends in `[phase.scenario and n more]`. Exit codes are as for [`--check`](cases.md#check-before-running). It covers the plan's own scenarios, not the isolated limits that the sensitivity and flow studies add, so one of those can still be refused.

`exdrag-study template` and `exdrag-study import` turn [workbook or CSV tables](aircraft-inventory.md) into a plan.

`exdrag-study <study> --verify out`, with no plan or `-o`, checks every hash, recompiles the saved plan, replays each case and reproduces the tables. `python -m exdrag.studies` is the same command. The `examples.atr42_*` runners call these with the ATR-scale inputs.

## Inventory plans

A plan describes the aircraft once and compiles each phase and scenario to a case. See [`atr42_inventory.yaml`](../../cases/atr42_inventory.yaml), or enter the plan as [tables](aircraft-inventory.md).

| Field | Meaning |
|---|---|
| `version` | `"2"` |
| `id`, `configuration`, `applicability`, `geometry_revision`, `scope_reference`, `flow_reference` | Identity and evidence references copied into each case |
| `expected_effects` | The independent list of physical keys, as for a case |
| `baseline` | As for a case |
| `stations` | Station proxies: `plate_x_m` (turbulent plate from an effective origin) or `historical_edge_m` (fixed thickness), plus `speed_ratio` and `drag_projection` |
| `points` | Named [operating points](cases.md#operating-point). Every field must be declared, and every point names the same propellers. |
| `assemblies` | Reusable feature templates with `zone`, `instances` and `features` |
| `tolerances` | Optional. Named groups of `effects` with one `dimension`, absolute `low`, `nominal`, `high`, `drawing_revision` and `inspection_station` |
| `scenarios` | Named selections of tolerance limits. `nominal: {}` is required. A plan without `tolerances` may leave this out and runs the nominal case only. The sensitivity and flow studies need at least one priced tolerance. |

**Assemblies.** Each instance qualifies every feature: instance `door_L` with feature `edge` and effect `leading_edge` gives row `door_L.edge` and key `door_L.leading_edge`. Explicit instance names keep keys stable when rows are reordered. Counts are per instance. Cooling circuits and stations keep global names.

**Station proxies.** For each phase a proxy becomes an attached turbulent station at a stated ratio of the local speed to true airspeed. A `plate_x_m` station recomputes the turbulent plate at that speed, density and viscosity. A `historical_edge_m` station keeps its thickness fixed. See the [equations](../theory/studies.md#station-proxies).

**Tolerances.** Supported dimensions are `signed_height_mm`, `height_mm`, `length_mm`, `ks_um` and `width_mm`. The nominal must equal the plan geometry. Each key and dimension may have one tolerance.

**Gap widths.** A `width_mm` limit is checked on an [as-built](#as-built-studies) article and never priced. A `groove` holds only at its reference size, and a groove curve at one width over $\delta$. A `groove_range` takes a range of widths, but its width limit is checked only, like the others: to price another width, change the plan geometry. The limit is never applied to the geometry, never varied by the sensitivity ranking, and no scenario may select it. It may name any primary effect, including one ExDrag cannot price, such as an unmodeled flap hinge gap; where the feature has a width (a groove), the nominal must equal it. A scenario such as `low: {rings: low, doors: low}` moves the named groups. Unlisted groups stay nominal. Limits are deterministic and carry no probability.

## Sensitivity ranking

The sensitivity study keeps the plan's scenarios and adds `only_<group>_low` and `only_<group>_high` for each group. Within each phase, groups are ranked by the range of drag counts their two limits and the nominal span. Equal ranges share a rank. Each side also gets a slope in counts per unit. See the [equations](../theory/studies.md#sensitivity-ranking).

`rankings.csv` repeats the range with every rough wall under the [critical-onset](../theory/flow.md#rough-wall) closure: `low_` and `high_critical_onset_delta_counts`, `critical_onset_range_counts` and `critical_onset_rank`. `regime_dependent` is true for a group whose own range changes with the closure. If any group's alternative is unavailable, no group in that phase gets a critical-onset rank. The priced `rank` never uses the alternative. Inventory `matrix.csv` gains `critical_onset_counts` and `critical_onset_change_counts`.

Every combined scenario is checked against the sum of its isolated moves. If the groups touch disjoint keys, the residual must vanish to a relative 10⁻¹⁰, or publication stops. If they share a key, a nonzero residual is reported as an interaction.

## Local-flow studies

A flow study replaces station proxies by phase and repeats the sensitivity ranking under three variants. Its page shows the ranges and ranks under the priced closure and again under critical onset.

| Variant | Stations |
|---|---|
| `reference` | The plan's own proxies |
| `surface` | `surface` entries: prescribed surface speeds or supplied profiles |
| `powered` | `surface` entries with `powered` slipstream entries replacing named stations |
| `coarse` | `surface` entries, with each extracted line that has a `coarse` mesh priced from that line. Present only then. |

```mermaid
flowchart LR
    P["Plan proxies"] --> REF["reference"]
    S["surface entries<br/>prescribed · profile · extracted"] --> SUR["surface"]
    S --> POW["powered"]
    W["powered entries<br/>slipstream"] -->|replace named stations| POW
    S --> COA["coarse<br/>only with a coarse mesh"]
    M["coarse-mesh lines"] -->|replace their fine lines| COA
    REF & SUR & POW & COA --> R["Same ranking, compared with reference"]
```

Each entry is `kind: prescribed`, a proxy with `surface`, `region` and `source`; `kind: profile`, a clean SI velocity profile; or `kind: extracted`, a raw CFD line that ExDrag reduces and checks. `assignments` moves effect keys onto flow-study stations. Geometry, baseline, scope and operating point must not change across variants. The local flow alone differs.

### The flow-study file

| Field | Meaning |
|---|---|
| `version` | `"1"` |
| `reference` | Identity of this set of flow assumptions, copied into each variant's `flow_reference` |
| `assignments` | Effect key → station name, for effects that move onto a station of this file. May be `{}`. |
| `surface` | Phase → station name → entry. Every plan phase needs a map, which may be `{}`. |
| `powered` | Phase → station name → `prescribed` entry with `region: slipstream`, replacing a `surface` station of the same name. Every plan phase needs a map. |
| `max_mesh_force_change_counts` | Optional, with a coarse line. See *Mesh dependence* below. |

A complete file for the [ATR-scale plan](../../cases/atr42_inventory.yaml), moving one wing finish to a faster station:

```yaml
version: "1"
reference: FLOW-A
assignments:
  wing_L.finish: wing_outboard
surface:
  climb: &surface
    wing_outboard: {kind: prescribed, surface: Outboard upper wing, region: surface, source: Assumed outer flow, plate_x_m: 1.2, speed_ratio: 1.13}
  cruise: *surface
  descent: *surface
powered: {climb: {}, cruise: {}, descent: {}}
```

| `prescribed` field | Meaning |
|---|---|
| `kind` | `prescribed` |
| `surface`, `source` | Where the station is, and what the speed rests on |
| `region` | `surface`, or `slipstream` under `powered` |
| `plate_x_m` or `historical_edge_m` | Turbulent plate from an effective origin, or a fixed thickness. One of the two. |
| `speed_ratio` | Local speed over true airspeed. Default 1. |
| `drag_projection` | Default 1 |

### Supplying a velocity profile

A profile is a wall-normal set of samples at one surface and operating point.

| `profile` field | Meaning |
|---|---|
| `kind`, `state` | `profile`, `attached_turbulent` |
| `surface`, `source` | Where the profile is, and where it comes from |
| `operating_point_sha256` | Binds it to the phase's condition, below |
| `Ue_m_s`, `rho_kg_m3`, `mu_Pa_s` | Edge speed, density and viscosity, SI |
| `y_m`, `u_m_s` | At least four wall distances and speeds, from the no-slip point $(0, 0)$ |
| `smooth_tau_wall_Pa` | Optional. Smooth-wall shear for the rough-wall method. |
| `dp_ds_Pa_m` | Optional. Streamwise pressure gradient, positive when pressure rises downstream. Reported, not applied. |
| `drag_projection` | Default 1 |
| `applicability` | Required with a wall shear or a nonzero gradient |

Get the binding hash from the plan:

```python
from exdrag.studies.local_flow import operating_point_digest
operating_point_digest(plan.points["cruise"], plan.baseline.S_ref_m2)
```

Speeds must not decrease and must end exactly at $U_e$. The second sample must lie below $`0.99\,U_e`$ and the second-to-last at or above it, so the 99% point is bracketed inside the profile. The reduction is described in [flow and atmosphere](../theory/flow.md#supplied-velocity-profiles).

### Supplying an extracted CFD line

Use `kind: extracted` for a wall-normal line taken straight from a solution, in the solver's units. ExDrag finds the edge, checks the line and builds the station. The method and checks are in [flow and atmosphere](../theory/flow.md#extracted-cfd-profiles). [Standard CFD output](cfd-output.md) sets out what to export from FUN3D.

```yaml
tail:
  kind: extracted
  state: attached_turbulent
  surface: Horizontal stabilizer, upper, 30% chord
  source: Cruise solution, revision C, line extraction
  operating_point_sha256: <operating_point_digest of the phase>
  length_scale_m: 0.001          # y in mm
  velocity_scale_m_s: 148.67     # u and v over V
  pressure_scale_Pa: 12567.9     # p and tau_wall over rho V^2
  pressure_offset_Pa: 0
  rho_kg_m3: 0.5686              # constant density, or give rho samples and density_scale_kg_m3
  mu_Pa_s: 1.55e-5
  max_edge_shift: 0.15
  applicability: Attached upper-surface flow at cruise
  fine:   {mesh_id: M2, y: [...], u: [...], v: [...], p: [...], tau_wall: 0.0012}
  coarse: {mesh_id: M1, y: [...], u: [...], v: [...], p: [...], tau_wall: 0.0011}
  max_mesh_difference: 0.03
  fallback: {plate_x_m: 0.75, speed_ratio: 0.95}
```

| `extracted` field | Meaning |
|---|---|
| `kind`, `state`, `surface`, `source`, `operating_point_sha256` | As for a profile, with `kind: extracted` |
| `length_scale_m`, `velocity_scale_m_s` | Required. SI = value × scale for `y`, and for `u` and `v`. |
| `pressure_scale_Pa`, `pressure_offset_Pa` | Required with `p` or `tau_wall`. SI pressure = value × scale + offset. Shear uses the scale only. |
| `rho_kg_m3` or `density_scale_kg_m3` | Constant SI density, or the scale for `rho` samples. One or the other. |
| `gamma` | Ratio of specific heats. Selects the compressible reconstruction, which needs `p` and `rho` at every sample. |
| `mu_Pa_s` | Edge viscosity, for $Re_\theta$ and the smooth-wall state |
| `fine` | The line: `mesh_id`, `y` from the wall (first sample 0, with `u` 0), tangential `u`, optional wall-normal `v`, static `p`, `rho` and wall shear `tau_wall` |
| `max_edge_shift` | Limit on the relative change in $\delta_{99}$ when the line is cut to 75 % of its height ([edge stability](../theory/flow.md#quality-checks)). Give this, `max_edge_disagreement` or both. |
| `max_edge_disagreement` | Limit on the relative gap between the reconstructed and outer-velocity edges. It grows with the line length through a pressure gradient, so prefer `max_edge_shift`. |
| `coarse`, `max_mesh_difference` | Optional, together. The same line on another mesh, and the limit on relative change in $\delta_{99}$, $\theta$ and $C_f$ |
| `fallback` | Optional plate proxy (`plate_x_m` or `historical_edge_m`, `speed_ratio`) used if the line is rejected |
| `drag_projection`, `dp_ds_Pa_m`, `applicability` | As for a profile. A wall shear also requires `applicability`. |

Give `p` whenever you have it. Without it only the outer-velocity edge is possible, the station reports `edge_method: outer_only`, and the agreement check is skipped. A rejected line without a fallback makes every effect on the station unresolved, with the reason in its ledger note. If a tolerance group acts on one of those effects, the whole sensitivity or flow study stops with that reason, because the group cannot be ranked. Add a `fallback` or remove the group to run it. `stations.csv` lists the edge method, edge disagreement, edge shift (when `max_edge_shift` is set), interpolation error, mesh ID, mesh difference and any rejection for every station.

**Mesh dependence in drag.** When a line has a `coarse` mesh, the `coarse` variant prices that station from the coarse line and leaves every other station as it is. Both variants apply every check to both lines. A line that fails on either mesh, or whose thicknesses or $C_f$ differ by more than `max_mesh_difference`, is rejected on both, so the drag change reflects accepted lines only. The study reports it in `meshes.csv`, one row per effect on those stations, and `mesh_totals.csv`, the change in each phase's nominal counts. Set the top-level `max_mesh_force_change_counts` in the flow study to stop publication when any phase changes by more than that many counts. The limit applies to the net change of the phase, so opposite changes on two stations can cancel. Check `meshes.csv` for the parts. If a method accepts one mesh and refuses the other, the study stops and names the effects, with or without a limit. The tolerance rankings are also repeated on the coarse mesh, so a ranking that depends on the mesh shows up in `rankings.csv`.

## Uncertainty studies

Samples stated distributions through the nominal scenario and reports the spread in counts by source kind and by source. See [uncertainty](uncertainty.md).

## As-built studies

Replaces drawing values with measured readings and compares the rebuilt article with the drawing. See [as built](as-built.md).

### Inspection exports

Takes the readings from CSV files exported by the inspection system, pinned by SHA-256. See [inspection exports](inspection-exports.md).

## Increment tables

An increment table evaluates the plan's nominal scenario over a grid of flight conditions and writes the drag increment at each point, for a performance model to read. The format is ExDrag's own; an adapter for a particular performance tool is separate. See [`atr42_increments.yaml`](../../cases/atr42_increments.yaml) and the [worked example](../examples/atr42-increments.md).

| Field | Meaning |
|---|---|
| `version` | `"1"` |
| `id`, `applicability` | Identity, and where the table may be used |
| `phases` | Plan phases, each a categorical axis |
| `altitude_ft`, `isa_offset_K` | Strictly increasing values |
| `ktas` or `mach` | The speed axis, one of the two. Mach is converted to true airspeed at each altitude and offset. Each row keeps the value as given in `grid_speed`, so a table can be keyed on the grid without matching recomputed numbers. |

**Axes.** Altitude, speed and ISA offset are the only declared fields that reach a method, so they are the continuous axes. Each point keeps the rest of its phase's operating point: mass, lift, attitude, flap, power and cooling schedule. Those enter no method, so the increment does not depend on them or on $C_L$; `phases.csv` lists them and the metadata names them in `not_in_any_method`. Mach, $C_L$ and $Re$ are reported at each point. No method has a compressibility term: the increment changes with speed and altitude through $q_\infty$, the local layers and the Reynolds number.

**Blank points.** A point is left blank, with its reason in `scope_note`, if the model refuses to build it (for example a plate station outside its Reynolds-number range, named in the reason) or if its priced effects differ from those at the phase's own condition. A consumer then sees a gap rather than a change of scope hidden in a smooth table. Nothing is interpolated or filled.

**Held fixed.** A fixed-thickness station keeps its thickness at every point, and rows of supplied curves, friction coefficients, cooling streams and installed drag areas keep values that belong to one condition. The metadata lists both, and `held_counts` gives the held rows' share of each point. A phase with fixed station overrides, as a flow study writes, is refused, because those stations are bound to one condition.

**Identity.** `increments.json` carries the SHA-256 of the plan and grid snapshots, the package and catalog versions, the catalog hash, the plan's geometry, scope and flow references, and the number of priced rows per method ID over the in-scope points.

## Outputs

Every study folder has the same shape, and `--verify` checks it from the outside in:

```mermaid
flowchart TB
    F["study folder"] --> I["index.html<br/>the page to open"]
    F --> T["tables (.csv) and the result (.json)"]
    F --> S["snapshots of every input"]
    F --> M["study manifest<br/>SHA-256 of the files above"]
    F --> R["runs/ or one folder per case"]
    R --> C["case folder: summary.html · ledger.csv · report.json<br/>case.snapshot.json · catalog.json · manifest.json"]
```

| Study | Files |
|---|---|
| Inventory | `index.html`, `matrix.csv` (conditions, subtotals, coverage), `effects.csv` (matched differences by key), `inventory.snapshot.json`, one case folder per case, `study.manifest.json` |
| Sensitivity | `index.html` (a tornado per phase), `rankings.csv`, `reconciliation.csv`, `sensitivity.json`, `plan.snapshot.json`, a nested inventory batch in `runs/`, `sensitivity.manifest.json` |
| Local flow | `index.html`, `rankings.csv`, `nominal.csv`, `effects.csv`, `stations.csv`, `comparison.json`, both snapshots, one inventory batch per variant, `flow.manifest.json`. With a coarse mesh also `meshes.csv` and `mesh_totals.csv`. |
| Uncertainty | `index.html`, `summary.csv` (one row per phase, level and set, plus an `interaction` row per level), `samples.csv` (every draw and its result), `uncertainty.json`, the plan and statement snapshots, `measurements.snapshot.json` when readings are sampled, `uncertainty.manifest.json` |
| As built | `index.html`, `summary.csv` (drawing and as-built counts by phase), `effects.csv` (matched differences, `measured` or `drawing`), `records.csv` (with the row's `count` beside the number of readings, of readings taken and, with areas, the effective number, whether the record is `priced`, the instrument's bias and repeatability with its basis, the spread of its repeats, and the export each record's readings came from), `readings.csv` (each reading against its limits, with the repeats averaged into it, its area if weighted, its guard-band range and decision), `aggregation.csv` (pricing by reading), `as_built.json`, both snapshots, a drawing and an as-built case folder per phase, `as_built.manifest.json` |
| Increment table | `index.html` (counts against speed per altitude, and a table per phase), `increments.csv` (one row per point: flight state, $C_L$, force, drag area, $\Delta C_D$, counts, held counts, coverage), `effects.csv` (every added row at every point), `phases.csv` (the labels of each phase), `increments.json` with the metadata, both snapshots, `increments.manifest.json` |

A study refuses to publish if any comparison has missing scope, undeclared keys, inconsistent baseline ownership, changed eligibility, an unpriced tolerance target, or an unmatched condition. Repair the plan before rerunning. Use a fresh destination for each controlled review.
