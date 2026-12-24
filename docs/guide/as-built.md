# As-built studies

[Docs](../README.md) · [Studies](studies.md) · [Uncertainty](uncertainty.md) · [As built](as-built.md) · [Inspection exports](inspection-exports.md)

An as-built study replaces drawing values in the plan's nominal scenario with measured readings and compares the rebuilt article with the drawing, effect by effect, at each phase.

```mermaid
flowchart LR
    R["Readings<br/>listed or from exports"] --> B["Bias correction<br/>per instrument"]
    B --> D["Reduction<br/>one value per record"]
    D --> L["Limits and guard band<br/>conforming · indeterminate · nonconforming"]
    D --> P["Rebuilt nominal case"]
    P --> C["Compared with the drawing<br/>effect by effect"]
```

See [`atr42_wing_measurements.yaml`](../../cases/atr42_wing_measurements.yaml) and the [worked example](../examples/atr42-as-built.md). The measurement file is separate from the scope survey: the survey decides which effects exist, the measurements give their size.

| Field | Meaning |
|---|---|
| `version` | `"2"` |
| `id`, `article`, `date`, `applicability` | The measurement record, the article measured, and where the readings may be used |
| `instruments` | Named instruments, below |
| `exports` | Optional. Named [inspection exports](inspection-exports.md) that records take readings from |
| `records` | Named records, one per effect and dimension, below |

