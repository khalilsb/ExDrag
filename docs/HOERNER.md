# Hoerner data register

[Review charts](../sample_outputs/hoerner/Hoerner_Review.html) · [CSV](../sample_outputs/hoerner/Hoerner_Data.csv) · [Catalog](../exdrag/data/empirical.json) · [ATR example](ATR42.md)

The source is S. F. Hoerner, *Fluid-Dynamic Drag*, 1965, [chapter V in the Internet Archive scan](https://archive.org/details/FluidDynamicDragHoerner1965). The PDF with text has 455 pages. Printed 5-4 is PDF page 83. Each row links to its page. All values were read visually from the scan. Hoerner compiles earlier work, including Wieghardt and Tillmann in reference 12. A printed point may already include a reduction or correction by the author.

## What is in the CSV

| Figures | Data | How to use them |
|---|---|---|
| 5 | Spheres, four selected concentration points | Compare morphology at equal grain spacing. Avoid inferring sand-grain height from paint Ra. |
| 9–11 | Transverse strips and sheet joints | Match the precise sketch, flow arrow, length and pressure. 10c/d/e/g have an explicit screening method. |
| 14, 15, 17 | Head types, recess or protrusion, round head height and Reynolds regime | Keep the effective pressure of Fig. 14 separate from the outer pressure in 15 and 17. The planform area is πd²/4. |
| 19–22 | Recessed holes, two rectangular groove test series and lip configurations | A cavity without net flow cannot stand in for an operating cooling duct. |
| 23, 26–29 | Corrugation, chordwise cuts, control gaps, stabilizer offset and loaded tail | The absolute section coefficients require a matched baseline subtraction. A spanwise gap uses width times span. The chordwise cut uses width times thickness. |
| 30 | Tandem hex heads | Relative interference data only. The first x tick is 1. |

The CSV has 56 printed labels, two bounds from Eq. 15, 63 selected plot markers and 23 positions on drawn trends. The latter follow the line drawn by Hoerner. Joining them with straight segments is a numerical approximation. Preserve repeated x coordinates for experimental scatter. Some figures have only a subset of legible points. No interpolated marker fills a missing test. Values are dimensionless, with percent axes converted to fractions. Letters and row numbers refer to the original sketches. For item 19 the lip facing the oncoming flow distinguishes the final two entries.

## Reconstruct a reading

Graph records in the catalog have two linear anchor arrays in the form [pixel0, value0, pixel1, value1], first x then y. Coordinates are local to the figure crop, start at the upper left and increase downward in y. The CSV includes the same anchors and original pixel picks. The transformation per axis is

$$v=v_0+(p-p_0)(v_1-v_0)/(p_1-p_0).$$

The scan and the two axis ticks per dimension define the calibration. A new crop needs its own calibration. Reported decimal places are for reproducibility. Differences smaller than a marker width can be meaningless. At the selected scale a ±2 pixel pick alone changes Fig. 20 by about ±0.019 in h/e and ±0.000095 in CD, and Fig. 21 by about ±0.094 in e/h and ±0.00095 in CD. This excludes axis alignment, the original experiment, line thickness, Reynolds number and applicability. The scan has slight skew. In particular, the small drift of the Fig. 20 plateau carries no intended aerodynamic trend.

The Figure 10 labels distinguish c = 0.40, d = 0.11, e = 0.04 and g = 0.41. Approximate prose ratios produce 0.10 and 0.04 from 0.40. The legacy forward_joint uses 0.40 for both c and g. Select sheet_joint explicitly for the new readings. Do not interpolate by bevel angle. For a rounded edge, the reference remains sheet thickness.

## Reproduce both groove series

Let h be depth, e the opening in the flow direction, b transverse length, x distance from the test origin and δ the upstream thickness. Both plots have CD relative to outer dynamic pressure. The same pair of dimensions can belong to different experimental regimes.

| Figure | x axis | Fixed ratios | Area | Trace domain as read |
|---|---|---|---|---|
| 20 | h/e | e/δ ≈ 0.06 and e/x = 0.001 | eb | 0.08 to 3.00 |
| 21 | e/h | h/δ ≈ 0.06 and h/x = 0.001 | hb | 0.52 to 8.00, selected portion |

Equation 9 gives effective q divided by edge q of about 0.2936 at size/δ = 0.06. Multiplying 0.014 and 0.29 by this ratio gives 0.00411 and 0.08515. The rightmost traced ordinates are 0.0043 and 0.084. Directly apply the chart ordinates to edge q once. Applying the effective pressure again would understate the force by roughly 71%.

```python
from exdrag.empirical import hoerner_points, groove_reference

print(hoerner_points("flat_rivet"))
# Recreate a Fig. 20 point at h/e = 0.25
r = groove_reference(figure=20, width_m=0.001, depth_m=0.00025,
                     span_m=0.4, delta_m=0.001/0.06, x_m=1.0, q_edge_Pa=5000,
                     attached_turbulent=True, transverse_flush_blind_rectangular=True)
print(r["coefficient"], r["force_N"])  # 0.0063, 0.0126 N
```

The helper works only on the two drawn traces. It requires a long slot (b/e > 8, an ExDrag guard), matches both caption ratios numerically, and refuses extrapolation. It stays outside the aircraft ledger. The existing groove option retains its prior asymptotic coefficients. The unresolved regional_cruise groove has e/δ = 0.30. A Fig. 20 lookup at that station would violate the caption.

## Before adopting further correlations

Repeat the picks independently against the linked original. Resolve overlapping symbols and check the thickness definition, correction history and Mach and Reynolds ranges against the underlying test reports. Establish acceptance limits with the program and hold back test data for validation. Confirm the actual geometry with drawings, a survey or a controlled change. The extraction covers selected Chapter V figures. It does not establish cooling mass flow, leakage, propeller slipstream effects or manufacturing tolerances.
