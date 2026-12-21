# ATR 42-600 joint comparison

[Docs](../README.md) · [Input](../../cases/atr42_600.yaml) · [Driver](../../examples/atr42.py) · [Frozen comparison](../../sample_outputs/hoerner/atr42/comparison.csv)

One aircraft-scale case, evaluated with three Hoerner Fig. 10 joint profiles at the same cruise point. Run `python -m examples.atr42` and open `results/atr42/comparison.csv` and the three review folders. All geometry is assumed for exercising the software. None comes from an ATR drawing.

## Operating point and reference

| Quantity | Value | Source |
|---|---|---|
| Wing area $S_{ref}$ | 54.5 m² | [ATR three-view, p. 1](https://www.atr-aircraft.com/wp-content/uploads/2020/07/Factsheets_-_ATR_42-600.pdf#page=1) |
| Cruise | 289 KTAS, ISA, FL240 | [ATR data sheet 2022, p. 2](https://www.atr-aircraft.com/wp-content/uploads/2022/06/ATR_Fiche42-600-3.pdf#page=2) |
| Mass | 17,670 kg (95% of 18,600 kg MTOW) | Same |

From the [standard atmosphere](../theory/flow.md#flight-condition): $T = 240.60$ K, $\rho = 0.56861$ kg/m³, $V = 148.67$ m/s, $q_\infty = 6284.27$ Pa and $M = 0.478$. Level-flight $C_L \approx 0.506$, ignoring thrust. One count is $q_\infty S_{ref} \times 10^{-4} = 34.249$ N.

## Assumed features

The baseline is a hypothetical smooth, fully turbulent exterior that includes the nacelle shape.

| Effect | Assumed geometry over the aircraft | Flow surrogate | Counts (sharp) |
|---|---|---|---:|
| Fuselage seams | 4 transverse runs of 5 m, sheet 0.8 mm | 45 mm historical layer | 0.22986 |
| Nacelle finish | Two 2 m² patches, $k_s = 10$ µm against smooth | Plate at $x = 0.85$ m | 0.16578 |
| Access laps | 12 runs of 0.45 m, sheet 0.5 mm | Plate at $x = 1.2$ m | 0.04465 |
| Exposed fasteners | 400 brazier heads, 1 mm high, 4 mm² each | TN 695 on the wing plate | 0.04004 |
| Door laps | 2 runs of 1.6 m, sheet 0.6 mm | Fuselage station | 0.02506 |
| **Evaluated subtotal** | | | **0.50539** |

All stations use freestream dynamic pressure and unit projection. Plates are incompressible and zero-pressure-gradient with assumed effective origins. At $M = 0.478$ the incompressible approximation deserves review. Pressure gradient, local acceleration and slipstream could change both friction and immersion.

## Result

| Fig. 10 profile | Joint $C$ | Counts | Change from c | Force |
|---|---:|---:|---:|---:|
| c, sharp | 0.40 | 0.50539 | 0 | 17.309 N |
| d, bevel | 0.11 | 0.28820 | −0.21719 | 9.871 N |
| e, rounded | 0.04 | 0.23578 | −0.26961 | 8.075 N |

![Cruise drag counts of the joint example with Fig. 10 profiles c, d and e.](../figures/joint_profiles.svg)

Only the three joint rows change. The fuselage seams dominate. At fixed local thickness a joint's force scales as $h \cdot h^{1/3} = h^{4/3}$ through the effective pressure. The difference has no calibrated uncertainty and is not a complete ATR drag increment.

## Open items

Four effects stay unresolved in every variant, so `--strict` returns 2:

| Effect | Needed |
|---|---|
| Door seal leakage | Differential pressure and leakage path |
| Window recesses | Perimeter survey and local flow direction |
| Control hinge gaps | Seal geometry and tail loading, including through-flow at lift |
| Cowl cooling | Inlet and exit states on an agreed thrust accounting boundary |

The Fig. 19 blind-recess coefficients do not include through-flow and cannot stand in for these.
