# Sources

[Docs](../README.md) · [Methods](methods.md) · [Review charts](../../sample_outputs/hoerner/Hoerner_Review.html) · [Chart data CSV](../../sample_outputs/hoerner/Hoerner_Data.csv) · [Catalog](../../exdrag/data/empirical.json)

## Register

| Source | Used for | Status |
|---|---|---|
| NACA TN 695, pp. 15–16 ([NTRS](https://ntrs.nasa.gov/citations/19930081552)) | Plain aft lap $C = 0.20$, brazier head $C = 0.32$ | Production lookup |
| S. F. Hoerner, *Fluid-Dynamic Drag*, 1965, Ch. V ([scan](https://archive.org/details/FluidDynamicDragHoerner1965)) | Eqs. 9–10 effective pressure, Fig. 10 joints, Figs. 20–21 grooves (20 also for `groove_range`) | Production lookup for the listed values. Other readings are comparison only. |
| Hoerner, 1965, Ch. VIII, p. 8-3 | Eq. 1 effective pressure above the layer, Fig. 7 square plates on a wall, $c_{D\bullet} = 1.16$ for $h/\delta$ 0.14 to 4.4 | Production lookup for `wall_body` |
| NACA TM 1299 ([NTRS](https://ntrs.nasa.gov/citations/19930093931)) | Fig. 14, circular blind holes; Fig. 17, held-back check of `groove_range` | Production lookup for `cavity` |
| Flack and Schultz (2010), Chung et al. (2021) | Equivalent sand-grain height, rough-wall shift and onset range | Closure, see [flow](flow.md#rough-wall) |
| Brelje et al., [OpenConcept thermal management](https://openmdao.org/pubs/NATO_AVT-323-22_Brelje.pdf), §2.6 Eq. 22 | Cooling stream momentum balance | Closure |
| Young, A. D. and Paterson, J. H., *Aircraft Excrescence Drag*, AGARDograph 264, 1981 ([NASA N82-10020](https://ntrs.nasa.gov/api/citations/19820013264/downloads/19820013264.pdf#page=34)) | Excrescence drag review | Background only. No coefficient taken. |

A source enters the production catalog only with its basis, geometry, domain, an independent check and a new catalog version. Chart readings for comparison stay out of production lookups.

## Hoerner Chapter V readings

All values were read visually from the Internet Archive scan. The PDF with text has 455 pages; printed page 5-4 is PDF page 83. Hoerner compiles earlier work, including Wieghardt and Tillmann (his reference 12), so a printed point may already include a reduction by the author.

| Figures | Data | Use |
|---|---|---|
| 5 | Spheres, four concentration points | Compare morphology at equal spacing. Do not infer sand-grain height from paint Ra. |
| 9–11 | Transverse strips and sheet joints | Match the exact sketch, flow direction, length and pressure. The sharp sections of 9, and 10c/d/e/g, are in the catalog. |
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

## Protuberances and bodies on walls

Read from the page images of the same scan. The catalog holds the sources named in the Use column.

| Page | Content | Use |
|---|---|---|
| 8-3, Fig. 7 and Eqs. 1–3 | Square plates on a plane wall (Munich and Göttingen). $C_{D\bullet} = 1.16 \cdot 0.75\sqrt[3]{h/\delta}$ below the edge, $`1.16\,(1 - 0.25\,\delta/h)`$ above. The axis runs to $h/\delta = 8$, but the markers span 0.14 to 4.40, read at ±0.02 from the scan (104.6 px per unit). Fig. 7 prints 1.16; the text and Figs. 20–21 use 1.17 for circular and square plates in free flow. Eq. 2 gives a rough $`\delta \approx 0.02\,x`$; ExDrag uses the station thickness instead. Strips on a wall: $c_{D\bullet} \approx 1.25$ against 1.97 in free flow. | `hoerner_fig8_7_square_plate` |
| 5-7, Fig. 9 | Two-dimensional protuberances on a wall at $h/\delta = 0.075$ and height Reynolds number $10^4$: sharp sections 1.00 to 1.28, half-round 0.80, falling at higher Reynolds number | `hoerner_sharp_strip`; the half-round is not taken |
| NACA TR 446, p. 117 | Thin strips across a NACA 0012: five heights, four stations, both surfaces | Held-back check of the thin plate |
| 5-9, text at Fig. 18 | Strips lengthwise and across the flow; pressure drag between the two roughly as $\sin^2$ of the angle | Oblique law of `hoerner_sharp_strip`; the lengthwise value is not taken |
| Arie, Kiya, Suzuki and Yoshimura, Bull. Fac. Eng. Hokkaido Univ. 87, 1978, Fig. 11 ([HUSCAP](https://hdl.handle.net/2115/41456)) | Pressure drag of a cylinder near a wall at yaw 0° to 60°, $Re_d$ $7.2 \cdot 10^3$ to $1.45 \cdot 10^4$, freestream pressure and diameter. Read twice, within 0.004; one symbol read once. | Held-back check of the oblique law |
| von Deyn, Gatti and Frohnapfel, J. Fluid Mech. 951, 2022, A16, Table 2 ([KIT](https://publikationen.bibliothek.kit.edu/1000153258)) | Friction of lengthwise ridges in a channel, $h/\delta$ about 0.16 | Comparison with Hoerner's lengthwise rule. No coefficient taken. |
| NACA TM 1299, Figs. 8 and 8a | Faired flat ridges, single and two in line | Background. Reynolds-dependent; no coefficient taken. |
| 5-8, Fig. 13 | Printed independent coefficients of small bodies, by Hoerner's letter: a) 1.20, block with $l < h$; b) 0.74, block with $l > 2h$; c) 0.48, thin body with $h$ = 3 in; d) 0.40, bracket; e) 0.80, turbulator pin; f) 0.76, bolt; g) 0.07, streamlined. Match the sketch before using one. The text gives 1.0 to 1.3 for square plates. | Comparison only. The tested $h/\delta$ and Reynolds number are not printed. |
| 8-9 to 8-10, Figs. 20–22 | A small plate's coefficient varies with its position on a fuselage between 0.3 and 3.9 times 1.17, and on a nacelle up to 3 to 4. A rod on a streamline body gives about 1.7 times its free-flow value. | Shows that plane-wall drag is not installed drag. No coefficient taken. |
| 8-6 to 8-7, Eq. 9 and Figs. 13–16 | Drag a small plate adds to its parent body, $1.6\,(\Delta p/q)^2/(\Delta x/l)$ of its own. Hoerner calls it tentative and fits it to Figs. 14 and 15, so they do not check it. At $d/l$ 0.1 to 0.2 it gives 2 to 14%. | No method. On slender hulls Fig. 16 measures 1.33 to 1.67 times 1.16 on effective pressure, TR 451 0.60 to 0.76 times, and the cause is not known. |
| NACA TR 451, Table III ([NTRS](https://ntrs.nasa.gov/citations/19930091526)) | Flat plates at six stations of an airship hull, 0.70 to 0.88 on plate area and the average local pressure over the plate | Comparison with Fig. 16 only |
| NACA TN 4201, Fig. 3 and p. 10 ([archive.org](https://archive.org/details/NASA_NTRS_Archive_19930085053)) | Base pressure of round bodies with cylindrical afterbodies, Mach 0.5 to 0.9: coefficient −0.12 to −0.15, read twice; base drag falls with the cube of the base diameter ratio. Superseded by NASA TR R-100, not compared. | `stoney_axial_body` |
| NACA TN 4201, Figs. 16, 86, 89, 91, 100, 103 and 106–111 | Total drag of twelve free-flight bodies at Mach 0.8, on frontal area. Two readings agree within 0.003; two totals have one reading. | Held-back check of `stoney_axial_body` |
| 3-12, Fig. 21 | Rounded heads with a blunt base, several laboratories, supports and Reynolds number not given | Separate-laboratory check of `stoney_axial_body`, and its lower $l/d$ limit |
| 3-11, Fig. 18 and Eq. 23 | Wires, cables and cylinders inclined to the flow. Read twice, the second time blind: 22 markers agree within 0.007 in $C_D$. Below 20° the symbols merge and are not used. | `hoerner_inclined_rod` |
| 5-9, Fig. 17 | Round heads below $10^4$ and above $10^5$, converted to frontal area and effective pressure at the figure's $d/x = 0.005$ with $\delta/x = 0.015$. That $\delta/x$ is inferred: it reproduces the drawn subcritical line of Fig. 16. No hemisphere point reaches the 0.09 line of Fig. 16, so 0.09 is not used. | `hoerner_round_dome` |
| 8-4, Fig. 10 | Streamline fairings on a plane wall and on fuselages. Read twice: 16 markers agree within 0.001. Converted to effective pressure at each series' printed $h/\delta$; the two points near $l/h = 8$ are averaged. | `hoerner_blister`; the fuselage points are comparison only |
| 15-8, Fig. 9 | Half-streamline sheet-metal antenna rods against Mach, clamped to a balance, hand-made, $R_c$ from $10^5$ to $5 \cdot 10^5$ | `hoerner_streamline_strut` build factor, from rods 6, 8 and 9 at Mach 0.5 and below (nine readings, each read twice). No wall or boundary layer, so the factor covers the section only. |
| 6-6, Eq. 6 | Profile drag of strut and airfoil sections with turbulent boundary layers and thickness near 30% chord, $C_{Ds} = 2C_f\,(1 + 2t/c + 60(t/c)^4)$ on chord × span; Fig. 5 shows the data to $t/c = 0.4$. | `hoerner_streamline_strut` |
| 2-5, Eq. 26 | Turbulent friction of a plate, $1/\sqrt{C_f} = 3.46\log R - 5.6$, within 2% of Schoenherr. | `hoerner_streamline_strut` |
| 8-10, Eqs. 11–12 and Fig. 23 | Drag of the junction of a strut with a plane wall, at $\delta/c$ about 0.1. | `hoerner_streamline_strut`, positive term only |
| NACA TN 480, Fig. 3 | Streamline wires. The thin strut-type wire, converted from the square root of its section area: one point at Mach about 0.5, read twice: 1.16 to 1.2 times Eq. 6 at $Re_c \approx 10^5$. Points at higher Mach are not used. | Held-back check of Eq. 6 |
| 9-17, Fig. 31 (IX) | Five drain pipe ends with no flow, on frontal area, Mach 0.5. They are NACA TN 3359's readings; a second reading of its Figs. 10 and 11 agrees within 0.02. All five are the 1.00 in projections, in a layer of about 0.125 in, on freestream pressure; ExDrag converts them to effective pressure. | `hoerner_vent_pipe` |
| 9-17, Fig. 30 (IX) | Open upright pipe ends on the cross-section $\pi d^2/4$, length not given: square 0.8 below $Re_d$ $3 \cdot 10^5$ and 0.4 above $5 \cdot 10^5$; 45° cut 0.9 facing forward, 0.8 facing aft. No source cited. | Upper Reynolds limit of `vent_pipe`, from the square end. Not comparable with Fig. 31. |
| NACA TN 3359, Figs. 10–11 ([NTRS](https://ntrs.nasa.gov/citations/19930084499)) | Drag against Mach of round and elliptical drains, $\delta$ about 3 mm, $h/\delta$ 4 to 8 | Held-back points, other heights and end cuts |
| Okamoto and Yagita, Bulletin of JSME 16 (95), 1973, Fig. 13 ([J-STAGE](https://www.jstage.jst.go.jp/article/jsme1958/16/95/16_95_805/_article/-char/en)) | Mean drag of closed-end cylinders on a flat plate, $l/d$ 1 to 12.5, $Re_d$ $1.3 \cdot 10^4$: 0.73, 0.74 and 0.75 at $l/d$ 2, 3 and 4, read twice | Held-back check of the upright round square end |
| NACA TM 1299, Fig. 14 (PDF p. 25) | Circular blind holes at $D/\delta$ 0.60, 1.49, 2.86 and 7.15, plate drag with the hole minus without it, on outer $q$ × $\pi D^2/4$. Read twice, by eye and by pixel trace: 73 values, ratio 0.91 to 1.07, within 0.002; the catalog holds the mean. Fig. 16, the source's own interpolation in $D/\delta$, agrees within 2% at $d/D = 0.48$. Hoerner V Fig. 19 cites the same tests and is not a check. | `tm1299_cavity` |
| NACA TM 1299, Fig. 17 (PDF p. 27) | Long slots at $e/\delta$ 0.41, 0.48 and 2.29, read twice within 0.0004 | Held-back check of `hoerner_groove_range`; same laboratory |
| Hiwada et al., Bulletin of JSME 26 (220), 1983, Fig. 13 ([J-STAGE](https://www.jstage.jst.go.jp/article/jsme1958/26/220/26_220_1744/_pdf)) | Pressure drag of circular cavities, $D$ 65 mm at 25 m/s. Smooth-wall friction is subtracted. The layer is read as printed, $H/\delta$. | Check of `tm1299_cavity`, 7 points, seen when its law was chosen |
| Dybenko and Savory, CSME 2006 ([paper](https://www.eng.uwo.ca/research/afm/people/jessedybenko/csme.pdf)) | Pressure drag of circular cavities at $D/\delta = 1.38$, values from Fig. 5-19 of Hering's thesis | Check of `tm1299_cavity`, 3 points, seen when its law was chosen |
| NACA TN 3488 ([Caltech](https://authors.library.caltech.edu/records/d4pqs-j5d92/files/ROSnacatn3488.pdf)) | Square cavity, $L/e = 8$, $e/\delta$ about 4.5: pressure drag coefficient 0.033 | Shows that `hoerner_groove_range` must not go wider; outside its domain |

## Fasteners

No coefficient from these is in the catalog.

| Source | Content | Use |
|---|---|---|
| NACA TM 1299, Figs. 9 and 10; NACA TN 695, Fig. 13; Hoerner V Fig. 30 | Heads in rows. The charts were read once. | The [pitch rule](methods.md#heads-in-rows) |
| Hoerner V Fig. 15 | Flat rivet heads set below or above the skin, tested at $d/\delta = 3$. The data are Wieghardt's, from the same laboratory as TM 1299. | Comparison only |
| TN 695, Fig. 14 | Countersunk rivets: $\Delta C_D \approx 0.00012$ with a random error of 0.0001. Per head that is 0.3 to 4.7 times Fig. 15 for the cut tested, so it does not check Fig. 15. | Comparison only |
| Hoerner V Fig. 14d | One screw head, 0.02. No slot dimensions. | Comparison only |

Shallow formed dimples have no published drag per item in the sources found, and tests disagree on whether a dimpled surface gains or loses drag.

## Leaks and flush outlets

No coefficient from these is in the catalog.

| Source | Content | Use |
|---|---|---|
| Hoerner 13-5, Eqs. 4–5 (XIII) | Leak flow and the largest drag it can cause, from the outside pressures at the openings | The bound in [methods](methods.md#systems) |
| NACA TN 3466 | Flush and recessed outlets, Mach 0.7 to 1.3. With no flow, a flush outlet adds no measurable drag; recessed outlets have low vent pressures, which the report says mean high drag. With flow at right angles to the stream, a thrust of about 0.2 on $q$ × outlet area. | The recovery note in [leaks](../guide/aircraft-inventory.md#leaks) |

## Before adopting a further correlation

1. Repeat the picks independently against the original.
2. Resolve overlapping symbols. Check the thickness definition, corrections and Mach and Reynolds ranges in the underlying reports.
3. Agree acceptance limits with the program and hold back test data for validation.
4. Confirm the actual geometry with drawings, a survey or a controlled change.

The Chapter V extraction does not establish cooling mass flow, leakage, propeller slipstream effects or manufacturing tolerances.