| Instrument field | Meaning |
|---|---|
| `description` | What it is and how it was used |
| `bias` | Optional. `{form, value, limit}` from calibration. A reading is the true value plus `value` (`form: offset`, in the readings' units) or times `value` (`form: factor`). `limit` is the half-width of the bias left after correction. A texture bias must be a factor; it acts on rms, and so on $k_s$ alike. |
| `calibration` | The certificate or check the bias comes from. Required with a bias. |
| `repeatability` | Optional. `{form, sd, coverage_factor}` from a gauge study: one standard deviation of repeat readings of one point, `absolute` in the readings' unit or `relative` to the reading, and the coverage factor $k$ that sets the guard band. `coverage_factor` is required. A relative `sd` is a fraction, not a percentage, and $k$ times it must stay below 1. A texture repeatability must be relative; it acts on rms, and so on $k_s$ alike. Used only in the guard band. |
| `gauge_study` | The study the repeatability comes from. Required with a repeatability. |
| `computed_repeatability` | Optional, instead of `repeatability`. `{coverage_factor}`: take the repeatability from the [repeats](inspection-exports.md) in the exports, and widen readings by $k$ of it in the guard band. See *Repeats* below. |

| Record field | Meaning |
|---|---|
| `effect` | A primary `add` effect key in the plan. For `width_mm`, any primary effect. |
| `dimension` | `signed_height_mm`, `height_mm`, `length_mm`, `ks_um`, `texture`, or `width_mm` (checked, not priced: see *Gap widths* below) |
| `readings` | Raw readings in plan units. For `texture`, each is `{rms_um, skewness}`. Or `{export, ids}` to take them from an [export](inspection-exports.md). |
| `reduction` | `mean`, `area_weighted_mean`, `median` or `largest_magnitude`. Required. See *Area weights* below. |
| `areas` | With `area_weighted_mean` only, and then required: the relative area each listed reading stands for, all positive. Readings from an export take theirs from its `area` column, or from `areas` given by id, `{id: area}`, naming exactly the record's ids, each of which must give one reading. |
| `drawing_revision`, `inspection_station` | Where the readings were taken |
| `instrument` | The name of the instrument. Records that share one must measure the same unit: mm, µm or texture. |

### Rebuild

Each record is reduced to one value, which replaces the drawing value of that effect. The evidence of the row records the measurement ID, record, drawing revision, station, statistic and number of readings, or of points and the readings taken where some points were read more than once. Unmeasured rows keep their drawing values; `effects.csv` marks each row `measured` or `drawing`. The drawing and as-built cases are ordinary cases and each replays with `exdrag --verify`.

### Bias

Every reading is corrected for its instrument's stated bias before anything else: limits, reduction, pricing by reading and the rebuild. Both ends of the remaining range must keep each corrected reading physical, and a correction may not change the sign of a step. `readings.csv` gives each reading as taken (`raw_value`, the $k_s$ before correction for texture) and corrected (`value`). The remaining range also sets the guard band below. The row evidence names a correction that changes the readings.

### Texture

Each reading is converted to $k_s$ by the [Flack–Schultz](../theory/flow.md#rough-wall) fully rough correlation, then reduced. The rebuilt row carries the reduced $k_s$, and the rough-wall closure applies as for any measured $k_s$.

### Tolerance link

If a plan tolerance covers the effect and dimension, the record must name the same drawing revision and inspection station, or the study stops. Every reading is classified against the limits. Readings outside them are priced and counted, not refused. Where no plan tolerance covers the effect and dimension, the drawing revision and station are recorded in the row evidence but checked against nothing, and the readings have no limits.

### Guard band

A reading also gets a decision that allows for the instrument. Its `true_low` and `true_high` in `readings.csv` are the reading widened by $k$ standard deviations of the instrument's repeatability, then corrected at both ends of the remaining bias: the true values the instrument cannot tell apart, at the stated coverage. Repeatability acts on the reading as taken, so it is widened before correction, and with a factor bias the band is the widest of the four corrected ends. The two add linearly, which is conservative, and with no repeatability the band is the bias range alone. The reading is `conforming` only if that whole range is within the limits, `nonconforming` only if it is wholly outside, and `indeterminate` otherwise; this guard-bands the limits in the manner of ISO 14253-1, with the remaining bias and the repeatability as the uncertainty ([equations](../theory/studies.md#guard-band)). A range ending on a limit counts as within it. `within_limits` keeps the plain classification of the corrected value. `records.csv` counts readings outside, nonconforming and indeterminate, and `summary.csv` totals them. An instrument with neither a bias nor a repeatability has no band, so every reading is decided as it stands. The band covers the instrument only. The scatter of a record's readings is not used: they are different features, so their spread is the article's, not the gauge's. Only repeats of one point measure the gauge. A widened end is not checked for being physical, since nothing is priced there. A reading with no limits gets no decision, and its record's counts are blank. Pricing is unaffected.

### Gap widths

A `width_mm` record is checked and not priced. It needs the plan's `width_mm` limit for its effect, with the same drawing revision and inspection station. Its readings are corrected, classified and guard-banded like any other, and reported in `records.csv` and `readings.csv`, with `priced` false and the limit's nominal as `drawing_value`. The case keeps the drawing: the row is unchanged, evidence included, so an open row keeps its reason in the ledger. `records.csv` and `readings.csv` are the record of the check. `effects.csv` marks the row `drawing`, `aggregation.csv` has no row for it, and `summary.csv` counts only priced records in `measured_effects`, while its reading totals (outside, nonconforming, indeterminate) include gap readings. An [uncertainty study](uncertainty.md) may not sample it, with a `measured` source or with a `gauge` source whose instrument serves only such records.

### Repeats

An export with a `point` column marks repeats: rows with the same id and point are readings of one point. Their mean is one reading, at the place of the first of them, so a point read three times counts once in the reduction, in pricing by reading and in an uncertainty study's resampling. `readings.csv` gives the number averaged into each reading as `repeats`, and `records.csv` gives `readings_taken` beside `readings`. The snapshot keeps each point's readings in `repeat_readings`, written on import and refused in a measurement file. Their spread within points is [pooled](../theory/studies.md#pooled-repeat-spread) over every record of the instrument. It is absolute, in the readings' unit, from the readings as taken. `records.csv` reports it as `computed_sd` and `computed_df` for every instrument with a repeated point. It is used only where the instrument asks for it with `computed_repeatability`, which takes the place of a stated repeatability and needs at least one repeated point; `repeatability_basis` says which one the band used. A stated repeatability governs, and the computed one is reported beside it. With neither, the spread is reported and no repeatability enters the band. The band about a point's mean uses the SD of one reading, not of the mean, which is conservative. $k$ is stated: with few degrees of freedom, $k = 2$ covers less than 95%. Repeats of a texture patch are refused, since rms and skewness do not average into one $k_s$.

### Area weights

Patches spaced unevenly stand for unequal areas, and a plain mean gives each the same say. A record opts in with `reduction: area_weighted_mean`, which weights each reading by its area:

```yaml
  paint:
    reduction: area_weighted_mean
    readings: [{rms_um: 1.6, skewness: 0.10}, {rms_um: 1.9, skewness: 0.25}, {rms_um: 1.4, skewness: -0.05}]
    areas: [4, 1, 2]       # relative: any unit, only the ratios matter
```

The weights apply wherever the record's readings are combined: the rebuild, pricing by reading (the residual compares like with like) and an uncertainty study's resampling, where each area travels with its reading. Equal areas give exactly the mean. `readings.csv` gives each reading's `area`, and `records.csv` gives `effective_readings`, the number of equally weighted readings that would fix the mean as firmly ([equations](../theory/studies.md#area-weights)). When the areas are unrelated to the values, the scatter of a resample scales roughly with it rather than with the number of readings. Areas usually divide a surface into regions, and a resample does not keep each region's share; see the limit on regions under [uncertainty studies](uncertainty.md). Areas belong to points, so the repeats of one point share theirs. Only a mean takes areas: a weighted median or largest value has no use here, and the study stops for areas on any other reduction. Weights describe the surface a reading stands for, not how far it represents it; for that, see the [`representativeness`](uncertainty.md) source.

### Pricing by reading

Force is not linear in a dimension, so the force at the reduced value differs from the mean of the forces priced at each reading. `aggregation.csv` gives both and their difference, `residual_counts` ([equations](../theory/studies.md#pricing-by-reading)), for every record and phase. The as-built total uses the reduced value.

### Refusals

The study stops for a record on an effect that is not a primary addition or has no such dimension, a `width_mm` record without a plan `width_mm` limit or on an effect that is not a primary feature, a signed height of the opposite sign to the drawing, two records on one target, an unknown instrument, an instrument serving records in different units, a texture bias that is not a factor, a bias without its calibration, a repeatability without its gauge study or coverage factor, a texture repeatability that is not relative, a relative SD given as a percentage, a stated and a computed repeatability on one instrument, a computed repeatability with no repeated point or with every repeat identical (its resolution governs; state a repeatability instead), a correction that makes a reading unphysical or changes the sign of a step, a reduced value its method cannot price, or a single reading its method cannot price. Each message names the record and effect. Areas are refused on any reduction but `area_weighted_mean`, and that reduction is refused without one positive area per reading, listed, from an export's `area` column or by export id; with areas for an export given as a list, both by id and in a column, or by ids other than the record's; with an id that gives several readings an area by id; or with repeats of one point given different areas.
