# ATR 42-600 joint comparison

Run `python -m examples.atr42` in the project root. Inspect `results/atr42/comparison.csv` and the three individual review folders. The [input](../cases/atr42_600.yaml), [driver](../examples/atr42.py) and [frozen comparison](../sample_outputs/hoerner/atr42/comparison.csv) are included. For the source charts, run `python -m examples.hoerner`.

## Operating point and reference

- The [ATR three-view, page 1](https://www.atr-aircraft.com/wp-content/uploads/2020/07/Factsheets_-_ATR_42-600.pdf#page=1) gives wing area 54.5 m², length 22.67 m and span 24.57 m. Only area enters the normalization.
- The [2022 ATR data sheet, page 2](https://www.atr-aircraft.com/wp-content/uploads/2022/06/ATR_Fiche42-600-3.pdf#page=2) supplies 289 KTAS at ISA FL240 and 95% of 18,600 kg MTOW. This is a published maximum cruise condition for the example.
- A constant lapse rate of 0.0065 K/m from 288.15 K, a 101325 Pa sea level pressure, R = 287.05287 J/(kg K) and Sutherland viscosity give T = 240.60 K, density 0.56861 kg/m³, speed 148.67 m/s and q = 6284.27 Pa. Mach is 0.478 and level-flight CL is about 0.506 ignoring vertical thrust. One count corresponds to 34.249 N.

## Assumptions and interpretation

The baseline is a hypothetical smooth, fully turbulent exterior. It includes the external nacelle shape. The following assumptions are examples for exercising the software. None came from an ATR manufacturing drawing.

| Effect | Assumed geometry over aircraft | Flow surrogate |
|---|---|---|
| Fuselage | 4 transverse 5 m runs, sheet thickness 0.8 mm | 45 mm historical layer thickness |
| Door laps | 2 runs of 1.6 m, sheet thickness 0.6 mm | Same barrel station |
| Access laps | 12 runs of 0.45 m, sheet thickness 0.5 mm | Turbulent plate at x = 1.2 m |
| Exposed fasteners | 400 isolated brazier heads, height 1 mm, frontal area 4 mm² each | TN 695 on wing plate |
| Nacelle finish | Two 2 m² patches, ks = 10 μm relative to smooth | Plate at x = 0.85 m |

All stations use freestream dynamic pressure and unity streamwise projection. The wing and nacelle use zero-pressure-gradient incompressible estimates. Pressure gradients, local acceleration, slipstream and compressibility could change both wall friction and immersion. At Mach 0.478 the incompressible approximation deserves review. Effective origins are assumed. No local survey or validation against an aircraft polar is available.

| Hoerner V Fig. 10 | Joint cD | Evaluated counts | Change from c | Evaluated force |
|---|---:|---:|---:|---:|
| c, sharp | 0.40 | 0.50539 | 0 | 17.309 N |
| d, bevel | 0.11 | 0.28820 | −0.21719 | 9.871 N |
| e, rounded | 0.04 | 0.23578 | −0.26961 | 8.075 N |

Only three assumed joint profiles change. The 20 m of fuselage seams dominate that difference. At fixed local thickness their direct term scales with sheet thickness to the 4/3 power. The rounded configuration therefore affects only the joint portion. The difference has no calibrated uncertainty. No complete ATR drag increment can be inferred.

The code compares stable physical keys at the same operating point. It rejects differences in baseline, local flow, scope, ownership, count and eligibility. Four items remain open in every variant. Door leakage needs differential pressure and a leakage path. Window recesses need a perimeter survey. Control gaps require seal and loading data, including through-flow at lift. Cooling streams require inlet and exit states referenced to an agreed thrust accounting boundary. The Fig. 19 blind recess coefficients omit this through-flow. These rows stay blank and the strict CLI returns 2.
