# Validation status

[Docs](../README.md) · [Roadmap](roadmap.md) · [Review record](../guide/review-record.md) · [Changelog](../../CHANGELOG.md)

**Current use.** ExDrag supports preliminary comparisons at stated conditions. The checks below establish software behavior and reproducibility within the models. No independent aircraft-level error bound exists yet. A passing test suite, a verified folder or a strict run answers a different question from aerodynamic validation.

## What is checked

| Area | Evidence | Tests |
|---|---|---|
| Reference arithmetic | Nine independent formulas from the planning kit, and Hoerner's printed wall-plate curve | [`test_original_checks.py`](../../tests/test_original_checks.py) |
| Methods | Native bases, interpolation, sign, multiplicity, pressure thrust, zero speed, missing inputs, transition-footprint union against inclusion–exclusion, wall-body pressure law across the layer edge and its height limit | [`test_engine.py`](../../tests/test_engine.py) |
| Plates, roughness, components, curves | Plate relations, roughness limits, geometry expansion | [`test_v02.py`](../../tests/test_v02.py) |
| Revisions and integrity | Omitted keys, comparison-only coverage, stale result, edited file, archive reuse, changed thickness convention | [`test_lifecycle.py`](../../tests/test_lifecycle.py) |
| Hoerner readings | Pixel calibration, duplicate markers, pressure basis, fixed ratios, bounds, CSV consistency | [`test_hoerner.py`](../../tests/test_hoerner.py) |
| ATR joint case | Operating point, joint changes, missing effects, inconsistent revisions | [`test_atr42.py`](../../tests/test_atr42.py) |
| Saved comparisons | Matching, classification, transfer with a bridge, rejected runs | [`test_comparison.py`](../../tests/test_comparison.py) |
| Inventory plans | Manual expansion, shared quantities, local pressure, count, mismatched conditions, replay | [`test_inventory.py`](../../tests/test_inventory.py), [`test_matrix.py`](../../tests/test_matrix.py) |
| Sensitivity | Fig. 10c arithmetic, unequal and zero steps, ties, isolation, interaction, reconciliation | [`test_sensitivity.py`](../../tests/test_sensitivity.py) |
| Local flow | Analytic profile integrals, wall-state consistency, ambiguous profiles, pressure scaling, replay, extracted lines through to the ledger, rejection notes, fallback, mesh and edge limits, the coarse-mesh variant, force-change reconciliation and its limit | [`test_local_flow.py`](../../tests/test_local_flow.py) |
| Profile reduction | One-seventh profiles in uniform and curved outer flow, adiabatic, unit-recovery and hot walls, the low-Mach limit, separation, ambiguity, resolution, interpolation error | [`test_profiles.py`](../../tests/test_profiles.py) |
| Flight conditions | ISA offset against the gas law, inconsistent freestream, named mismatches for every field and each propeller, angle reference and bounds, one propeller set per plan, undeclared states, ground state, frozen pre-format-change matrix | [`test_conditions.py`](../../tests/test_conditions.py) |
| Uncertainty | Zero-width sources reproduce nominal. A model factor scales only its method's rows. Sampled ring heights follow $h^{4/3}$ row by row, and the mean matches the closed form within three standard errors. Kinds separate on shared draws, and the interaction equals the factor-times-geometry product sample by sample. Draws depend only on seed and source name, and a run under another hash seed is byte-identical. Out-of-scope samples are counted, not averaged. Statements outside the plan are refused. A batch factor on ring height follows $f^{4/3}$ and an offset moves each feature from its own plan value. One lot on two mirror-image walls doubles one side's change, sample by sample, and four times its variance; two lots add with no interaction. Model sources add up to their kind exactly. A kind with one source equals that source's set. Stacked, reserved or out-of-range statements are refused. Listed values: draws follow the written index rule and visit each value equally often within four standard errors; a listed model factor scales its method exactly; a listed airspeed error equals the moved operating point; listed factors obey the factor rules, metrology and batch refuse lists, and a listed study replays. Resampled readings: the nominal equals the as-built study's counts, identical readings give no spread, the draw rule is pinned for numbers and for texture patches, each resampled whole as one $k_s$, a resampled mean spreads as the readings' variance over $n$ within four standard errors, `largest_magnitude` draws never exceed the as-built value and equal it as often as the top reading is drawn, the statements and the measurement file must name each other, and a measured dimension refuses metrology and batch statements. A gauge offset or factor draw moves the as-built value exactly, on numbers and on texture; one instrument moves its records together; doubling the readings halves the resampled variance and leaves the gauge draws unchanged; a resample and a gauge draw on one record compose; idle, uncalibrated and unknown instruments are refused. Replay and tamper, including the measurement snapshot. | [`test_uncertainty.py`](../../tests/test_uncertainty.py) |
| As built | Readings at the drawing reproduce the drawing ledger. Readings at the low limits reproduce the `low` scenario row by row, and −0.181755 cruise counts over 11 rows. Pricing by reading equals the mean of single-reading rebuilds. Texture against the Flack–Schultz formula by hand. A stated offset or factor bias gives the same ledger as readings corrected by hand, and a texture factor scales rms. Malformed instruments, unit mixes and sign-changing corrections are refused. Repeatability widens the raw reading by $k$ SDs before the bias correction, for absolute and relative forms, offset and factor biases, a negative step and texture, and alone makes a band; pricing and the plain classification are unchanged, a texture repeatability must be relative, the gauge study and coverage factor are required, and a relative SD given as a percentage is refused. The guard band decides a reading only when its whole remaining-bias range is inside or outside the limits, for offsets, factors and a known bias, and a range ending on a limit counts as inside. The example's readings taken from exports equal the listed ones and give the same cases and tables; rows are taken in file order, a byte-order mark and Windows line endings read alike, and a changed byte, a missing file, malformed cells and columns, unit and instrument disagreements, missing, shared and unused ids and exports are refused. Mapped headings read an export in its own column order with decoy, repeated and blank unmapped headings; an unmapped unit is not read; missing, repeated and shared mapped headings, unknown roles and mixed kinds are refused, and errors name the file's heading. The micro sign and Greek mu both read as µm. A semicolon report with decimal commas and lines above its headings, with LF or CRLF line ends and an upper-case extension, and a tab-separated `.txt`, read the same readings; a trailer line below the data and a non-UTF-8 line above the headings are refused; with a decimal comma `1.5` and `1.234,5` are refused, a decimal comma beside a comma delimiter is refused, an unknown delimiter or extension is refused, a heading line past the end of the file is refused, and errors count lines in the whole file. A quoted cell running over a line end, the case where an unbalanced quote in an unread column would hide later rows, is refused with its line, as are a NUL character and an over-long cell; a quoted cell with a comma on one line reads. A study replays without its export. A snapshot of listed readings reruns as a measurement file; one taken from exports is refused. A file that is not a mapping, a list of exports, a missing dimension, a non-UTF-8 export and a file name with a folder or drive end as validation errors. Limits flagged, refusals, replay and tamper. | [`test_as_built.py`](../../tests/test_as_built.py) |
| Increment tables | Each phase's own point reproduces its nominal ledger row by row (0.757815, 0.756008, 0.759831 counts). Mach round-trips. Changing mass, flap, attitude, power or cooling changes no increment. $C_L$ by hand. Refused and scope-changing points are blank. A supplied drag area appears in `held_counts` at its constant value. Replay and tamper. | [`test_increments.py`](../../tests/test_increments.py) |
| Package structure | Layer imports, one method per geometry | [`test_layout.py`](../../tests/test_layout.py) |
| Commands | Run, verify, tampered file, bad arguments | [`test_studies_cli.py`](../../tests/test_studies_cli.py) |
| Documentation | Relative links resolve. Figures match a fresh build. | [`test_docs.py`](../../tests/test_docs.py) |

