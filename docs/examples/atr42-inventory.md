# ATR 42-scale inventory and tolerance ranking

[Docs](../README.md) · [Plan](../../cases/atr42_inventory.yaml) · [Survey](../../cases/Feature_Survey.csv) · [Studies guide](../guide/studies.md) · [Joint example](atr42-joints.md)

A synthetic, clean, gear-retracted demonstrator covering the 39 survey categories at group level. It uses the published area and cruise point of the [joint example](atr42-joints.md). Every installation, count, drawing name, tolerance, station and power schedule is assumed. No inspection or production tolerance is implied.

## Reproduce

```sh
python -m examples.atr42_inventory                     # 9 cases: 3 phases × 3 scenarios
python -m examples.atr42_inventory --verify results/atr42_inventory
python -m examples.atr42_sensitivity                   # 45 cases: adds 12 isolated limits per phase
python -m examples.atr42_sensitivity --verify results/atr42_sensitivity
```

Open `index.html` in each folder. Use `exdrag-study inventory|sensitivity plan.yaml -o <fresh folder>` for a revised plan. File contents are described in [studies](../guide/studies.md#outputs).

## Scope

The independent `expected_effects` list fixes 70 physical keys.

| Survey items | Scope in the demonstrator |
|---|---|
| S001–S006, S012–S013 | Wing skin, leading-edge protection, finish, waviness, six cover edges, 200 heads per side, lights and wicks |
| S007–S011 | Stowed flap hinge and end seals, ailerons, spoilers, track installations |
| S014–S020, S026 | Two door edges and leakage paths, glazing, wipers, gutters, four partial ring runs, a service hatch edge, barrel finish |
| S021–S025, S039 | Fittings, probes, drains, light recesses, cabin and avionics air paths |
| S027–S028 | Closed nose and main gear doors, excluding deployed drag |
| S029–S032 | Elevator gaps, rudder, horizontal-tail inspection edges and finish |
| S033–S035 | Spinner interfaces, cowl laps and latches, engine streams. Smooth shells are in the baseline. |
| S036–S038 | Exterior inlet and outlet effects plus one open cooler stream per side |

Repeated heads and panels use a count per side. Explicit instances such as `door_L` and `door_R` keep keys stable when rows are reordered. A count never stands in for two cooling circuits.

## Operating points and flow

| Phase | Altitude | Speed | Elevator | Power per prop | rpm | Cooling |
|---|---|---|---:|---:|---:|---|
| Climb | 10,000 ft | 200 KTAS | −2° | 1.5 MW | 1100 | high |
| Cruise | 24,000 ft | 289 KTAS | 0° | 1.1 MW | 950 | normal |
| Descent | 15,000 ft | 230 KTAS | +1° | 0.3 MW | 900 | low |

Each point is ISA at 17,670 kg with $L/W = 1$. Only the cruise altitude, speed and mass are published. All other settings are assumed. The 1.2 m is a study reference, not a mean aerodynamic chord. Station proxies use unit speed ratio and projection. The fuselage keeps a 45 mm historical edge. Wing, cowl and tail use turbulent plates at 1.2, 0.85 and 0.75 m. Trim, propwash, compressibility, loading, leakage and cooling are not solved.

## Nominal cruise

At nominal cruise the expanded scope has **18 priced, 2 included and 50 unresolved** rows with no missing keys, at every phase. The subtotal is **0.756008 counts (25.8927 N)**.

| Contribution | Counts |
|---|---:|
| Rows matching the [joint example](atr42-joints.md) | 0.505392 |
| Added wing patches | 0.177071 |
| Added tail patches | 0.054601 |
| Cowling joints | 0.014502 |
| Tail inspection edges | 0.002846 |
| Service edge | 0.001596 |
| **Expanded subtotal** | **0.756008** |

![Cruise drag counts by zone at nominal geometry: wing, fuselage, propulsion and tail.](../figures/inventory_zones.svg)

The additions are scope, not a performance change. Splitting a pending item raises the open count without changing drag.

## Tolerance ranking

Six priced tolerance groups, each with absolute limits. A seventh, the stowed flap hinge gap (`width_mm`, 4 / 5 / 6 mm), is [checked as built and never priced](../guide/studies.md#inventory-plans), so no scenario moves it and it is not ranked:

| Rank | Group | Low / nominal / high | Low Δ | High Δ | Range $R_g$ |
|---:|---|---|---:|---:|---:|
| 1 | Cowl sand-grain height | 5 / 10 / 20 µm | −0.078218 | +0.136271 | 0.214489 |
| 2 | Fuselage ring thickness | 0.6 / 0.8 / 1.0 mm | −0.073230 | +0.079653 | 0.152883 |
| 3 | Wing access edges | 0.4 / 0.5 / 0.6 mm | −0.011489 | +0.012286 | 0.023775 |
| 4 | Door leading edges | 0.4 / 0.6 / 0.8 mm | −0.010466 | +0.011717 | 0.022183 |
| 5 | Cowling joints | 0.3 / 0.5 / 0.7 mm | −0.007163 | +0.008211 | 0.015374 |
| 6 | Tail inspection edges | 0.2 / 0.3 / 0.4 mm | −0.001188 | +0.001330 | 0.002519 |

Changes are in counts from nominal at cruise. $R_g$ is defined in [studies](../guide/studies.md#sensitivity-ranking).

![Cruise drag change at each manufacturing limit, one group at a time, ranked by range.](../figures/tolerance_ranges.svg)

All six groups act on disjoint keys, so the combined `low` and `high` scenarios equal the sums of their isolated moves: −0.181755 and +0.249467 counts. The reconciliation check confirms this to $10^{-10}$. Cowl finish and rings account for 0.367372 of the 0.431223-count spread (85.2%).

The cowl finish response is asymmetric because the high limit is twice as far from nominal as the low, +10 µm against −5 µm. Per micrometre the response actually flattens slightly, from 0.0156 to 0.0136 counts/µm, as the [rough-wall figure](../theory/flow.md#rough-wall) shows. The ranking follows from assumed limits and model applicability. Use it to prioritize measurement. Production decisions also need calibrated texture response, loaded geometry, local flow, process capability and cost.

### Onset regime

The finish penalties rest on gradual onset. At cruise the smooth-wall $k_s^+$ is 1.562 on the wing, 1.228 on the tail and 1.011 / 2.022 / 4.043 on the cowl at 5 / 10 / 20 µm, all below the sand-grain onset of 5. Under the [critical-onset](../theory/flow.md#rough-wall) comparison every priced finish penalty is zero. The fuselage finish is unresolved in both.

| Cruise | Gradual onset (priced) | Critical onset (comparison) |
|---|---:|---:|
| Nominal subtotal, counts | 0.756008 | 0.358552 |
| Cowl finish range $R_g$ | 0.214489, rank 1 | 0, rank 6 |
| Rings range $R_g$ | 0.152883, rank 2 | 0.152883, rank 1 |

Only the cowl finish is regime-dependent. The other five groups keep their order, so climb and descent re-rank the same way. The six finish patches carry 0.397456 of the 0.756008 nominal counts (52.6%) under the priced closure. The flip depends on where onset lies, which the sources place between $k_s^+$ 1.4 and 15. A coupon test of the actual coating at representative $k_s^+$ decides it.

## Checks

[`test_inventory.py`](../../tests/test_inventory.py) and [`test_sensitivity.py`](../../tests/test_sensitivity.py) cover expansion, shared quantities, native pressure, projection, multiplicity, matched conditions, omissions, rejection and saved replay. These are software checks. Survey, local-flow and aircraft validation remain open.
