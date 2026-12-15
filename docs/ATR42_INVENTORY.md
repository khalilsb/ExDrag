# ATR 42 scale inventory · v0.5 development

[Study input](../cases/atr42_inventory.yaml) · [Runner](../examples/atr42_inventory.py) · [Engine](../exdrag/studies/inventory.py) · [Reference datum](ATR42.md) · [Survey](../cases/Feature_Survey.csv)

This synthetic clean, gear-retracted demonstrator covers the 39 survey categories at group level. All local installations, side assignments, counts, drawing names, manufacturing limits, station locations and power schedules are assumptions. The [original reference notes](ATR42.md) identify the published area and cruise datum. No aircraft inspection or production tolerance is implied.

## Reproduce and review

Run these commands in the project environment from the source root.

```sh
python -m examples.atr42_inventory
python -m examples.atr42_inventory --verify results/atr42_inventory
python -m exdrag --verify results/atr42_inventory/atr42_inventory.cruise.nominal
```

Open `results/atr42_inventory/index.html`. Select a scenario for the per-case report. Use `matrix.csv` for full operating states, partial subtotals and coverage, and `effects.csv` for matched physical keys, owners, methods, changes and reasons for exclusions. Blank estimates and deltas mean unavailable or externally owned. Each case has the usual [six-file bundle](CASE_FORMAT.md). The study manifest binds the additional outputs and nested manifests. Study verification checks those hashes, recompiles the saved inventory and compares each verified report with a new evaluation. Save the manifest hash separately for a controlled review.

The default destination is replaceable. For a separate revision use `python -m examples.atr42_inventory path/to/plan.yaml -o results/review-a` or `exdrag-study inventory path/to/plan.yaml -o results/review-a` with a fresh path. Use `inventory.snapshot.json` as input to rerun the normalized plan. Keep original commented YAML and its revision with review evidence.

## Scope and physical keys

| Survey items | Scope in the demonstration |
|---|---|
| S001–S006, S012–S013 | Wing skin, leading edge protection, finish, waviness, six cover edges and 200 independent heads per side, lights and wicks |
| S007–S011 | Stowed flap hinge and end seals, ailerons, spoilers and track installations |
| S014–S020, S026 | Two illustrative door edges and separate leakage paths, glazing, wipers, gutters, four partial ring runs, a service hatch edge and barrel finish |
| S021–S025, S039 | Fittings, probes, drains, light recesses, cabin and avionics air paths |
| S027–S028 | Closed nose and main door groups, excluding deployed drag |
| S029–S032 | Elevator gaps, rudder, horizontal tail inspection edges and finish |
| S033–S035 | Spinner interfaces, cowling laps and latches, engine streams. Smooth shells are included in the baseline. |
| S036–S038 | Separate exterior inlet and outlet effects plus one open cooler stream per side |

The independent `expected_effects` list fixes 70 primary keys. The template name describes a reusable design. Explicit instance names such as `door_L` and `door_R` give stable prefixes even when rows are reordered. The compiler qualifies local IDs, effects and covered keys. Stations and cooling circuit IDs remain global. Repeated heads and panels use a count **per side**. A pair of doors has one edge each. Use separate templates for asymmetric installations or independent circuit IDs. A count never substitutes for two cooling circuits.

`exdrag.studies.plan.load_inventory(path).build("cruise", "nominal")` returns an ordinary schema 0.1 case with flattened features. Existing CLI, sweeps, ownership checks and method limits apply. Plan and operating point versions are both 1. The complete point is serialized as JSON in the existing `study.operating_point` string so old case readers can replay it. No migration of existing cases is required. The archived wheel predates the study compiler.

Primary additions, included rows and unpriced effects are distinct. Comparison rows cannot fill an expected key. A missing installation remains visible in a direct evaluation. The matched batch refuses missing scope, undeclared keys, inconsistent baseline ownership, changed eligibility or unpriced tolerance targets. Repair the inventory or revise the scope independently before publishing differences. A new key or changed owner requires a separate coverage review.

## Manufacturing and flow

Limits are absolute low, nominal and high dimensions, ordered in the named unit. The nominal must agree with the SI geometry. Each limit set references a drawing revision, inspection station and one or more physical keys. One assignment is allowed per key and dimension. Supported dimensions are signed step height, head height and run length in mm, plus equivalent sand-grain height in µm. A signed change must remain compatible with the chosen joint model. The existing method rejects an unsupported section or flow. There is no Ra conversion.

The supplied scenarios change six groups together. To isolate one group, add e.g. `doors_low: {doors: low}` under `scenarios`. Unlisted groups retain nominal geometry. To model independent sides, split the targets into disjoint groups. The limits have no statistical or certification meaning.

The three phases reuse the first matrix's ISA troposphere and Sutherland viscosity. Speed converts from KTAS to m/s. The prescribed lift is mass × 9.80665 × lift/weight. Divide by freestream dynamic pressure and reference area for target CL. Reynolds number uses density × speed × reference length / dynamic viscosity. The 1.2 m length is a study reference. Neither a mean aerodynamic chord nor a solved flight path is assumed.

