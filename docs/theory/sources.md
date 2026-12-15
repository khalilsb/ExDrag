# Sources

[Docs](../README.md) · [Methods](methods.md) · [Review charts](../../sample_outputs/hoerner/Hoerner_Review.html) · [Chart data CSV](../../sample_outputs/hoerner/Hoerner_Data.csv) · [Catalog](../../exdrag/data/empirical.json)

## Register

| Source | Used for | Status |
|---|---|---|
| NACA TN 695, pp. 15–16 ([NTRS](https://ntrs.nasa.gov/citations/19930081552)) | Plain aft lap $C = 0.20$, brazier head $C = 0.32$ | Production lookup |
| S. F. Hoerner, *Fluid-Dynamic Drag*, 1965, Ch. V ([scan](https://archive.org/details/FluidDynamicDragHoerner1965)) | Eqs. 9–10 effective pressure, Fig. 10 joints, Figs. 20–21 grooves | Production lookup for the listed values. Other readings are comparison only. |
| NACA TM 1299 ([NTRS](https://ntrs.nasa.gov/citations/19930093931)) | Pressure bases and groove behavior | Background |
| Flack and Schultz (2010), Chung et al. (2021) | Equivalent sand-grain height, rough-wall shift and onset range | Closure, see [flow](flow.md#rough-wall) |
| Brelje et al., OpenConcept, §2.6 Eq. 22 | Cooling stream momentum balance | Closure |
| Young and Paterson, AGARDograph 264, 1981 | Excrescence drag review | Background only. No coefficient taken. |

A source enters the production catalog only with its basis, geometry, domain, an independent check and a new catalog version. Chart readings for comparison stay out of production lookups.

## Hoerner Chapter V readings

All values were read visually from the Internet Archive scan. The PDF with text has 455 pages; printed page 5-4 is PDF page 83. Hoerner compiles earlier work, including Wieghardt and Tillmann (his reference 12), so a printed point may already include a reduction by the author.

| Figures | Data | Use |
|---|---|---|
| 5 | Spheres, four concentration points | Compare morphology at equal spacing. Do not infer sand-grain height from paint Ra. |
| 9–11 | Transverse strips and sheet joints | Match the exact sketch, flow direction, length and pressure. 10c/d/e/g are in the catalog. |
| 14, 15, 17 | Head types, recess or protrusion, round head height and Reynolds regime | Keep Fig. 14's effective pressure separate from the outer pressure of 15 and 17. Planform area is $\pi d^2/4$. |
| 19–22 | Recessed holes, two rectangular groove series and lip configurations | A cavity without net flow is not an operating cooling duct. |
| 23, 26–29 | Corrugation, chordwise cuts, control gaps, stabilizer offset, loaded tail | Absolute section coefficients need a matched baseline subtraction. A spanwise gap uses width × span; a chordwise cut uses width × thickness. |
| 30 | Tandem hex heads | Relative interference only. The first x tick is 1. |

The CSV holds 56 printed labels, two bounds from Eq. 15, 63 selected plot markers and 23 positions on drawn trends. Straight segments between trend positions are a numerical approximation. Repeated x values preserve experimental scatter. No interpolated marker fills a missing test. Percent axes are converted to fractions.

**Figure 10.** The printed labels are c = 0.40, d = 0.11, e = 0.04 and g = 0.41. Hoerner's approximate prose ratios give 0.10 and 0.04 from 0.40. `forward_joint` keeps 0.40 for c and g. Select `sheet_joint` for the individual labels. Do not interpolate by bevel angle. For a rounded edge the reference size is still the sheet thickness.

### Reconstructing a reading

Each graph record stores two linear anchors per axis, `[pixel0, value0, pixel1, value1]`, x first. Pixels are local to the figure crop, from the upper left, with y increasing downward:

```math
v = v_0 + (p - p_0)\,\frac{v_1 - v_0}{p_1 - p_0}.
```

A new crop needs its own calibration. A ±2 pixel pick alone moves Fig. 20 by about ±0.019 in $h/e$ and ±0.000095 in $C_D$, and Fig. 21 by ±0.094 in $e/h$ and ±0.00095 in $C_D$. That excludes axis alignment, line width, the original experiment and Reynolds number. The scan is slightly skewed, so the small drift on the Fig. 20 plateau is not an aerodynamic trend.

### The two groove series

With $h$ depth, $e$ opening in the flow direction, $b$ transverse length, $x$ distance from the test origin and $\delta$ upstream thickness:

| Figure | x axis | Fixed ratios | Area | Domain read |
|---|---|---|---|---|
| 20 | $h/e$ | $e/\delta \approx 0.06$, $e/x = 0.001$ | $eb$ | 0.08 to 3.00 |
| 21 | $e/h$ | $h/\delta \approx 0.06$, $h/x = 0.001$ | $hb$ | 0.52 to 8.00, selected portion |

Both plots give $C_D$ on outer dynamic pressure. At size/δ = 0.06, Eq. 9 gives $q_{eff}/q_e = 0.75 \times 0.06^{1/3} = 0.2936$. Multiplying the asymptotes 0.014 and 0.29 by this gives 0.00411 and 0.08515, close to the rightmost traced ordinates 0.0043 and 0.084. So apply a chart ordinate to edge pressure **once**. Applying the effective pressure again understates the force by about 71%.

```python
from exdrag.empirical import hoerner_points, groove_reference

print(hoerner_points("flat_rivet"))
r = groove_reference(figure=20, width_m=0.001, depth_m=0.00025,      # a Fig. 20 point at h/e = 0.25
                     span_m=0.4, delta_m=0.001/0.06, x_m=1.0, q_edge_Pa=5000,
                     attached_turbulent=True, transverse_flush_blind_rectangular=True)
print(r["coefficient"], r["force_N"])  # 0.0063 0.0126
```

The helper reads only the two drawn traces. It requires $b/e > 8$, matches both caption ratios and refuses extrapolation. It is outside the ledger, and the `groove` method keeps its asymptotic coefficients. The unresolved groove in `regional_cruise` has $e/\delta = 0.30$, so a Fig. 20 lookup there would violate the caption.

## Before adopting a further correlation

1. Repeat the picks independently against the original.
2. Resolve overlapping symbols. Check the thickness definition, corrections and Mach and Reynolds ranges in the underlying reports.
3. Agree acceptance limits with the program and hold back test data for validation.
4. Confirm the actual geometry with drawings, a survey or a controlled change.

The Chapter V extraction does not establish cooling mass flow, leakage, propeller slipstream effects or manufacturing tolerances.