**Reference results.** The lap is 0.107427 counts by hand and by code. The archived sharp-to-rounded joint comparison reproduces −0.269614 counts. Nominal to low cruise on the inventory gives −0.181755 counts over 11 changed rows. The synthetic 0.5-count CFD transfer reconstructs to zero.

## Refactor and format record

Every structural change is proven numerically unchanged against the previous commit by regenerating all studies and reference cases from both trees and diffing the outputs.

| Change | Outputs compared | Result |
|---|---|---|
| Study engines moved into `exdrag.studies` | 1,249 files | Byte-identical. A wheel outside the checkout reproduced them. |
| Shared artifact writer | 1,297 files | Byte-identical |
| Package layers | 1,298 files | 14 differ: study HTML pages, whose headings now come from the plan, and their manifests |
| Typed flight condition (schema 0.2) | 7 bundles, 189 study cases | Every ledger byte-identical. Every study value equal apart from hashes and versions. |
| Attitude, CG, flap and power per propeller | 1,279 files, 206 ledgers | Every ledger byte-identical. Every table cell equal apart from hashes; point columns added, and the old power and rpm equal each propeller's new values. |
| Mesh dependence in drag | 1,279 files, 206 ledgers | Byte-identical. No existing study has a coarse line. |
| Transition footprint union (schema 0.3) | 1,279 files, 206 ledgers | One ledger row differs: the `regional_cruise` strip's method ID and note. Its force and area are byte-identical, and every other cell is equal apart from hashes and versions. |
| Uncertainty study | 1,279 files, 206 ledgers | Byte-identical. No existing study or case changed. |
| As-built study, shared dimension mapping | 1,286 files | Byte-identical. No existing study or case changed. |
| Increment table | 1,332 files | Byte-identical. No existing study or case changed. |
| Uncertainty batches and single-source sets | 1,340 files | 1,334 byte-identical. The 6 uncertainty files differ because the example gained two batches. With the previous statements, every kind, `all` and interaction value and all 1,600 samples are equal; only rows and a `level` column are added. |
| As-built uncertainty | 1,348 files | 1,338 byte-identical and 8 new. The uncertainty statement snapshot gains `"measurements": null`, so it and its manifest differ; every table and page is byte-identical. |
| Instrument bias and gauge uncertainty | 1,348 files | 1,335 byte-identical. Measurement format 2 with zero stated bias: every ledger, `summary.csv`, `effects.csv` and `aggregation.csv` is byte-identical, and every as-built uncertainty table and page too; `records.csv` and `readings.csv` gain columns and name the instrument, and the measurement snapshot, `as_built.json`, the page and the manifests differ. The 7 as-built uncertainty files then differ because the example gained three gauge sources; its resampling rows are unchanged. |
| Listed values | 1,348 files | Byte-identical. Existing statements load as bounded distributions with unchanged snapshots. |
| Guard-banded limits | 1,348 files | 1,342 byte-identical, every ledger included. The 6 as-built files differ: `summary.csv`, `records.csv` and `readings.csv` gain columns and every existing column is identical value for value; `as_built.json`, the page and the manifest follow. |
| Inspection exports | 1,394 files | Against 0.9.0.dev0, 1,341 byte-identical and 46 new: the as-built run from the example's exports. With listed readings, the two measurement snapshots gain only an empty `exports` and null `source` fields, and the manifests follow; `records.csv` gains three empty columns and `as_built.json` the same keys and version 3, with every existing value identical, and the page follows. The run from exports has the same cases and tables as the listed run, and as-built uncertainty from the exports gives identical tables and page. |
| Export column mapping | 1,394 files | 1,389 byte-identical. The 5 files of the as-built run from exports that carry provenance differ: the texture export was re-headed with its ISO 25178 names and is read through `columns`, so its hash, the snapshot, `records.csv`, `as_built.json`, the page and the manifest change. Its cases and tables are still byte-identical to the listed run. |
| Export delimiters | 1,394 files | 1,389 byte-identical. The same 5 provenance files of the as-built run from exports change, because the texture export was rewritten as a semicolon report with decimal commas and two lines above its headings; its cases and tables are still byte-identical to the listed run. |
| Repeatability in the guard band | 1,394 files | With the field alone, `readings.csv` and every ledger and table were byte-identical; `records.csv`, `as_built.json` and the three measurement snapshots gained only empty fields, and the page wording changed. With the example's step-gauge repeatability, 16 files differ from the previous run, all as-built provenance, decision and page files: only the covers' guard-band columns and counts change, and one decision (reading 7, 0.58 mm, conforming to indeterminate). Every case, `effects.csv`, `aggregation.csv` and the as-built uncertainty tables are unchanged, and the run from exports still equals the listed run. |