Local pressure uses the squared station speed ratio. The supplied ratios and drag projections are unity. The historical barrel edge remains 45 mm. Wing, cowl and tail use turbulent plate distances of 1.2, 0.85 and 0.75 m. See [method domains](METHODS.md). The batch matches phase, lift, trim reference, elevator angle, symmetric power per propeller, rpm and cooling schedule together with the station states. It does not solve trim, propwash, compressibility, loading, leakage or cooling. Power and control inputs alone cannot justify a drag increment.

## Rank manufacturing tolerances

Run the [sensitivity example](../examples/atr42_sensitivity.py) from the source checkout. It reads the same [inventory](../cases/atr42_inventory.yaml) and writes a separate study. No previous run is needed.

```sh
python -m examples.atr42_sensitivity
python -m examples.atr42_sensitivity --verify results/atr42_sensitivity
```

Open `results/atr42_sensitivity/index.html`. Select a phase, expand a group to see its physical keys and inspection station, or follow a signed change to the case report. A custom plan can be supplied with `python -m examples.atr42_sensitivity path/to/plan.yaml -o results/review-b` or `exdrag-study sensitivity path/to/plan.yaml -o results/review-b`. Use a fresh destination for a controlled review.

The runner keeps the three original scenarios and adds low and high cases for each of six groups. This gives 15 cases per phase, 45 in all. Each isolated case moves every installation named by one tolerance, including both sides when specified. All other dimensions remain nominal. The existing matched-condition and scope checks apply before publication.

The [ranking calculation](../exdrag/studies/ranking.py) uses the largest minus smallest of the three sampled drag counts, including nominal. Each phase is ranked separately. Equal ranges share a rank. Input low and high specify dimension limits regardless of the sign of their drag response. Values between the samples can have other extrema.

| Cruise rank | Assumed group | Low / nominal / high | Sampled range in counts |
|---:|---|---|---:|
| 1 | Cowl equivalent sand-grain height | 5 / 10 / 20 µm | 0.214489 |
| 2 | Fuselage ring thickness | 0.6 / 0.8 / 1.0 mm | 0.152883 |
| 3 | Wing access edges | 0.4 / 0.5 / 0.6 mm | 0.023775 |
| 4 | Door leading edges | 0.4 / 0.6 / 0.8 mm | 0.022183 |
| 5 | Cowling joints | 0.3 / 0.5 / 0.7 mm | 0.015374 |
| 6 | Tail inspection edges | 0.2 / 0.3 / 0.4 mm | 0.002519 |

For these inputs all six responses increase across the samples and the groups act on disjoint effects. Cowl finish and rings account for 0.367372 of the 0.431223-count combined cruise spread (85.2%). This ranking depends on the assumed limits and model applicability. Use it to prioritize measurements. Production decisions also require calibrated texture response, loaded geometry, local flow, process capability and cost.

- `rankings.csv` records deltas in counts and N, case IDs, input hashes, physical keys, drawing revision, inspection station and separate slopes for each side of nominal. Each slope divides the signed count change by the signed dimension change in the listed unit. A zero step has a blank slope. Compare numerical slopes only on compatible units and geometry.
- `reconciliation.csv` compares each non-nominal input scenario with the sum of its corresponding isolated moves. The residual is combined minus summed. For disjoint keys, discrepancies outside relative tolerance 1e-10 or absolute tolerance 1e-12 in either counts or N stop publication. When two dimensions affect the same key, a nonzero residual outside tolerance is flagged as an interaction and retained separately. The combined solver result governs.
- `sensitivity.json` contains both tables. `plan.snapshot.json` preserves the validated source plan. The nested `runs/` directory contains the expanded inventory, condition matrix, effect differences, and ordinary solver bundles. Verification checks the top-level and nested manifests, replays the cases and reproduces the numerical tables.

## Numerical reconciliation

The archived matrix retains five evaluated rows, one baseline row and four unresolved rows. The expanded study has 18 evaluated, two included, 50 unresolved and zero absent keys at all nine points. Splitting a pending item can increase the open count with no change in drag. The original door leakage, glazing, control gaps and cooling questions remain open.

At nominal cruise, `body.rings` and the paired door, access, wing fastener and cowl finish rows recover the original 0.505392 counts. The new assumed wing patches contribute 0.177071, tail patches 0.054601, cowling joints 0.014502, tail inspection edges 0.002846 and service edge 0.001596 counts. These are scope additions. The expanded subtotal is **0.756008 counts (25.8927 N)**. No aircraft performance change follows from comparing different scopes.

| Cruise change from expanded nominal, counts | Low | High |
|---|---:|---:|
| Rings | −0.073230 | +0.079653 |
| Door leading edges | −0.010466 | +0.011717 |
| Access edges | −0.011489 | +0.012286 |
| Tail inspection edges | −0.001188 | +0.001330 |
| Cowling joints | −0.007163 | +0.008211 |
| Cowling finish | −0.078218 | +0.136271 |
| **Matched change** | **−0.181755** | **+0.249467** |

The [regression tests](../tests/test_inventory.py) check manual expansion, shared quantities, native pressure, projection, multiplicity, matched conditions, omissions, rejection and saved replay. These are software checks. Independent survey, local flow and aircraft validation remain open.
