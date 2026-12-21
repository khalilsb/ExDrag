# Uncertainty studies

[Docs](../README.md) · [Studies](studies.md) · [Uncertainty](uncertainty.md) · [As built](as-built.md) · [Inspection exports](inspection-exports.md)

An uncertainty study samples stated distributions through the plan's nominal scenario and reports the spread in counts by source kind and by single source. See [`atr42_uncertainty.yaml`](../../cases/atr42_uncertainty.yaml) and the [worked example](../examples/atr42-uncertainty.md). With `--measurements`, it samples an [as-built](as-built.md) article instead: see [`atr42_as_built_uncertainty.yaml`](../../cases/atr42_as_built_uncertainty.yaml) and [how firmly the readings fix it](../examples/atr42-as-built.md#how-firmly-the-readings-fix-it).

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

Each `distribution` is `{shape: uniform, low, high}`, `{shape: triangular, low, mode, high}` or `{shape: empirical, values: [...]}`. Only bounded shapes are accepted, so no draw leaves its range. An empirical distribution lists values observed or derived elsewhere, such as air-data errors from a calibration or test-to-prediction ratios from a method validation. It takes at least two values, each equally likely, so a repeated value is drawn as often as it is listed; a draw picks one, and every range rule applies to the smallest and largest. Only `operating_point` and `model` sources take one: listed dimensions would be readings, which belong in a [measurement file](as-built.md), and `metrology`, `batch` and `representativeness` take bounded shapes only. A list carries its values' own scatter, no more: a short list understates the tails, and the 5% and 95% points of a set come from a few distinct values. A list of ratios rarely averages 1, nor a list of errors 0, so its mean shift is the bias the list records, not sampling noise. The statement's `source` names where the values come from. Nothing has a default: an undeclared quantity stays at its plan value. Plan tolerance limits carry no probability and are not sampled; use the [sensitivity ranking](studies.md#sensitivity-ranking) for them. Metrology here means the uncertainty of a stated dimension; part-to-part scatter shared by a batch is a `batch`. A feature's dimension takes at most one metrology or batch statement; they are never stacked. A batch moves whole rows, so scatter between the items of one row, such as 200 heads in `wing_L.fasteners`, is not represented; independent batches need one statement each.

### As built

Given a measurement file, the nominal of every phase is the article as built: each record's reduced value replaces the drawing value, exactly as in the [as-built study](as-built.md), with the same linkage checks. Records with no `measured` or `gauge` source stay at their reduced value, and `width_mm` records leave the drawing value. A `metrology` or `batch` statement may not act on a dimension the file measures. The measurement file is saved as `measurements.snapshot.json`, so the study replays without it. A measured spread mixes gauge repeatability with part scatter; the remaining gauge bias is a `gauge` source. Resampling treats the readings as a random sample of the surface. Readings taken where access allows may all miss a region that differs, which their scatter cannot show; state that as a `representativeness` source. No source splits a surface into regions: one reading per region, resampled across regions, counts real differences between regions as sampling noise.

### Draws

```mermaid
flowchart LR
    S["Sources<br/>one seeded stream each"] --> K["One set per kind"]
    S --> O["One set per source"]
    S --> A["Set all<br/>every source, same draws"]
    K & O & A --> E["Evaluate each sample<br/>as an ordinary case"]
    E --> T["Mean, SD, percentiles<br/>and convergence per set"]
    A --> X["Interaction<br/>all minus the sum of the parts"]
```

Each source has its own random stream, seeded from SHA-256 of `"<seed>:<name>"`. Adding, removing or reordering another source leaves its draws unchanged, and so does the Python hash seed.

### Separation

For each phase the study evaluates one set per kind present, with only that kind's sources drawn and the rest at nominal, one set per source alone, then the set `all`, with every source on the same draws. Sample $i$ of each set therefore uses the same values. A set that draws the same sources as an earlier one, such as a kind with one source, reuses its samples. The column `level` is `kind`, `source` or `all`. Each level has an `interaction` row comparing the joint counts $C_{\mathrm{all},i}$ with the additive prediction from the nominal $C_0$ and each kind's, or each source's, own change:

```math
A_i = C_0 + \sum_k \left( C_{k,i} - C_0 \right), \qquad
\sigma^2_{\mathrm{int}} = \operatorname{var}(C_{\mathrm{all}}) - \operatorname{var}(A), \qquad
\Delta_{\mathrm{int}} = \overline{C_{\mathrm{all}}} - \overline{A} .
```

Using $\operatorname{var}(A)$ rather than $\sum_k \sigma^2_k$ cancels the chance covariance between independent kinds, which at a few hundred samples can be as large as the interaction. What remains is non-additive, such as a model factor on a row whose geometry is also drawn. The source interaction also holds what sources of one kind do together, such as two batches on one row's two dimensions. It can still be negative when it is small. It is left blank if any set in the phase has an out-of-scope sample.

### Coverage

A sample whose priced rows or missing effects differ from nominal, for example a draw that takes a feature outside its method's domain, is counted in `out_of_scope` and left out of every statistic. Check it is zero before using a set.

### Statistics

For the in-scope samples of each set, in counts: mean, shift from nominal, standard deviation, variance, standard error of the mean $`s/\sqrt{n}`$, and `split_half` (mean of the second half minus the first). A converged set has `split_half` within about twice the standard error; a larger value calls for more samples. The 5% and 95% points are given only for 200 or more samples, so that each tail holds at least ten draws; the median always. Mean and spread of force in newtons are given beside the counts, because an operating-point draw also changes $q_\infty$.