## Release record

| Version | Platform | Result |
|---|---|---|
| 0.8.0 | Windows 11, Python 3.13.5. Source: Pydantic 2.10.3, PyYAML 6.0.2. Clean wheel install: Pydantic 2.14.4, PyYAML 6.0.5. CI: Linux and Windows, Python 3.10 and 3.13. | 221 tests from source; 220 against the installed wheel (the docs-link test needs the source tree). From the wheel, the four reference cases and the catalog match `sample_outputs/` byte for byte apart from line endings, the lap is 0.107427 counts, and `aircraft_inventory --strict` exits 2 with two open effects. An archived case replays byte for byte. Inventory, sensitivity, flow, uncertainty, as-built uncertainty, as-built and increment studies verify and are byte-identical to the source run, 195 case ledgers. Against 0.8.0.dev0, of 1,348 generated files 701 are identical, 426 differ only in the version string, and 221 manifests differ only in the hashes of those files. A 0.7.0 case folder verifies under 0.8.0; a 0.7.0 inventory study fails replay on the package version, and a 0.7.0 as-built study and measurement file are refused as measurement version 1. Wheel SHA-256 `f41b66ce85c9bf024c5957a5ad2fd175cec4e0f5e8a706b3dacdd21d46104c42`, built from the release commit. |
| 0.7.0 | Windows 11, Python 3.13.5. Source: Pydantic 2.10.3, PyYAML 6.0.2. Clean wheel install: Pydantic 2.14.4, PyYAML 6.0.5. CI: Linux and Windows, Python 3.10 and 3.13. | 205 tests from source; 204 against the installed wheel (the docs-link test needs the source tree). From the wheel, the four reference cases and the catalog match `sample_outputs/` byte for byte apart from line endings, the lap is 0.107427 counts, and `aircraft_inventory --strict` exits 2 with two open effects. An archived case replays byte for byte. Inventory, sensitivity, flow, uncertainty, as-built uncertainty, as-built and increment studies verify and are byte-identical to the source run, 195 case ledgers. Against 0.7.0.dev0, of 1,348 generated files 701 are identical, 426 differ only in the version string, and 221 manifests differ only in the hashes of those files. Wheel SHA-256 `af2dba3809a4ccc32f1e3d8cb2d2bd324e96b709910152f734a9e207f14b9a17`, built from the release commit. |
| 0.6.0 | Windows 11, Python 3.13.5. Source: Pydantic 2.10.3, PyYAML 6.0.2. Clean wheel install: Pydantic 2.14.4, PyYAML 6.0.5. CI: Linux and Windows, Python 3.10 and 3.13. | 180 tests from source; 179 against the installed wheel (the docs-link test needs the source tree). From the wheel, the four reference cases and the catalog match `sample_outputs/` byte for byte apart from line endings, the lap is 0.107427 counts, and `aircraft_inventory --strict` exits 2 with two open effects. An archived case replays byte for byte. Inventory, sensitivity, flow, uncertainty and as-built studies verify and are byte-identical to the source run, 195 case ledgers. Against 0.6.0.dev0, of 1,332 generated files 688 are identical, 424 differ only in the version string, and 220 manifests differ only in the hashes of those files. Wheel SHA-256 `8e0cb15c4a7958087496c31963b198ad9c798f94a7952bceaa7a81e7e323e4b9`, built from the release commit. |
| 0.5.0 | Windows 11, Python 3.13.5. Source: Pydantic 2.10.3, PyYAML 6.0.2. Clean wheel install: Pydantic 2.14.4, PyYAML 6.0.5. CI: Linux and Windows, Python 3.10 and 3.13. | 152 tests from source; 151 against the installed wheel (the docs-link test needs the source tree). From the wheel, the four reference cases and the catalog match `sample_outputs/` byte for byte apart from line endings, and `aircraft_inventory --strict` exits 2 with two open effects. An archived case replays byte for byte. Inventory, sensitivity and flow studies verify, and all 189 study ledgers match the source run. Wheel SHA-256 `8d179612ae39cc1559a4545299e5342c66b8dd43f7bf7fc539dfec456be26c6b`, built from the release commit. |
| 0.4.0 | Linux, Python 3.12, Pydantic 2.13, PyYAML 6.0 | 53 tests from source and wheel. Seven run folders replayed byte for byte. Wheel SHA-256 `e529eb68d23bea1e866b2f1c192076ecd6ca3682633a20fd89a87ce03bfeb77f`. |
| 0.3.0 | Linux, Python 3.12 | 44 tests from source and wheel. Four bundles replayed byte for byte. |

