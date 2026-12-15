# Critical review and validation status

[README](../README.md) · [Roadmap](../ROADMAP.md) · [Review template](REVIEW_RECORD.md)

**Current use** — v0.4.0 supports preliminary comparisons at stated conditions. The numerical checks establish software behavior. Independent aircraft-level error bounds remain open. A successful test suite, file verification or strict run addresses a different question from aerodynamic validation.

## Findings from the v0.2 review

| Finding and consequence | Resolution or remaining work |
|---|---|
| A changed case could be paired with an earlier result. A 0.3 mm lap snapshot replayed at 0.044063 counts beside a 0.107427-count result from a 0.6 mm lap. | The writer validates a fresh calculation against the supplied result before publishing. Input and catalog hashes are part of the result. |
| Deleting an unpriced feature removed its warning. A comparison could appear complete after dropping an effect. | Optional independently reviewed expected-effect keys expose missing rows. Strict mode returns 2 for gaps. Scope still depends on the survey and naming convention. |
| TN 695 treated 99% thickness and full power-law edge identically and accepted displacement thickness as an edge. | Convert explicit delta99 for the one-seventh profile. Unsupported thickness names yield unresolved effects. Review migrated measured data for actual semantics. |
| Four files written independently could mix revisions. The prior report recorded only the input hash. | Stage and verify outputs before publication. The manifest is published last. A failed update can leave a partial folder, detectable by the absent or mismatched manifest. Use fresh archives for reviews. |
| The empirical catalog includes a single cavity peak, sparse readings for other curves and a qualitative lap trend. | Five historical coefficients fed the original methods. Version 0.4 adds four opt-in Fig. 10 labels. Archive the reviewed data and expand them only after source and holdout checks. |
| The analytical flow model and pressure projection cannot resolve propeller wakes, pressure-gradient magnification, separation or detailed installation interactions. | Use matched local profiles or an installed measured increment where appropriate. Validate a future importer on known and ambiguous profiles. |
| The example inventory assigns a fuselage station to the illustrative nacelle finish. | This is a synthetic surrogate. Real studies need a nacelle-specific flow reference, power setting and finish survey. |

## v0.5 development checks

The [expanded study](ATR42_INVENTORY.md) uses the same physical methods. Its [tests](../tests/test_inventory.py) reconcile the original five priced effects after expansion, compare manual door and panel rows, check local pressure and count, reject mismatched operating conditions and exercise batch replay. New geometry and limit values are synthetic. None of the added coverage establishes an aircraft-level error bound.

On Windows with Python 3.13.5, Pydantic 2.10.3 and PyYAML 6.0.2, the initial 57 tests and expanded 67 tests passed. The original nine-point matrix reproduced every archived CSV field including input hashes. All seven archived case reports replayed exactly. The v0.4.0 wheel also reproduced all nine expanded solver reports from their compiled snapshots. The expanded nominal cruise case returned strict exit 2 with 50 unpriced effects and no missing keys.

The [saved comparison tests](../tests/test_comparison.py) bring the Windows suite to 76 passing tests. The sharp-to-rounded archived comparison reproduces −0.269614 counts on five evaluated effects. Nominal to low cruise on the expanded inventory gives −0.181755 counts across 11 changed rows, with 50 effects still unresolved. The synthetic 0.5-count transfer to CFD gives zero reconstructed change. This verifies bookkeeping only. Independent aerodynamic validation remains open.

The [manufacturing sensitivity tests](../tests/test_sensitivity.py) bring the Windows suite to 84 passing tests. They check the ring response against independent Fig. 10c arithmetic, unequal steps, a zero step, tied ranks, input isolation, a prescribed length–height interaction, rejected batches and saved output integrity. The original nine inventory rows match the corresponding rows in the 45-case study. All 45 compiled cases replayed with the archived v0.4.0 wheel, retaining 50 open effects and zero missing keys each. The six supplied combined scenarios reproduced the sums of their isolated changes in counts and N. These checks establish reproducibility within the model. The actual aircraft response remains unvalidated.

The [local-flow tests](../tests/test_local_flow.py) bring the suite to 88 passing tests. They check analytic profile integrals, wall-state pressure consistency, rejection of ambiguous profiles and mismatched conditions, local pressure scaling, published coverage and replay. The 135-case illustrative flow study verified in full. The original seven archived runs replayed with their saved values and hashes. The synthetic wall profile and slipstream inputs exercise interfaces and sensitivity only.

The study engines moved from the examples into `exdrag.studies` without numerical change. The inventory, sensitivity, local-flow, nine-point matrix and joint studies regenerated from the previous commit and from the new source were byte-identical across 1,249 files. A wheel built from the new source ran the flow study outside the checkout, reproduced the same files and verified the saved inventory and sensitivity studies. The [command-line tests](../tests/test_studies_cli.py) bring the suite to 92 passing tests. They cover run, verify, a tampered file, rejected arguments and the names the example runners still export.

The layered package was compared with the previous commit by regenerating all studies, the four reference cases, the Hoerner review and a saved comparison. Of 1,298 files, 14 differ: the study `index.html` pages, whose headings now come from the plan, and the manifests that hash them. The reference cases match their archived bundles, and the new code verifies studies saved by the old code. The [layout tests](../tests/test_layout.py) bring the suite to 99 passing tests.

