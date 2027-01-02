# Release history

## Unreleased

**Gaps over a range of widths, circular blind holes, probe heads and oblique strips, catalog 2027.1.1.** Existing inputs need no change. No existing drag value changed; a `sharp_strip` at 45° up to 90°, refused before, is now priced.

### Added

- [`groove_range`](docs/theory/methods.md#grooves-and-cavities): a blind, flush, rectangular groove across the flow at $e/\delta$ 0.06 to 2.3 and $d/e$ 0.125 to 1.0, with the fields of `groove`. Checked against 12 slots of NACA TM 1299, from the same laboratory; a wider cavity from a separate laboratory disagrees, so the width limit matters. `groove` is unchanged. Input tables take `width_mm` and `depth_mm`.
- [`cavity`](docs/theory/methods.md#grooves-and-cavities): a sharp circular blind hole from `diameter_m` and `depth_m`, with the curves of NACA TM 1299 Fig. 14. Ten points from two separate laboratories measure 0.50 to 1.40 times it. Input tables take `diameter_mm` and `depth_mm`.
- [`axial_body`](docs/theory/methods.md#probe-heads-along-the-flow): a probe head or short boom along the flow, from `diameter_m`, `length_m`, `nose_length_m`, `base_diameter_m` and an optional `clearance_m`. Friction plus base pressure, for bodies 5.7 to 15.6 diameters long. Twelve free-flight bodies measure 0.78 to 0.98 times it. Input tables take all but `length_m` in millimetres.
- [`sharp_strip`](docs/theory/methods.md#sharp-strips-across-the-flow) takes strips oblique to the flow, from 45° to 90° (`edge_to_flow_deg` 45 to 135). `length_m` is the strip's own length. The $\sin^2$ law is checked against a yawed cylinder near a wall, not a sharp strip.
- Documentation: how to enter [fittings](docs/guide/aircraft-inventory.md#fittings), a [pitch rule](docs/theory/methods.md#heads-in-rows) for counting heads in rows singly, and [why flush, countersunk and slotted heads and dimples are not priced](docs/theory/sources.md#fasteners).

## 0.14.0 · Sharp strips and vent pipes

**Sharp strips across the flow, and open vent and drain pipes, catalog 2026.12.9.** Existing inputs need no change, and no drag value of a released method changed. The case schema (0.3) and inventory plan (2) keep their versions.

### Migration from 0.13

- Inputs need no change. Every ledger and CSV table from the example runs is byte-identical to 0.13.0. `catalog.json` gains the `sharp_strip` and `vent_pipe` cards and the catalog version, and the other files change only by the version strings and file hashes.
- 0.13 case folders, comparison folders and uncertainty study folders, with or without measurements, verify under 0.14. Inventory, sensitivity, flow, as-built and increment study folders replay their cases, which carry the package and catalog versions, so verify them with 0.13.0.

### Fixed

- The blank `.xlsx` tables format the text values on the `Aircraft` sheet as text, as other text columns already were. Excel had turned an identifier such as `001` or `1-2` into a number or a date, which import then refused.

### Added

- [`sharp_strip`](docs/theory/methods.md#sharp-strips-across-the-flow): a sharp-edged strip standing on the surface, from `height_m`, `length_m`, `edge_to_flow_deg` and `section`, for $0.075 \le h/\delta \le 1$. Checked against NACA TR 446 for the thin plate only, with an estimated boundary-layer thickness. Lengthwise, oblique and rounded ridges have no method. Input tables take `height_mm`.
- [`vent_pipe`](docs/theory/methods.md#open-pipe-ends-vents-and-drains): an open pipe end with no flow through it, from `diameter_m`, `height_m`, `section`, `end` and `axis_to_flow_deg`. `height_m` runs from the wall to the pipe's axis at the end. Five tested shapes from Hoerner IX Fig. 31, converted from freestream to effective pressure at the tests' $h/\delta$ of 8, with a check from a separate laboratory for the upright round square end only; other shapes and angles are refused. A `vent_pipe` row priced by a development build at catalog 2026.12.8 or earlier is 3.2% lower. Input tables take `diameter_mm` and `height_mm`.
- A test holds `docs/case.schema.json` to the case model.
- How to enter [door and hatch leaks](docs/guide/aircraft-inventory.md#leaks), with an upper bound for unpressurized bays. Documentation only; there is no leak method.

## 0.13.0 · Run report, study charts, strut shape

**A one-page run report, two study charts, and a strut shape for blade antennas, masts and probe stems, catalog 2026.12.5.** Existing inputs need no change, and no existing drag value changed. The case schema (0.3) and inventory plan (2) keep their versions.

### Migration from 0.12

- Inputs need no change. Every ledger and CSV table from the example runs is byte-identical to 0.12.0. `catalog.json` gains the `strut` card and the catalog version, `summary.html` and the uncertainty pages have the new content below, and the other files change only by the version strings and file hashes.
- 0.12 case folders, comparison folders and uncertainty study folders, with or without measurements, verify under 0.13. Inventory, sensitivity, flow, as-built and increment study folders replay their cases, which carry the package and catalog versions, so verify them with 0.12.0.

### Added

- [`strut`](docs/theory/methods.md#generic-shapes-for-fittings): a streamline section on a wall, from `chord_m`, `thickness_m`, `height_m` and `build`. The section drag is multiplied by 1.3 for a `fabricated` blade (the default, from tests of sheet-metal antenna rods) or 1.0 for a `smooth` one, and the wall junction is added. It excludes interference with the parent body. It needs a station with speed and viscosity. Input tables take `chord_mm` and `thickness_mm`.
- [Run report](docs/guide/getting-started.md#read-the-report): `summary.html` splits the subtotal into supplied and screening rows, stacks them in the zone and method charts, and lists open items with their owner and reason.
- Study pages: a coarse-mesh flow study charts the change of each effect, and an uncertainty study charts each source's share of the variance.

### Changed

- Printing `summary.html` now gives one summary page: the first eight open items, and no row tables. `ledger.csv` holds every row.
- Unresolved rows moved from the excluded table of `summary.html` to its open items. Charts there sum the smallest bars past ten.

### Fixed

- `docs/case.schema.json` now lists the `strut` type.

### Documentation

- Study equations moved from the guides to [their own theory page](docs/theory/studies.md).
- Field tables for the flow-study file, with a complete minimal example, and for the baseline bridge file.
- A [filled review record](docs/examples/review-record.md).

## 0.12.0 · Full-aircraft input, fitting shapes, check command

**Workbook input, new geometry types, a check command and catalog 2026.12.4.** Existing inputs need no change, and no existing drag value changed. The case schema (0.3) and inventory plan (2) keep their versions: inputs are only relaxed.

### Migration from 0.11

- Inputs need no change. Every ledger and CSV table from the example runs is byte-identical to 0.11.0; `catalog.json` gains the three new cards and the catalog version, and the other files change only by the version strings and file hashes.
- 0.11 case folders, comparison folders and uncertainty study folders, with or without measurements, verify under 0.12. Inventory, sensitivity, flow, as-built and increment study folders replay their cases, which carry the package and catalog versions, so verify them with 0.11.0.

### Added

- [Full-aircraft input](docs/guide/aircraft-inventory.md): `exdrag-study template` writes blank tables and `exdrag-study import` turns an Excel workbook or a folder of CSV files into `plan.yaml`, refusing any cell it cannot read by sheet, row and column. Workbooks need the new `excel` extra (`openpyxl`); CSV folders need nothing more.

- `python -m exdrag --check case.yaml` and `exdrag-study check plan.yaml` list every input error by feature, write nothing, and exit 1 when there are errors.

- [Generic shapes for fittings](docs/theory/methods.md#generic-shapes-for-fittings): `rod` for whip antennas, `dome` for beacons and dome lights, and `blister` for faired lights. Each is plane-wall drag from published tests and excludes interference with the parent body. `rod` and `dome` need a station with speed and viscosity.

### Changed

- Case and plan input errors are one plain line each, named by feature. `--check` and `check` list every broken rule together.
- `owner` may be left out on an `add` row, where it is `exdrag`.
- An inventory plan may have no `tolerances`, and then no `scenarios`, for a nominal-only run. Sensitivity and flow studies still need a priced tolerance.
- The delimited-text reader of inspection exports moved from the as-built study to `exdrag.tables`, for other inputs to use. No behaviour or output changed.

## 0.11.0 · Charts, comparison page, result figures, roadmap

**Format change, saved comparisons only.** `--compare` also writes `comparison.html`, so a comparison folder now holds four files. Case schema, plan, measurement, uncertainty, as-built and catalog versions are unchanged, and no drag value changed: every ledger, CSV table and JSON result is byte-identical to 0.10.0 apart from the version string.

### Migration from 0.10

- Inputs need no change. 0.10 case folders and uncertainty study folders, with or without measurements, verify under 0.11. Inventory, sensitivity, flow, as-built and increment study folders replay their cases, which carry the package version, so verify them with 0.10.0.
- A 0.10 comparison folder fails `--verify` ("Unexpected or incomplete comparison manifest"). Run `--compare` again on the same two case folders; `comparison.json` and `effects.csv` come out byte-identical.

### Added

- [Charts in the run report](docs/guide/cases.md#outputs-and-replay). `summary.html` gains coverage tiles (priced, held elsewhere, unresolved, missing) and drag by zone and by method.
- Charts in every study page: inventory subtotals by phase and scenario, a sensitivity tornado in place of the bars, flow variants, an uncertainty histogram with P5 and P95, drawing against as built, and increment counts against speed per altitude.
- A [comparison page](docs/guide/program-workflow.md): `comparison.html` gives the totals, the blockers and a waterfall of the priced changes.
- `exdrag.svg`, the plain SVG chart module these pages and the documentation figures share. Charts are inline and deterministic, so pages stay byte-reproducible.
- Result figures on the example pages: drag by zone (inventory), the three joint profiles, nominal drag under each flow assumption, the measured rows drawing against as built, and the cruise increment against Mach. The program workflow shows lap drag against step height. The methods page gains a sketch of the immersed shapes with their dimensions and sign convention, the wall-body pressure law, and the union of transition-strip footprints. Each is built by `examples/figures.py` from the package and checked by the docs test.

### Documentation

- Corrected release numbers, wording and one-name-per-term across the guides; a [glossary](docs/glossary.md).
- The studies guide is split into [studies](docs/guide/studies.md), [uncertainty](docs/guide/uncertainty.md), [as-built](docs/guide/as-built.md) and [inspection exports](docs/guide/inspection-exports.md); the release record has its own page; Mermaid diagrams and reading paths added.
- The [roadmap](docs/development/roadmap.md) states the measure of a complete buildup, counts the 39 checklist rows by family, and orders four method groups, each starting with a source search. Every row links to its issue.

## 0.10.0 · Repeats, surface representativeness, area weights, gap widths, export trailers

**Format change, as-built results only.** The case schema (0.3), inventory plan, measurement files (version 2), uncertainty statements (version 1) and catalog keep their versions, and no drag value changed. Plans may give `width_mm` limits, measurement files take new optional fields and uncertainty statements a new source kind; none of these changes the meaning of an existing file, apart from the two notes below. As-built results are version 4. The reference bundles were regenerated for the version string only.

### Migration from 0.9

- Cases, plans, measurement files, uncertainty statements and flow inputs need no change, with these exceptions. An export with a `point` column is now read by it: where one id has two rows with the same point they are averaged into one reading, and a blank point on a row a record takes, or a repeated point in a texture export, stops the study. If the column does not mark repeats, give the export `columns` that leave `point` out; the file and its hash stay as they are. An uncertainty source named `representativeness` must be renamed.
- 0.9 case folders and uncertainty study folders, with or without measurements, verify under 0.10.0. Inventory, sensitivity, flow, as-built and increment study folders replay their cases, which carry the package version, so verify them with 0.9.0. Rerun under 0.10.0, the 0.9.0 example inputs give identical ledgers and tables apart from the version; the as-built tables gain only columns.

### Added

- [Gap widths](docs/guide/studies.md#as-built-studies), checked and not priced. A plan tolerance may give a `width_mm` limit on any primary effect, including an unmodeled one, and an as-built record may measure it. The readings are corrected, classified and guard-banded like any other, but the case keeps the drawing value, because no gap method takes a measured width. The limit is never applied to the geometry, varied by the sensitivity ranking or selected by a scenario, and an uncertainty study may not sample the record. The example checks a stowed flap hinge gap: of five readings, one is nonconforming and one indeterminate. No drag value changed.

- [Repeatability from repeats](docs/guide/studies.md#as-built-studies). An export's `point` column marks repeat readings: rows with the same id and point are averaged into one reading, so a point read several times counts once. Their spread within points, pooled over an instrument's records, is reported with its degrees of freedom, and an instrument with `computed_repeatability: {coverage_factor}` uses it in the guard band in place of a stated repeatability. In the example's export, four flap-gap points are read again; their means are the listed readings, and the gap gauge's computed SD of 0.0352 mm (5 df, $k$ = 2) widens their band without changing a decision. No drag value changed.

- [Representativeness sources](docs/guide/studies.md#uncertainty-studies) in uncertainty studies. A `representativeness` source states how far an as-built record's value may sit from the surface its readings stand for, as a bounded offset or factor applied after any resample and gauge draw. The readings' own scatter cannot show this, and it does not shrink as readings are added. The example adds ±15% on the paint's $k_s$, since its six patches lie on the outer upper surface only: an SD of 0.007808 cruise counts, which raises the SD of all sources from 0.011292 to 0.013936. Every existing set is unchanged, and so is every drag value.

- [Area weights](docs/guide/studies.md#as-built-studies) for as-built readings. A record that states `reduction: area_weighted_mean` weights each reading by the relative area it stands for, listed as `areas`, read from an export's `area` column or given by export id. The same weights apply to the rebuild, to pricing by reading and to an uncertainty study's resampling. `records.csv` gives `effective_readings` and `readings.csv` each reading's `area`. Opt-in: an `area` column alone changes nothing, and equal areas give exactly the mean. The example is unweighted and unchanged.

- Export `last_line`: the last line of data, counted in the whole file. A trailer below it, such as an end-of-report line or a signature, is not read. The study stops if a line below the cut has an id a record takes, so a wrong number cannot drop a row silently. Without it, a trailer is still refused.

### Changed

- `representativeness` is a new source kind, so it is reserved and can no longer name a source.
- **An export's `point` column is now read.** It was ignored before. A 0.9 export with a `point` column in which one id has two rows with the same point now averages them into one reading, which can change a reduced value. Check such exports. If its rows are not repeats, give the export `columns` that leave `point` out: only mapped headings are read, and the file and its hash stay as they are.
- As-built results are version 4: `records.csv` gains `priced`, and `summary.csv` counts only priced records in `measured_effects`; its reading totals include gap readings. `records.csv` also gains `readings_taken`, `effective_readings`, `repeatability_basis`, `computed_sd` and `computed_df`, and `readings.csv` gains `repeats` and `area`. Measurement files stay version 2; records and instruments gain optional fields.

## 0.9.0 · Inspection exports, repeatability in the guard band, CFD edge stability

**Format change, as-built results and flow stations only.** The case schema (0.3), inventory plan, measurement files (version 2), uncertainty statements and catalog are unchanged, and no drag value changed. As-built results are version 3, and the flow study's `stations.csv` gains `edge_shift`. The reference bundles were regenerated for the version string only.

### Migration from 0.8

- Cases, plans, measurement files, uncertainty statements and flow inputs need no change. An extracted line that sets `max_edge_disagreement` is priced as before; consider adding `max_edge_shift`.
- 0.8 case folders and uncertainty study folders, with or without measurements, verify under 0.9.0. Inventory, sensitivity, flow, as-built and increment study folders replay their cases, which carry the package version, so verify them with 0.8.0. Reruns carry the new package version; their ledgers and tables are unchanged.

### Added

- [Inspection exports](docs/guide/studies.md#inspection-exports). A measurement file can take a record's readings from a CSV export, by the ids it lists, instead of listing them. The export is pinned by the SHA-256 of its bytes, and the study stops if they differ. Cells are read strictly, each row on one line so that an unbalanced quote cannot hide rows, and units and instruments, where the export gives them, are checked against the record. The snapshot keeps the readings and the export's identity, so replay needs no CSV. The example's readings, taken from two synthetic exports, give identical cases and tables.
- [Export column mapping](docs/guide/studies.md#inspection-exports). An export in another layout is read as it is, keeping its hash: `columns` names the heading for each role, and only mapped headings are read. The example's texture export now uses the ISO 25178 names `Sq` and `Ssk`.
- Export [delimiters, decimal commas and heading line](docs/guide/studies.md#inspection-exports). An export states `delimiter` (comma, semicolon or tab), `decimal` (point, or comma with a semicolon or tab delimiter) and `heading_line`, and may be named `.tsv` or `.txt`. The example's texture export is now a semicolon report with decimal commas and two lines above its headings.
- Export `encoding`: `utf-8` (default), `utf-16` with a byte-order mark, `windows-1252` or `iso-8859-1`, so an export saved by a spreadsheet or a Windows tool is read as it is and keeps its hash.

- [Repeatability in the guard band](docs/guide/studies.md#as-built-studies). An instrument may state its repeatability from a gauge study, as an absolute or relative standard deviation with a required coverage factor. Each reading is widened by it before the bias correction, so decisions allow for gauge noise as well as calibration. With no repeatability stated every decision is unchanged. In the example the step gauge's SD of 0.004 mm at $k$ = 2 makes a second cover reading indeterminate. No drag value changed.

- [Edge stability](docs/theory/flow.md#quality-checks) for extracted CFD lines: `max_edge_shift` rejects a line whose $\delta_{99}$ changes by more than the limit when the line is cut to 75 % of its height, whose cut line is rejected, or that is too short to cut (top below $`1.6\,\delta_{99}`$). `stations.csv` reports the shift in `edge_shift`. On [synthetic lines](docs/theory/flow.md#quality-checks) the cut leaves $\delta_{99}$ unchanged in uniform or curved outer flow and moves it by 49 % on a line whose total pressure still rises at its end.

### Changed

- `max_edge_disagreement` is optional: an extracted line needs it, `max_edge_shift` or both. Edge disagreement grows with line length through a pressure gradient (1.60 to 5.32 on a synthetic line whose $\delta_{99}$ is exact) and is zero on a line whose edge is wrong, so it rejects good lines and passes bad ones. Lines that set it are priced as before. `stations.csv` gains the `edge_shift` column, empty unless `max_edge_shift` is set.
- As-built results are version 3: `records.csv` gains `export`, `export_file` and `export_sha256`, empty for listed readings, and the instrument's `repeatability_form`, `repeatability_sd`, `coverage_factor` and `gauge_study`; the page names them. The measurement snapshot gains `exports`, each record's `source`, and each instrument's `gauge_study` and `repeatability`. Measurement files need no change, and with listed readings every other value is unchanged.

## 0.8.0 · Instrument bias, gauge uncertainty, listed values, guard-banded limits

**Format change, measurements and studies only.** The case schema (0.3), inventory plan and catalog are unchanged, and no drag value changed. Measurement files and as-built results are version 2. Uncertainty statements stay at version 1 and gain the `gauge` kind and the `empirical` shape. The reference bundles were regenerated for the version string only.

### Migration from 0.7

- Cases and plans need no change.
- In each measurement file, set `version: "2"`, add `instruments: {<name>: {description: <the old instrument text>}}`, and set each record's `instrument` to that name. Add a `bias` and `calibration` where a calibration exists.
- `gauge` is now a source kind: rename any uncertainty source called `gauge`. Statements need no other change.
- 0.7 case folders still verify under 0.8.0. Study folders replay their cases, which carry the package version, so verify 0.7 study folders with 0.7.0; an as-built folder also fails on its version 1 measurement snapshot. Reruns carry the new package version.

### Added

- [Listed values](docs/guide/studies.md#uncertainty-studies) as an uncertainty distribution: `{shape: empirical, values: [...]}`, each value equally likely, for operating-point and model sources such as air-data errors or method test-to-prediction ratios. No existing output changed.
- [Instrument bias](docs/guide/studies.md#as-built-studies). A measurement file names its instruments, and an instrument may state a calibrated bias, as an offset or a factor, with the half-width left after correction. Every reading is corrected before limits, reduction and pricing. `readings.csv` gives each reading as taken and corrected.
- [Gauge uncertainty](docs/guide/studies.md#uncertainty-studies). A `gauge` source draws an instrument's remaining bias once per sample for every reading taken with it, beside the `measured` resampling. In the [example](docs/examples/atr42-as-built.md#how-firmly-the-readings-fix-it) the step gauge's ±0.02 mm is three quarters of the covers' reading scatter.
- [Guard-banded limits](docs/guide/studies.md#as-built-studies). Each as-built reading is also decided against its limits across the true values its instrument's remaining bias allows: `conforming`, `nonconforming` or `indeterminate`. In the example one of the two cover readings outside the tolerance is indeterminate. No drag value changed.

### Changed

- Measurement files are version 2. Each record's `instrument` names an entry of the new `instruments` table instead of describing it. As-built results are version 2: `records.csv` gains the instrument's bias and calibration, and `nonconforming` and `indeterminate` counts; `readings.csv` gains `raw_value`, `true_low`, `true_high` and `conformance`; `summary.csv` gains `readings_nonconforming` and `readings_indeterminate`. With no bias stated, every value and every ledger is unchanged.

## 0.7.0 · Increment tables, uncertainty batches, as-built uncertainty

**Format change, studies only.** The case schema (0.3), inventory plan and catalog are unchanged, and no drag value changed. Uncertainty results are version 2. The reference bundles were regenerated for the version string only.

### Migration from 0.6

- Cases, plans and measurement files need no change.
- In uncertainty statements, rename any source called after a kind, `all`, `interaction` or `level`.
- Readers of uncertainty `summary.csv` and `samples.csv` should select rows by the new `level` column; `interaction` appears once per level.
- 0.6 case folders still verify under 0.7.0. Study folders replay their cases, which carry the package version, so verify 0.6 study folders with 0.6.0; an uncertainty folder also fails on the version 2 results. Reruns carry the new package version.

### Added

- [Increment tables](docs/guide/studies.md#increment-tables) (`exdrag-study increments plan.yaml grid.yaml`). The nominal scenario is evaluated over a grid of altitude, true airspeed or Mach, and ISA offset for each phase, and written as a format-neutral table with flight state, $C_L$, $\Delta C_D$, counts, coverage and the package and catalog identity. Points the model refuses, or whose priced effects differ from the phase's own condition, are left blank. Inputs held at one condition are named and their counts given. See the [example](docs/examples/atr42-increments.md). No existing output changed.
- Uncertainty [batches and single-source sets](docs/guide/studies.md#uncertainty-studies). A `batch` statement moves several features from their own plan values with one draw, as an offset or a factor, for a shared tool setting or paint lot. Every source is also sampled alone, and an interaction row per level compares the joint result with the sum of the sources' own changes. The [example](docs/examples/atr42-uncertainty.md) gains a rivet-tool and a paint-lot batch.
- [As-built uncertainty](docs/guide/studies.md#uncertainty-studies) (`exdrag-study uncertainty plan.yaml spec.yaml --measurements readings.yaml`). With a measurement file the nominal is the article as built, and a `measured` source resamples one record's readings with replacement and reduces them by the record's statistic, so the spread shows how firmly the readings fix the as-built drag. The measurements are snapshotted for replay. See the [example](docs/examples/atr42-as-built.md#how-firmly-the-readings-fix-it): six synthetic paint patches leave an SD of 0.011 counts on a +0.0145 change. No existing table or page changed.

### Changed

- Uncertainty results are version 2: `summary.csv` and `samples.csv` gain a `level` column (`kind`, `source`, `all`), and each level has its own `interaction` row. The statement file stays at version 1; source names may no longer be a kind, `all`, `interaction` or `level`. The statement snapshot gains a `measurements` field, null unless measurements are sampled. For the previous example statements every kind, `all` and interaction value and every sample is unchanged.

## 0.6.0 · As-built and uncertainty studies, wall bodies, transition footprints

**Format change.** Case schema 0.3. Earlier cases and saved runs are not read. The inventory plan version is unchanged. The seven reference bundles and `sample_outputs/atr42_matrix/matrix.csv` were regenerated for the new schema. No drag value changed: the only ledger difference is the method ID and note of the `regional_cruise` strip, whose force and area are byte-identical.

### Migration from 0.5

- Set `schema_version: "0.3"`.
- In each `transition_strip`, replace `trips_xc: [a, b]` with `trips: [{xc: a, span: [0.0, 1.0]}, {xc: b, span: [0.0, 1.0]}]`. Full-width trips give the 0.5 result.
- Verify 0.5 run folders with 0.5.0 before upgrading. Reruns under 0.6.0 carry new package and input identities.

### Added

- [Transition footprint union](docs/theory/methods.md#surfaces-and-transition) (`transition_strip_v2`). Each trip disturbs a span band of its strip. The lost laminar area is the exact union of the footprints, so overlapping trips count once. ExDrag applies no wedge spreading angle; the band is supplied.
- [Wall body](docs/theory/methods.md#bodies-on-walls) (`hoerner_wall_body_v1`): a compact body on a plane wall at Hoerner's effective pressure, Ch. V Eq. 9 inside the layer and Ch. VIII Eq. 1 above it, up to $h/\delta = 4.4$ where the plate data end. `shape: square_plate` uses the printed Fig. 7 coefficient 1.16 on $h^2$ for $h/\delta$ 0.14 to 4.4; `shape: supplied` takes a frontal area, a free-flow coefficient and its source. Plane-wall drag only: interference with the parent body is excluded. Catalog 2026.12.3 adds the square-plate card. No existing case uses it, so no drag value changed.
- [Uncertainty studies](docs/guide/studies.md#uncertainty-studies) (`exdrag-study uncertainty plan.yaml spec.yaml`). Bounded metrology, operating-point and model statements, each with a source, are sampled with one seeded stream per source. Each kind is sampled alone and then all together on the same draws; the interaction is the joint result against the additive prediction, sample by sample. Samples that change coverage are counted and left out. An optional standard-error limit stops publication. See the [example](docs/examples/atr42-uncertainty.md); its distributions are synthetic. No existing output changed.
- [As-built studies](docs/guide/studies.md#as-built-studies) (`exdrag-study as-built plan.yaml measurements.yaml`). Raw readings of one dimension per effect, with drawing revision, inspection station and instrument, are reduced by a stated statistic and replace the drawing value. Texture readings convert to $k_s$ by Flack–Schultz. Readings are checked against the plan's tolerance and its drawing revision, and each reading is also priced alone. See the [example](docs/examples/atr42-as-built.md); its readings are synthetic. No existing output changed.
- The flow-study page shows each tolerance range and rank under the [critical-onset](docs/theory/flow.md#rough-wall) comparison, beside the priced ranking, and names the groups whose rank depends on the regime and the phases with no alternative. Presentation only: `rankings.csv` already held these values.

### Fixed

- The [local-flow example](docs/examples/atr42-local-flow.md) said every group keeps its rank in every phase and variant. In powered climb the cowl joints pass the doors for fourth place.

## 0.5.0 · Program studies, flight conditions and CFD profiles

**Format change.** Case schema 0.2 and inventory plan version 2. Earlier cases, plans and saved runs are not read. Reference bundles were regenerated. No drag value changed: every pre-existing ledger cell is identical apart from rough-wall notes, and ledgers gain only trailing comparison columns.

### Migration from 0.4

- Set `schema_version: "0.2"`.
- Replace the free-text `study.operating_point` with the typed [operating point](docs/guide/cases.md#operating-point). `source`, `altitude_ft` and `ktas` are required. A case `q_inf_Pa` or `V_inf_m_s` must agree with it to 0.01%.
- A case without a `study` record needs only the version change.
- Verify 0.4 run folders with 0.4.0 before upgrading. Reruns under 0.5.0 carry new package and input identities.

### Added

- [Extracted CFD profiles](docs/theory/flow.md#extracted-cfd-profiles) in flow studies (`kind: extracted`): solver-unit lines with mandatory scales, an edge from the reconstructed inviscid velocity (Griffin, Fu and Moin 2021) checked against the outer-velocity edge, density-weighted thicknesses, interpolation error, an optional coarse-mesh check, and a named plate fallback. Rejected lines leave their reason in every affected ledger note.
- [Operating point](docs/guide/cases.md#operating-point) fields for angle of attack, sideslip and their datum, CG, flap setting, and power and rpm for each propeller. A mismatch is named per field and per propeller.
- [Standard CFD output](docs/guide/cfd-output.md): a provisional FUN3D export for bare-airframe cases. Documentation only.
- Mesh dependence in drag: when an extracted line has a `coarse` mesh, the flow study adds a `coarse` variant and reports the change in counts per effect and phase (`meshes.csv`, `mesh_totals.csv`), with an optional `max_mesh_force_change_counts` that stops publication. A line that fails on either mesh is rejected on both. Studies without a coarse line are unchanged.
- `Station.unresolved_reason`, omitted when empty, so existing hashes are unchanged.
- Typed [flight condition](docs/guide/cases.md#operating-point) for cases and plans: altitude, airspeed, ISA offset, mass, lift, trim, propeller state and cooling schedule. A freestream that disagrees with it is rejected. Comparisons name each differing field and ignore `source`. Reports list undeclared fields. Zero airspeed is a ground state.
- [Inventory plans](docs/guide/studies.md) with assemblies, phases, deterministic tolerances and scenarios, compiled to ordinary cases with matched effect deltas and batch replay. See the [ATR-scale example](docs/examples/atr42-inventory.md).
- [Manufacturing sensitivity rankings](docs/guide/studies.md#sensitivity-ranking) with signed slopes and combined-scenario reconciliation.
- [Local-flow studies](docs/examples/atr42-local-flow.md) with prescribed phase-specific edge speeds, supplied velocity profiles and smooth-wall shear, under three flow assumptions.
- [Saved-run comparisons](docs/guide/program-workflow.md#compare-saved-runs) by physical effect, with change classes, a baseline bridge and verifiable exports.
- `exdrag-study` command for inventory, sensitivity and flow studies.
- [Critical-onset comparison](docs/theory/flow.md#rough-wall) for rough walls, beside the priced gradual-onset result. Below smooth-wall $k_s^+ = 5$ the finish penalty is zero; above, the alternative is null. New ledger columns `critical_onset_force_N` and `critical_onset_counts`, report field `critical_onset_subtotal`, inventory `matrix.csv` columns and sensitivity [ranking columns](docs/guide/studies.md#sensitivity-ranking). No priced value changed. In the [ATR-scale example](docs/examples/atr42-inventory.md#onset-regime) the cowl finish drops from first to last under the comparison.
- Documentation restructured into guide, theory, examples and development sections, with equations, generated figures (`python -m examples.figures`) and Mermaid diagrams. `tests/test_docs.py` checks links and figure freshness. CI on Linux and Windows.

### Changed

- `power_per_prop_W` and `prop_rpm` became `propellers`, one entry per position, so asymmetric power can be declared. Every point in a plan names the same propellers. Study `matrix.csv` gains a column per propeller and per new field. No ledger changed.
- `operating_point_digest` ignores the `source` note, like matching. The cruise profile hash in `cases/atr42_flow.yaml` changed; no ledger changed.
- Every ledger gains two trailing comparison columns, and rough-wall notes state the onset regime. Reference bundles were regenerated. Every pre-existing ledger cell other than rough-wall notes, every subtotal and every study table value is unchanged.
- Flow-study `stations.csv` gains edge method, edge disagreement, interpolation error, mesh ID, mesh difference and rejection columns.
- Package arranged in [enforced layers](docs/development/architecture.md). Study code moved into `exdrag.studies`; `exdrag.study` still works. `exdrag.inventory`, `exdrag.local_flow` and `exdrag.sensitivity` became `exdrag.studies.plan`, `.local_flow` and `.ranking`.
- One matched-condition rule in `exdrag.matching`, one CSV and manifest writer in `exdrag.artifacts`, one registry of local methods in `exdrag.methods.LOCAL`.
- Study pages take their heading from the plan. The library contains no aircraft names.

## 0.4.0 · Hoerner register and ATR 42-600

- Added manual readings of 17 figures in chapter V, a CSV export, original numerical plots and two bounded reference lookups. The catalog revision is 2026.12.2.
- Added `sheet_joint` with individually identified figures. Earlier cases keep their prior numerical path. The input schema stays at 0.1 with a new geometry discriminator. Older releases cannot load the new example. Reruns change package and catalog identities.
- Added a public-datum ATR case with assumed details, fixed-flow comparisons and explicit missing effects. See [case notes](docs/examples/atr42-joints.md).


## 0.3.0 · Program traceability review

- Added optional `study` context and expected effects. Missing expected keys appear in `missing_effects`, the CLI and HTML. The strict exit condition covers these gaps. Existing inputs may omit the record.
- Added per-run software and catalog versions and deterministic checksums. The writer checks the result against the current input. The output includes a catalog snapshot and a manifest. Added `--archive`, `--verify` and `--version`.
- Corrected the TN 695 interpretation of measured `delta99`. With the same height and thickness value, a case inside the domain now uses $0.99^2$ times the previous top pressure, a 1.99% reduction. At the immersion boundary, the conversion can also change eligibility. Other recognized full-edge inputs retain their interpretation.
- Restricted thickness-dependent methods to `delta99`, `historical_power_law_edge` and `one_seventh_power_edge`. Check legacy free-text labels against the originating flow data. Unsupported labels remain visible as unresolved.
- Reworked the README and added the program workflow, input and methods references, review template, validation status, contributor guidance, CLAUDE.md and roadmap. Added an expected inventory to the synthetic assembly example.

### Migrating a previous run

1. Preserve the old wheel, dependency versions and archived inputs. The package release is 0.3.0. The input still uses `schema_version: "0.1"`. The older reader may reject the new optional study block.
2. Reproduce the prior result in its original environment. For pre-0.3 runs retain the original report and snapshot together. The new verification command expects a manifest.
3. Review the units and thickness labels before rerunning. Assign an independent survey scope and record the applicable geometry, flow and configuration. Recompute any historical TN 695 result based on delta99 and inspect changes to unresolved rows.
4. Write to a new output path. Compare signed effects, coverage and model-owner transfers. Update JSON consumers to tolerate additive fields and inspect `missing_effects` as well as `unresolved`. Keep the prior handoff available.

## 0.2.0 · Inventory and local flow

Added component records, analytic plate estimates, roughness screening, a circular cavity curve adapter and an empirical source catalog. The catalog distinguishes active historical coefficients and approximate comparison readings.

## 0.1.0 · Initial calculation library

Introduced typed cases, a force ledger, joint and groove screening, installed drag areas, transition strips, cooling streams, one-at-a-time sweeps and output reports.