Python 3.10 and 3.11 are supported by declaration and by a syntax review; CI runs the oldest and newest supported versions.

## Findings from the v0.2 review

| Finding | Resolution |
|---|---|
| A changed case could be paired with an earlier result | The writer recomputes before publishing. Input and catalog hashes are in the result. |
| Deleting an unpriced feature removed its warning | Independently reviewed `expected_effects` expose missing rows. `--strict` returns 2. |
| TN 695 treated $\delta_{99}$ and the power-law edge alike | A `delta99` thickness is converted for the one-seventh profile. Unknown names are unresolved. |
| Files written independently could mix revisions | Outputs are staged and verified. The manifest is written last. |
| Sparse catalog readings | Five historical coefficients, plus four opt-in Fig. 10 labels since 0.4. Expand only after source and holdout checks. |
| No propeller wake, pressure-gradient magnification, separation or interaction | Use matched local profiles or a measured installed increment |

## Aerodynamic validation backlog

| Method | Independent check | Report |
|---|---|---|
| Steps and fasteners | Reconstruct TN 695 geometry, pitch, position, lift and transition. Use measured curves in Figs. 12–19. Treat Fig. 23 as a calculation check. | Coefficient, source uncertainty, scope, bias by shape and station |
| Slots and cavities | Verify TM 1299 Figs. 14 and 17 from a legible scan. Match pressure basis and width/δ. Hold out points around the peak. | Error by depth ratio, held-out region, unsupported range |
| Finish | Coated coupons at representative Reynolds number and temperature against clean references | Friction change, metrology filter, $k_s$ uncertainty, texture residuals, onset $k_s^+$ (gradual or critical) |
| Transition | Clean and disturbed fronts at several chord and span stations, matched lift, sweep and turbulence | Location error, area, friction, section-drag residual |
| Cooling | Closed datum, matched operating baseline and two or more flows, under power | Mass closure, recovery, stream and external force, pressure thrust, net change |
| Airplane | Freeze the prediction before data reduction. Keep conditions outside calibration. | Matched-lift residual by condition, thrust and air-data uncertainty, limits on use |

## Evidence for a method or release decision

1. Set the decision, envelope and tolerable error in N or counts before looking at residuals.
2. Record source edition, page, sketch, units, pressure and area bases, embedded losses, Reynolds convention, flow state and distribution rights. Keep raw readings and a second reading where chart quality matters.
3. Freeze calibration and holdout groups by geometry or condition, with no leakage between neighbouring points of one trace.
4. At matched conditions form residuals and their statistics:

   ```math
   r_i = D_{pred,i} - D_{ref,i}, \qquad
   \bar r = \frac1n \sum_i r_i, \qquad
   r_{max} = \max_i \lvert r_i \rvert ,
   ```

   reported with $n$, scatter and reference uncertainty, on a common reference area. Keep absolute error near zero drag.

5. Document outliers, unsupported cases, domain, reviewer and decision. Keep the previous coefficients and rerun affected configurations after a change. Without enough evidence, state the narrower supported use.

Correlated manufacturing offsets, shared calibration bias and coupled cooling loads move several items together. Carry them as scenarios until distributions and covariance are defensible. A drawing-limit stack has no implied fleet percentile.
