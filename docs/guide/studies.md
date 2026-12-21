# Studies

[Docs](../README.md) · [Case format](cases.md) · [Worked example](../examples/atr42-inventory.md)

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

| Study | Command | Cases |
|---|---|---|
| Inventory | `exdrag-study inventory plan.yaml -o out` | phases × scenarios |
| Sensitivity | `exdrag-study sensitivity plan.yaml -o out` | phases × (scenarios + 2 per priced tolerance group) |
| Local flow | `exdrag-study flow plan.yaml flow.yaml -o out` | 3 flow variants × the sensitivity cases, or 4 when an extracted line has a coarse mesh |
| Uncertainty | `exdrag-study uncertainty plan.yaml uncertainty.yaml [--measurements measurements.yaml] -o out` | phases × (one set per source kind + one per source + `all`) × `samples` |
| As built | `exdrag-study as-built plan.yaml measurements.yaml -o out` | phases × (drawing + as built) |
| Increment table | `exdrag-study increments plan.yaml grid.yaml -o out` | phases × altitudes × speeds × ISA offsets |

`exdrag-study <study> --verify out`, with no plan or `-o`, checks every hash, recompiles the saved plan, replays each case and reproduces the tables. `python -m exdrag.studies` is the same command. The `examples.atr42_*` runners call these with the ATR-scale inputs.

## Inventory plans

A plan describes the aircraft once and compiles each phase and scenario to a case. See [`atr42_inventory.yaml`](../../cases/atr42_inventory.yaml).