The typed flight condition changed the case format and the saved input hashes. The seven archived bundles and all 189 study cases were regenerated and compared with the earlier format. Every ledger is byte-identical. Every compared study value matches, apart from hashes. The [condition tests](../tests/test_conditions.py) bring the suite to 108 passing tests. They cover the temperature offset against the gas law, rejection of an inconsistent freestream, named mismatches, undeclared states and a [frozen nine-point matrix](../sample_outputs/atr42_inventory/matrix.csv). That file was generated by the previous commit, before the format change, so the test compares the two formats. A ground state with zero airspeed keeps its scope checks and null counts. The condition fields constrain matching. They add no aerodynamic validation.

## Version 0.4 checks

The new [source tests](../tests/test_hoerner.py) cover pixel calibration, duplicate markers, pressure basis, fixed test ratios, geometric bounds, legacy behavior, CSV consistency and projection. [ATR tests](../tests/test_atr42.py) cover operating point, joint changes, missing effects and inconsistent revisions. See the [reading limitations](HOERNER.md) before applying the numbers.

On Linux with Python 3.12.16, Pydantic 2.13.4 and PyYAML 6.0.3, all 53 tests passed from the source and the separately installed wheel. All seven run folders replayed byte for byte against the installed package. The four v0.3 cases retained identical ledger rows, subtotals and coverage. The ATR sharp case returned 2 under strict mode, as expected. The release wheel SHA-256 is `e529eb68d23bea1e866b2f1c192076ecd6ca3682633a20fd89a87ce03bfeb77f`.

## Version 0.3 verification

All 44 tests passed against the source and again against the installed v0.3.0 wheel outside the checkout. The test environment was Linux, Python 3.12.16, Pydantic 2.13.4 and PyYAML 6.0.3. The wheel reproduced all four sample bundles and their snapshot replays byte for byte in this environment. The two incomplete inventory examples returned strict exit code 2. Broader Python-version and operating-system coverage remains open.

## What has been checked

- [Original reference arithmetic](../tests/test_original_checks.py) contains independent checks from the planning kit. These nine tests exercise standalone reference formulas.
- [Engine tests](../tests/test_engine.py) exercise native bases, interpolation, sign, multiplicity, pressure thrust, zero speed, ownership, missing inputs and file round trips.
- [Component and flow tests](../tests/test_v02.py) cover the plate relations, roughness limits, geometry expansion, curves and inventory.
- [Revision tests](../tests/test_lifecycle.py) inject omitted keys, comparison-only coverage, a stale result, an edited file, repeated archive use and a changed thickness convention.

The four bundled case subtotals agree with the archived v0.2.0 release. Their coverage appears in the [README](../README.md). The TN 695 measured delta99 correction affects inputs using that label. The bundled historical lap case already uses a full-edge definition.

## Aerodynamic validation backlog

| Method | Independent check | What to report |
|---|---|---|
| Steps and fasteners | Reconstruct TN 695 geometry, pitch, position, lift and transition. Use measured curves in Figs. 12–19. Treat Fig. 23 as a calculation check. | Force or section coefficient, source uncertainty, direct and transition scope, bias by shape and station |
| Blind slots and cavities | Verify Tillmann TM 1299 Figs. 14 and 17 from a legible scan. Match pressure basis and width/δ. Hold out points around the drag peak. | Absolute error by depth ratio, withheld region, errors near peak and any unsupported flow range |
| Finish | Compare measured coated coupons at representative Reynolds numbers and temperature conditions with independent clean reference runs. | Friction change, metrology filter, equivalent roughness uncertainty and texture-specific residuals |
| Transition | Measure clean and disturbed fronts at multiple chord and span stations. Repeat at matched lift, sweep and turbulence. | Transition-location error, affected area, friction estimate and total section-drag residual |
| Cooling | Test a closed datum, a matched operating baseline and at least two air flows. Repeat under power where relevant. | Mass closure, recovery, air-stream force, external force, pressure thrust and net installed change |
| Airplane | Freeze a predicted configuration before reduction. Retain flight conditions outside calibration. | Matched-lift residual by condition, thrust and air-data uncertainty, configuration effectivity and limits on use |

## Evidence for a method or release decision

1. Define the decision, relevant operating envelope and tolerable error in N or counts before examining the validation residuals. Use mission or design sensitivity to set the tolerance.
2. Record source edition, page, sketch, axis units, pressure and area bases, embedded losses, Reynolds convention, flow state and rights to distribute. Preserve raw readings, traceable transforms and a second reading where chart quality matters.
3. Freeze calibration and holdout groups by geometry or operating condition. Avoid leakage between neighboring points of a fitted trace.
4. At matched conditions form $r_i=D_{pred,i}-D_{ref,i}$. Report signed bias, maximum absolute residual, sample count, scatter and reference uncertainty. Use a common aircraft reference for count conversion. Keep absolute error near zero drag.
5. Document outliers, unsupported cases, applicable domain, reviewer and decision. Retain previous coefficients and rerun affected configurations after a change. If there is insufficient evidence for a release claim, describe the narrower supported use.

Correlated manufacturing offsets, shared calibration bias and coupled cooling loads can move several items together. Carry scenario differences as scenarios until distributions and covariance are defensible. A drawing-limit stack has no implied fleet percentile.