| Field | Meaning |
|---|---|
| `version` | `"2"` |
| `id`, `configuration`, `applicability`, `geometry_revision`, `scope_reference`, `flow_reference` | Identity and evidence references copied into each case |
| `expected_effects` | The independent list of physical keys, as for a case |
| `baseline` | As for a case |
| `stations` | Station proxies: `plate_x_m` (turbulent plate from an effective origin) or `historical_edge_m` (fixed thickness), plus `speed_ratio` and `drag_projection` |
| `points` | Named [operating points](cases.md#operating-point). Every field must be declared, and every point names the same propellers. |
| `assemblies` | Reusable feature templates with `zone`, `instances` and `features` |
| `tolerances` | Named groups of `effects` with one `dimension`, absolute `low`, `nominal`, `high`, `drawing_revision` and `inspection_station` |
| `scenarios` | Named selections of tolerance limits. `nominal: {}` is required. |

**Assemblies.** Each instance qualifies every feature: instance `door_L` with feature `edge` and effect `leading_edge` gives row `door_L.edge` and key `door_L.leading_edge`. Explicit instance names keep keys stable when rows are reordered. Counts are per instance. Cooling circuits and stations keep global names.

**Station proxies.** For each phase a proxy becomes an attached turbulent station at local speed $`U_e = r\,V_\infty`$:

```math
q_e = \tfrac12 \rho_\infty (r V_\infty)^2 .
```

A `plate_x_m` station recomputes the turbulent plate at that speed, density and viscosity. A `historical_edge_m` station keeps its thickness fixed.

**Tolerances.** Supported dimensions are `signed_height_mm`, `height_mm`, `length_mm`, `ks_um` and `width_mm`. The nominal must equal the plan geometry. Each key and dimension may have one tolerance.

**Gap widths.** A `width_mm` limit is checked on an [as-built](#as-built-studies) article and never priced. Hoerner's groove charts hold only at their reference size, and a groove curve at one width over $\delta$, so almost any other width falls outside every gap method. The limit is never applied to the geometry, never varied by the sensitivity ranking, and no scenario may select it. It may name any primary effect, including one ExDrag cannot price, such as an unmodeled flap hinge gap; where the feature has a width (a groove), the nominal must equal it. A scenario such as `low: {rings: low, doors: low}` moves the named groups. Unlisted groups stay nominal. Limits are deterministic and carry no probability.

## Sensitivity ranking

The sensitivity study keeps the plan's scenarios and adds `only_<group>_low` and `only_<group>_high` for each group. Within each phase, every group's sampled range is

```math
R_g = \max(0,\ \Delta_{low},\ \Delta_{high}) - \min(0,\ \Delta_{low},\ \Delta_{high}),
```

with $\Delta$ the change in evaluated counts from nominal. Groups are ranked by $R_g$. Equal ranges share a rank. Each side also gets a slope, $\Delta/(x_{limit}-x_{nominal})$, in counts per unit.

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

Each entry is `kind: prescribed`, a proxy with `surface`, `region` and `source`; `kind: profile`, a clean SI velocity profile; or `kind: extracted`, a raw CFD line that ExDrag reduces and checks. `assignments` moves effect keys onto flow-study stations. Geometry, baseline, scope and operating point must not change across variants. The local flow alone differs.

### Supplying a velocity profile

A profile is a wall-normal set of samples at one surface and operating point, with `kind: profile`, `state: attached_turbulent`, `surface` and `source`. Give at least four positions `y_m` and speeds `u_m_s` in SI, starting at the no-slip point $(0, 0)$, with edge `Ue_m_s`, `rho_kg_m3` and `mu_Pa_s`. Bind it to its condition with `operating_point_sha256`:

```python
from exdrag.studies.local_flow import operating_point_digest
operating_point_digest(plan.points["cruise"], plan.baseline.S_ref_m2)
```

Speeds must not decrease and must end exactly at $U_e$. The second sample must lie below $`0.99\,U_e`$ and the second-to-last at or above it, so the 99% point is bracketed inside the profile. The reduction is described in [flow and atmosphere](../theory/flow.md#supplied-velocity-profiles). Optional `smooth_tau_wall_Pa` supplies the smooth-wall shear for the rough-wall method. Optional `dp_ds_Pa_m` records the streamwise pressure gradient, positive when pressure rises downstream. It is reported as a diagnostic and not applied to any correlation. A shear or a nonzero gradient requires an `applicability` statement.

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

| Field | Meaning |
|---|---|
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

An uncertainty study samples stated distributions through the plan's nominal scenario and reports the spread in counts by source kind and by single source. See [`atr42_uncertainty.yaml`](../../cases/atr42_uncertainty.yaml) and the [worked example](../examples/atr42-uncertainty.md). With `--measurements`, it samples an [as-built](#as-built-studies) article instead: see [`atr42_as_built_uncertainty.yaml`](../../cases/atr42_as_built_uncertainty.yaml) and [how firmly the readings fix it](../examples/atr42-as-built.md#how-firmly-the-readings-fix-it).

| Field | Meaning |
|---|---|
| `version` | `"1"` |
| `id`, `applicability` | Identity, and where the distributions may be used |
| `seed`, `samples` | Integer seed (≥ 0) and samples per set (≥ 10) |
| `phases` | Plan phases to sample |
| `sources` | Named statements, below. Each needs a `source`. A name may not be a kind, `all`, `interaction` or a table column. |
| `max_standard_error_counts` | Optional. Publication stops if the standard error of the mean of the `all` set exceeds it in any phase. |
| `measurements` | Optional. The `id` of the measurement file given with `--measurements`. Required by a `measured`, `representativeness` or `gauge` source, and refused without the file or with another one. |

| Kind | Fields | Applied as |
|---|---|---|
| `metrology` | `effects`, `dimension` (`signed_height_mm`, `height_mm`, `length_mm`, `ks_um`) | The drawn value replaces the dimension of every listed primary feature. The nominal must lie inside the range. |
| `measured` | `record` (a record of the measurement file) | Each draw resamples the record's readings with replacement, as many as it holds, and reduces them by the record's own `reduction`. Texture patches are resampled whole. The spread is how firmly those readings fix the as-built value, and shrinks as readings are added. Resampling gives the readings' population spread over $`\sqrt{n}`$, a factor $`\sqrt{(n-1)/n}`$ below the usual standard error: 9% low at six readings. With area weights each pick keeps its reading's area and the resample is weighted alike; its spread then scales roughly with `effective_readings` instead of $n$, and the weighted mean of a resample is a ratio, slightly biased for few readings. With `largest_magnitude` a resample never exceeds the largest reading, so the spread is one-sided and understated. |
| `representativeness` | `record` (a priced record of the measurement file), `apply` (`offset` in the record's plan unit, µm of $k_s$ for texture, or `factor`) | How far the record's value may sit from the surface its readings stand for, when they were taken where access allowed rather than at random. One draw moves the record's value after any `measured` resample and `gauge` redraw, so it sits beside both. The readings' scatter cannot show this, so it is stated, and its `source` says on what grounds. The range must contain 0 (offset) or 1 (factor), so the as-built value can occur, and neither end may make the value unphysical from any value the record's other sampled sources can give it: from its smallest and largest reading if it is resampled, each at either end of a sampled bias. It does not shrink as readings are added. |
| `gauge` | `instrument` (an instrument of the measurement file, with a `bias`) | One uniform draw of the instrument's actual bias over its stated range (the shape is assumed; the calibration states only the limit), applied to every record taken with it, with or without a `measured` draw on the same record. It does not shrink as readings are added. Repeatability is already in the readings' scatter and is not drawn again, even when the instrument states it for the guard band. |
| `batch` | `effects`, `dimension`, `apply` (`offset` in plan units, or `factor`) | One draw moves every listed primary feature from its own plan value: a tool setting or a paint lot shared by several features. The range must contain 0 (offset) or 1 (factor), and neither end may make a height or length zero or negative, a signed height zero or of the other sign, or a roughness negative. Only the stated dimension moves; a declared frontal area, for example, stays. |
| `operating_point` | `field` (`altitude_ft`, `ktas`, `isa_offset_K`) | An offset added to that field of every sampled phase. These are the only fields that reach a method. |
| `model` | `method` (a method ID) | A factor on the force of every row priced by that method, applied after evaluation. Exact for a method of the form $`q\,A\,C`$. The catalog is not changed. |

Each `distribution` is `{shape: uniform, low, high}`, `{shape: triangular, low, mode, high}` or `{shape: empirical, values: [...]}`. Only bounded shapes are accepted, so no draw leaves its range. An empirical distribution lists values observed or derived elsewhere, such as air-data errors from a calibration or test-to-prediction ratios from a method validation. It takes at least two values, each equally likely, so a repeated value is drawn as often as it is listed; a draw picks one, and every range rule applies to the smallest and largest. Only `operating_point` and `model` sources take one: listed dimensions would be readings, which belong in a [measurement file](#as-built-studies), and `metrology`, `batch` and `representativeness` take bounded shapes only. A list carries its values' own scatter, no more: a short list understates the tails, and the 5% and 95% points of a set come from a few distinct values. A list of ratios rarely averages 1, nor a list of errors 0, so its mean shift is the bias the list records, not sampling noise. The statement's `source` names where the values come from. Nothing has a default: an undeclared quantity stays at its plan value. Plan tolerance limits carry no probability and are not sampled; use the [sensitivity ranking](#sensitivity-ranking) for them. Metrology here means the uncertainty of a stated dimension; part-to-part scatter shared by a batch is a `batch`. A feature's dimension takes at most one metrology or batch statement; they are never stacked. A batch moves whole rows, so scatter between the items of one row, such as 200 heads in `wing_L.fasteners`, is not represented; independent batches need one statement each.

**As built.** Given a measurement file, the nominal of every phase is the article as built: each record's reduced value replaces the drawing value, exactly as in the [as-built study](#as-built-studies), with the same linkage checks. Records with no `measured` or `gauge` source stay at their reduced value, and `width_mm` records leave the drawing value. A `metrology` or `batch` statement may not act on a dimension the file measures. The measurement file is saved as `measurements.snapshot.json`, so the study replays without it. A measured spread mixes gauge repeatability with part scatter; the remaining gauge bias is a `gauge` source. Resampling treats the readings as a random sample of the surface. Readings taken where access allows may all miss a region that differs, which their scatter cannot show; state that as a `representativeness` source. No source splits a surface into regions: one reading per region, resampled across regions, counts real differences between regions as sampling noise.

**Draws.** Each source has its own random stream, seeded from SHA-256 of `"<seed>:<name>"`. Adding, removing or reordering another source leaves its draws unchanged, and so does the Python hash seed.

**Separation.** For each phase the study evaluates one set per kind present, with only that kind's sources drawn and the rest at nominal, one set per source alone, then the set `all`, with every source on the same draws. Sample $i$ of each set therefore uses the same values. A set that draws the same sources as an earlier one, such as a kind with one source, reuses its samples. The column `level` is `kind`, `source` or `all`. Each level has an `interaction` row comparing the joint counts $C_{\mathrm{all},i}$ with the additive prediction from the nominal $C_0$ and each kind's, or each source's, own change:

```math
A_i = C_0 + \sum_k \left( C_{k,i} - C_0 \right), \qquad
\sigma^2_{\mathrm{int}} = \operatorname{var}(C_{\mathrm{all}}) - \operatorname{var}(A), \qquad
\Delta_{\mathrm{int}} = \overline{C_{\mathrm{all}}} - \overline{A} .
```

Using $\operatorname{var}(A)$ rather than $\sum_k \sigma^2_k$ cancels the chance covariance between independent kinds, which at a few hundred samples can be as large as the interaction. What remains is non-additive, such as a model factor on a row whose geometry is also drawn. The source interaction also holds what sources of one kind do together, such as two batches on one row's two dimensions. It can still be negative when it is small. It is left blank if any set in the phase has an out-of-scope sample.

**Coverage.** A sample whose priced rows or missing effects differ from nominal, for example a draw that takes a feature outside its method's domain, is counted in `out_of_scope` and left out of every statistic. Check it is zero before using a set.

**Statistics.** For the in-scope samples of each set, in counts: mean, shift from nominal, standard deviation, variance, standard error of the mean $`s/\sqrt{n}`$, and `split_half` (mean of the second half minus the first). A converged set has `split_half` within about twice the standard error; a larger value calls for more samples. The 5% and 95% points are given only for 200 or more samples, so that each tail holds at least ten draws; the median always. Mean and spread of force in newtons are given beside the counts, because an operating-point draw also changes $q_\infty$.

## As-built studies

An as-built study replaces drawing values in the plan's nominal scenario with measured readings and compares the rebuilt article with the drawing, effect by effect, at each phase. See [`atr42_wing_measurements.yaml`](../../cases/atr42_wing_measurements.yaml) and the [worked example](../examples/atr42-as-built.md). The measurement file is separate from the scope survey: the survey decides which effects exist, the measurements give their size.

| Field | Meaning |
|---|---|
| `version` | `"2"` |
| `id`, `article`, `date`, `applicability` | The measurement record, the article measured, and where the readings may be used |
| `instruments` | Named instruments, below |
| `exports` | Optional. Named [inspection exports](#inspection-exports) that records take readings from |
| `records` | Named records, one per effect and dimension, below |

| Instrument field | Meaning |
|---|---|
| `description` | What it is and how it was used |
| `bias` | Optional. `{form, value, limit}` from calibration. A reading is the true value plus `value` (`form: offset`, in the readings' units) or times `value` (`form: factor`). `limit` is the half-width of the bias left after correction. A texture bias must be a factor; it acts on rms, and so on $k_s$ alike. |
| `calibration` | The certificate or check the bias comes from. Required with a bias. |
| `repeatability` | Optional. `{form, sd, coverage_factor}` from a gauge study: one standard deviation of repeat readings of one point, `absolute` in the readings' unit or `relative` to the reading, and the coverage factor $k$ that sets the guard band. `coverage_factor` is required. A relative `sd` is a fraction, not a percentage, and $k$ times it must stay below 1. A texture repeatability must be relative; it acts on rms, and so on $k_s$ alike. Used only in the guard band. |
| `gauge_study` | The study the repeatability comes from. Required with a repeatability. |
| `computed_repeatability` | Optional, instead of `repeatability`. `{coverage_factor}`: take the repeatability from the [repeats](#inspection-exports) in the exports, and widen readings by $k$ of it in the guard band. See *Repeats* below. |

| Record field | Meaning |
|---|---|
| `effect` | A primary `add` effect key in the plan. For `width_mm`, any primary effect. |
| `dimension` | `signed_height_mm`, `height_mm`, `length_mm`, `ks_um`, `texture`, or `width_mm` (checked, not priced: see *Gap widths* below) |
| `readings` | Raw readings in plan units. For `texture`, each is `{rms_um, skewness}`. Or `{export, ids}` to take them from an [export](#inspection-exports). |
| `reduction` | `mean`, `area_weighted_mean`, `median` or `largest_magnitude`. Required. See *Area weights* below. |
| `areas` | With `area_weighted_mean` only, and then required: the relative area each listed reading stands for, all positive. Readings from an export take theirs from its `area` column, or from `areas` given by id, `{id: area}`, naming exactly the record's ids, each of which must give one reading. |
| `drawing_revision`, `inspection_station` | Where the readings were taken |
| `instrument` | The name of the instrument. Records that share one must measure the same unit: mm, µm or texture. |

**Rebuild.** Each record is reduced to one value, which replaces the drawing value of that effect. The evidence of the row records the measurement ID, record, drawing revision, station, statistic and number of readings, or of points and the readings taken where some points were read more than once. Unmeasured rows keep their drawing values; `effects.csv` marks each row `measured` or `drawing`. The drawing and as-built cases are ordinary cases and each replays with `exdrag --verify`.

**Bias.** Every reading is corrected for its instrument's stated bias before anything else: limits, reduction, pricing by reading and the rebuild. Both ends of the remaining range must keep each corrected reading physical, and a correction may not change the sign of a step. `readings.csv` gives each reading as taken (`raw_value`, the $k_s$ before correction for texture) and corrected (`value`). The remaining range also sets the guard band below. The row evidence names a correction that changes the readings.

**Texture.** Each reading is converted to $k_s$ by the [Flack–Schultz](../theory/flow.md#rough-wall) fully rough correlation, then reduced. The rebuilt row carries the reduced $k_s$, and the rough-wall closure applies as for any measured $k_s$.

**Tolerance link.** If a plan tolerance covers the effect and dimension, the record must name the same drawing revision and inspection station, or the study stops. Every reading is classified against the limits. Readings outside them are priced and counted, not refused. Where no plan tolerance covers the effect and dimension, the drawing revision and station are recorded in the row evidence but checked against nothing, and the readings have no limits.

**Guard band.** A reading also gets a decision that allows for the instrument. Its `true_low` and `true_high` in `readings.csv` are the reading widened by $k$ standard deviations of the instrument's repeatability, then corrected at both ends of the remaining bias: the true values the instrument cannot tell apart, at the stated coverage. Repeatability acts on the reading as taken, so it is widened before correction, and with a factor bias the band is the widest of the four corrected ends. The two add linearly, which is conservative, and with no repeatability the band is the bias range alone. The reading is `conforming` only if that whole range is within the limits, `nonconforming` only if it is wholly outside, and `indeterminate` otherwise; this guard-bands the limits in the manner of ISO 14253-1, with the remaining bias and the repeatability as the uncertainty. A range ending on a limit counts as within it. `within_limits` keeps the plain classification of the corrected value. `records.csv` counts readings outside, nonconforming and indeterminate, and `summary.csv` totals them. An instrument with neither a bias nor a repeatability has no band, so every reading is decided as it stands. The band covers the instrument only. The scatter of a record's readings is not used: they are different features, so their spread is the article's, not the gauge's. Only repeats of one point measure the gauge. A widened end is not checked for being physical, since nothing is priced there. A reading with no limits gets no decision, and its record's counts are blank. Pricing is unaffected.

**Gap widths.** A `width_mm` record is checked and not priced. It needs the plan's `width_mm` limit for its effect, with the same drawing revision and inspection station. Its readings are corrected, classified and guard-banded like any other, and reported in `records.csv` and `readings.csv`, with `priced` false and the limit's nominal as `drawing_value`. The case keeps the drawing: the row is unchanged, evidence included, so an open row keeps its reason in the ledger. `records.csv` and `readings.csv` are the record of the check. `effects.csv` marks the row `drawing`, `aggregation.csv` has no row for it, and `summary.csv` counts only priced records in `measured_effects`, while its reading totals (outside, nonconforming, indeterminate) include gap readings. An [uncertainty study](#uncertainty-studies) may not sample it, with a `measured` source or with a `gauge` source whose instrument serves only such records.

**Repeats.** An export with a `point` column marks repeats: rows with the same id and point are readings of one point. Their mean is one reading, at the place of the first of them, so a point read three times counts once in the reduction, in pricing by reading and in an uncertainty study's resampling. `readings.csv` gives the number averaged into each reading as `repeats`, and `records.csv` gives `readings_taken` beside `readings`. The snapshot keeps each point's readings in `repeat_readings`, written on import and refused in a measurement file. Their spread within points is pooled over every record of the instrument:

$$s = \sqrt{\frac{\sum_i \sum_j (x_{ij} - \bar x_i)^2}{\sum_i (m_i - 1)}}$$

for points $i$ read $m_i$ times, with $\sum_i (m_i - 1)$ degrees of freedom. It is absolute, in the readings' unit, from the readings as taken. `records.csv` reports it as `computed_sd` and `computed_df` for every instrument with a repeated point. It is used only where the instrument asks for it with `computed_repeatability`, which takes the place of a stated repeatability and needs at least one repeated point; `repeatability_basis` says which one the band used. A stated repeatability governs, and the computed one is reported beside it. With neither, the spread is reported and no repeatability enters the band. The band about a point's mean uses the SD of one reading, not of the mean, which is conservative. $k$ is stated: with few degrees of freedom, $k = 2$ covers less than 95%. Repeats of a texture patch are refused, since rms and skewness do not average into one $k_s$.

**Area weights.** Patches spaced unevenly stand for unequal areas, and a plain mean gives each the same say. A record opts in with `reduction: area_weighted_mean`, which weights each reading by its area:

```yaml
  paint:
    reduction: area_weighted_mean
    readings: [{rms_um: 1.6, skewness: 0.10}, {rms_um: 1.9, skewness: 0.25}, {rms_um: 1.4, skewness: -0.05}]
    areas: [4, 1, 2]       # relative: any unit, only the ratios matter
```

The weights apply wherever the record's readings are combined: the rebuild, pricing by reading (the residual compares like with like) and an uncertainty study's resampling, where each area travels with its reading. Equal areas give exactly the mean. `readings.csv` gives each reading's `area`, and `records.csv` gives `effective_readings`, the number of equally weighted readings that would fix the mean as firmly, $`(\sum a)^2 / \sum a^2`$. When the areas are unrelated to the values, the scatter of a resample scales roughly with it rather than with the number of readings. Areas usually divide a surface into regions, and a resample does not keep each region's share; see the limit on regions under [uncertainty studies](#uncertainty-studies). Areas belong to points, so the repeats of one point share theirs. Only a mean takes areas: a weighted median or largest value has no use here, and the study stops for areas on any other reduction. Weights describe the surface a reading stands for, not how far it represents it; for that, see the [`representativeness`](#uncertainty-studies) source.

**Pricing by reading.** Force is not linear in a dimension, so the force at the reduced value differs from the mean of the forces priced at each reading. `aggregation.csv` gives both and their difference, `residual_counts`, for every record and phase. The as-built total uses the reduced value.

**Refusals.** The study stops for a record on an effect that is not a primary addition or has no such dimension, a `width_mm` record without a plan `width_mm` limit or on an effect that is not a primary feature, a signed height of the opposite sign to the drawing, two records on one target, an unknown instrument, an instrument serving records in different units, a texture bias that is not a factor, a bias without its calibration, a repeatability without its gauge study or coverage factor, a texture repeatability that is not relative, a relative SD given as a percentage, a stated and a computed repeatability on one instrument, a computed repeatability with no repeated point or with every repeat identical (its resolution governs; state a repeatability instead), a correction that makes a reading unphysical or changes the sign of a step, a reduced value its method cannot price, or a single reading its method cannot price. Each message names the record and effect. Areas are refused on any reduction but `area_weighted_mean`, and that reduction is refused without one positive area per reading, listed, from an export's `area` column or by export id; with areas for an export given as a list, both by id and in a column, or by ids other than the record's; with an id that gives several readings an area by id; or with repeats of one point given different areas.

### Inspection exports

A record can take its readings from a CSV file exported by the inspection system instead of listing them. Name each export once with the SHA-256 of its bytes, and give the record the ids it takes. [`atr42_wing_export.yaml`](../../cases/atr42_wing_export.yaml) takes the example's readings from [`atr42_wing_gauges.csv`](../../cases/atr42_wing_gauges.csv) and [`atr42_wing_texture.csv`](../../cases/atr42_wing_texture.csv).

```yaml
exports:
  gauges: {file: atr42_wing_gauges.csv, sha256: 5301c22a650f9dd1b4959f833d4c50dde0c4db759dc124b82099a791ad91d8be}
records:
  covers:
    readings: {export: gauges, ids: [CVR-01, CVR-02, CVR-03, CVR-04, CVR-05, CVR-06]}
    # effect, dimension, reduction, drawing_revision, inspection_station and instrument as for listed readings
```

| Column | Meaning |
|---|---|
| `id` | Required. The inspection system's feature or point id. A record takes every row whose id it lists. |
| `value` | A reading in the record's unit. Or: |
| `rms_um`, `skewness` | A texture reading. An export holds one kind. |
| `unit` | Optional. `mm`, or `um`, `µm` (micro sign) or `μm` (Greek mu). Each row a record takes must be in the record's unit; for texture the unit is that of rms. |
| `instrument` | Optional. Each row a record takes must name the record's instrument. |
| `area` | Optional. The relative area the row's point stands for. Read only for a record with `reduction: area_weighted_mean` that gives no areas by id, which then requires it; positive, and equal for the repeats of one point. Otherwise ignored, so the column alone changes nothing. |
| `point` | Optional. The point read, as text. Rows with the same id and point are [repeats](#as-built-studies) of one point and give one reading, their mean. A blank point is refused, and so are repeats of a texture patch. Without it, every row is its own reading. To leave a `point` column that does not mark repeats unread, give `columns` without it. |

Other columns, such as a date or operator, are ignored, and so are rows that no record lists.

**Another layout.** An export in another layout is read as it is, so its hash still holds. Give the export `columns`, the heading for each role it should read, and say how the file is written if it is not plain comma-separated text. The example's texture export is a report with two lines above its headings, semicolons, decimal commas and the ISO 25178 names:

```yaml
  texture:
    file: atr42_wing_texture.csv
    sha256: cc6ee5e98e61165de3e8fedb38acd2d54cc8a79c5370d84aa01ba21d181ac5a7
    delimiter: semicolon
    decimal: comma
    heading_line: 3
    columns: {id: Patch, rms_um: "Sq [um]", skewness: Ssk, unit: Unit, instrument: Gauge}
```

A report that also ends with lines that are not data states its last line of data. For this file, the headings are on line 3 and the data end on line 5:

```text
Survey report;wing
Operator;A. N. Other
Patch;Sq [um];Ssk
PT-1;1,6;0,10
PT-2;1,9;0,25
End of report
```

```yaml
    heading_line: 3
    last_line: 5
```

With `columns`, only the mapped headings are read: `id`, and `value` or both `rms_um` and `skewness`, with `unit` and `instrument` checked only if mapped. Each mapped heading must appear exactly once; other headings may repeat or be blank. Headings match exactly, apart from surrounding spaces, and errors name the file's own heading. Quote ids and headings that YAML would read as a number or a yes/no, such as `"101"` or `"No"`; unquoted, they are refused. The mapped column must hold the reading itself in the record's unit. A deviation from nominal is not a reading, and nothing adds it to a nominal.

| Export field | Meaning |
|---|---|
| `file` | The file name beside the measurement file: `.csv`, `.tsv` or `.txt` in any case, with no folder. The whole file must be in its `encoding`, including lines and columns that are not read. |
| `encoding` | `utf-8` (default; a byte-order mark is allowed), `utf-16` (a byte-order mark is required, since without one the byte order is unknown), `windows-1252` or `iso-8859-1`. Digits, signs and delimiters are the same in all four, so a misstated single-byte encoding leaves the numbers alone; it garbles other characters, and a garbled unit or id is refused. |
| `sha256` | The SHA-256 of the file's bytes |
| `delimiter` | `comma` (default), `semicolon` or `tab` |
| `decimal` | `point` (default) or `comma`. A decimal comma needs a semicolon or tab delimiter. With it, `1,5` reads as 1.5 and `1.5` is refused, as is any digit grouping such as `1.234,5`. |
| `heading_line` | The line that holds the headings, counted from 1 (default). Lines above it are skipped whatever they hold; error messages count lines in the whole file. Every line below it must be a full row or empty, so a trailer such as an end-of-report line is refused unless `last_line` cuts it off. |
| `last_line` | Optional. The last line of data, counted in the whole file as `heading_line` is, and below it. Lines below are not read as rows, so a trailer may hold anything, a stray quote included. The study stops if the file ends above it, or if a line below it has, in its id column, an id a record takes: a row cut off by a wrong number would otherwise be lost silently. The file's bytes are pinned by its hash, so the number stays exact; the whole file is still decoded and checked for NUL characters. Without it, every line below the headings is read. |
| `columns` | Optional heading for each role, above |

- **Identity.** The file sits beside the measurement file and is named without a folder. If its bytes do not match the stated SHA-256 the study stops, so no reading changes unless the measurement file changes too. Compute the hash with `sha256sum file.csv` or `python -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" file.csv`. Keep the bytes as exported: an editor or checkout that converts line endings changes the hash.
- **Order.** Rows are read in file order, whatever the order of `ids`, so the readings equal a listed file written in that order.
- **Cells.** Each reading is a plain decimal number. Blanks, `nan`, `inf` and digit separators are refused with the file and line, as are a row of the wrong length, a unit or instrument that disagrees with the record, a listed id with no row, an id taken by two records, and an export that no record uses. Each row must sit on one line: a quoted cell that runs over a line end is refused, so an unbalanced quote cannot join the following lines into one cell and hide their rows. A NUL character and a cell longer than 131,072 characters are refused.
- **Replay.** The export is read once, when the measurement file is loaded. `measurements.snapshot.json` keeps the readings, each record's `source` and the export's file and hash, so the study verifies without the CSV. A rerun needs it: a snapshot whose readings came from an export is refused as a measurement file, because the hash cannot be checked again. `records.csv` and the page name the export and hash behind each record. The cases are those of the same readings listed.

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

| Study | Files |
|---|---|
| Inventory | `index.html`, `matrix.csv` (conditions, subtotals, coverage), `effects.csv` (matched differences by key), `inventory.snapshot.json`, one case folder per case, `study.manifest.json` |
| Sensitivity | `index.html` (a tornado per phase), `rankings.csv`, `reconciliation.csv`, `sensitivity.json`, `plan.snapshot.json`, a nested inventory batch in `runs/`, `sensitivity.manifest.json` |
| Local flow | `index.html`, `rankings.csv`, `nominal.csv`, `effects.csv`, `stations.csv`, `comparison.json`, both snapshots, one inventory batch per variant, `flow.manifest.json`. With a coarse mesh also `meshes.csv` and `mesh_totals.csv`. |
| Uncertainty | `index.html`, `summary.csv` (one row per phase, level and set, plus an `interaction` row per level), `samples.csv` (every draw and its result), `uncertainty.json`, the plan and statement snapshots, `measurements.snapshot.json` when readings are sampled, `uncertainty.manifest.json` |
| As built | `index.html`, `summary.csv` (drawing and as-built counts by phase), `effects.csv` (matched differences, `measured` or `drawing`), `records.csv` (with the row's `count` beside the number of readings, of readings taken and, with areas, the effective number, whether the record is `priced`, the instrument's bias and repeatability with its basis, the spread of its repeats, and the export each record's readings came from), `readings.csv` (each reading against its limits, with the repeats averaged into it, its area if weighted, its guard-band range and decision), `aggregation.csv` (pricing by reading), `as_built.json`, both snapshots, a drawing and an as-built case folder per phase, `as_built.manifest.json` |
| Increment table | `index.html` (counts against speed per altitude, and a table per phase), `increments.csv` (one row per point: flight state, $C_L$, force, drag area, $\Delta C_D$, counts, held counts, coverage), `effects.csv` (every added row at every point), `phases.csv` (the labels of each phase), `increments.json` with the metadata, both snapshots, `increments.manifest.json` |

A study refuses to publish if any comparison has missing scope, undeclared keys, inconsistent baseline ownership, changed eligibility, an unpriced tolerance target, or an unmatched condition. Repair the plan before rerunning. Use a fresh destination for each controlled review.
