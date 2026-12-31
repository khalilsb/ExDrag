# Methods

[Docs](../README.md) · [Flow and atmosphere](flow.md) · [Sources](sources.md) · [Validation](../development/validation.md)

Each method returns the streamwise force on one item. The ledger multiplies by the count and normalizes once (see [force accounting](accounting.md)). Coefficient methods share one form:

```math
D_1 = q\,A\,C\,p ,
```

with $q$ and $A$ on the source's own basis, and $p$ the station's `drag_projection`. Every method checks its domain and returns an unresolved row with a reason outside it. None extrapolates.

## Summary

| `geometry.type` | Method ID | $q$ | $A$ | $C$ | Source |
|---|---|---|---|---|---|
| `plain_lap` | `tn695_plain_aft_lap_v1` | $q(h)$ at the top | $hL$ | 0.20 | NACA TN 695 |
| `brazier_head` | `tn695_brazier_v1` | $q(h)$ at the top | head frontal area | 0.32 | NACA TN 695 |
| `sheet_joint` | `hoerner_fig10_{c,d,e,g}_v1` | $q_{eff}(h)$ | $hL$ | 0.40, 0.11, 0.04, 0.41 | Hoerner V Fig. 10 |
| `forward_joint` | `hoerner_forward_joint_v1` | $q_{eff}(h)$ | $hL$ | 0.4 | Hoerner V Fig. 10 c/g |
| `sharp_strip` | `hoerner_sharp_strip_v1` | $q_{eff}(h)$ | $hL$ | 1.00 to 1.28 by section | Hoerner V Fig. 9 |
| `groove`, deep | `hoerner_groove_20_v1` | $q_{eff}(e)$ | $eL$ | 0.014 | Hoerner V Fig. 20 |
| `groove`, shallow | `hoerner_groove_21_v1` | $q_{eff}(d)$ | $dL$ | 0.29 | Hoerner V Fig. 21 |
| `step_curve` | `step_curve_v1` | $q_e$ | $\lvert h\rvert L$ | supplied $C(h/\delta)$ | user data |
| `groove_curve` | `groove_curve_v1` | $q_e$ | $eL$ | supplied $C(d/e)$ | user data |
| `cavity_curve` | `cavity_curve_v1` | $q_e$ | $\pi D^2/4$ | supplied $C(d/D)$ | user data |
| `wall_body`, square plate | `hoerner_wall_body_v1` | $q_{eff}(h)$, below or above $\delta$ | $h^2$ | 1.16 | Hoerner VIII Fig. 7 |
| `wall_body`, supplied | `hoerner_wall_body_v1` | $q_{eff}(h)$, below or above $\delta$ | frontal area | supplied $c_{D\bullet}$ | user data |
| `rod` | `hoerner_rod_v1` | $q_{eff}(h)$, $h = l\sin\alpha$ | $d\,l$ | $1.1\sin^3\alpha + 0.02$ | Hoerner III Fig. 18 |
| `dome` | `hoerner_dome_v1` | $q_{eff}(h)$ | frontal, a circular segment | table in $h/d$ and Reynolds number | Hoerner V Fig. 17 |
| `blister` | `hoerner_blister_v1` | $q_{eff}(h)$ | frontal, $\pi b h/4$ | table in $l/h$ | Hoerner VIII Fig. 10 |
| `strut` | `hoerner_strut_v1` | $q_{eff}(h)$; $q_e$ at the junction | $c\,h$; $t^2$ at the junction | section and junction, [below](#generic-shapes-for-fittings) | Hoerner VI Eq. 6, VIII Eq. 12 |
| `vent_pipe` | `hoerner_vent_pipe_v1` | $q_{eff}(h)$ | $w\,h$ | 0.27 to 0.86 by shape | Hoerner IX Fig. 31 |
| `finish_patch` | `finish_delta_v1` | $q_e$ | wetted area | $C_{f} - C_{f,0}$ | user data |
| `rough_wall` | `rough_wall_v1` | $q_e$ | wetted area | $C_f(k_s) - C_f(k_{s,0})$ | [flow](flow.md#rough-wall) |
| `transition_strip` | `transition_strip_v2` | $q_e$ | lost laminar area | $\Delta C_f$ | user data |
| `cooling_stream` | `cooling_stream_v1` | — | — | control volume | Brelje et al. |
| `installed_area` | `installed_area_v1` | $q_\infty$ | — | supplied $\Delta f$ | user data |
| `unmodeled` | — | — | — | — | pending or external |

$h$ is step, sheet or strip height, $L$ span normal to the flow, $e$ groove width in the flow direction, $d$ depth and $D$ diameter. The coefficients are stored in `exdrag/data/empirical.json` with their basis and source. `python -m exdrag --catalog` prints them.

![Cross-sections of the immersed shapes with the flow from left to right: forward-facing step with h > 0, aft-facing step with h < 0, rivet head, groove of width e and depth d, cavity of diameter D and depth d, and a body of height h, under the boundary-layer edge δ.](../figures/shapes.svg)

## Immersed steps and joints

These methods require attached turbulent flow, a documented upstream thickness and a feature inside the layer, $0 < h/\delta < 1$. Edges must be transverse ($90°$ to the flow). The two pressure laws are shown in [flow and atmosphere](flow.md#station-thickness).

**TN 695 lap and brazier head.** The pressure at the feature top follows the one-seventh-power profile:

```math
q(h) = q_e\left(\frac{h}{\delta_e}\right)^{2/7}, \qquad D_1 = q(h)\,A\,C\,p .
```

A lap must face aft ($h<0$) and lie inside the intended contour; the method uses $\lvert h\rvert$. The station must declare `velocity_profile: one_seventh_power`. A `delta99` thickness is converted to the power-law edge first. Heads are taken as independent, with no interference.

**Hoerner sheet and forward joints.** Effective pressure on the feature (Hoerner Ch. V, Eqs. 9–10):

```math
q_{eff}(h) = 0.75\,q_e\left(\frac{h}{\delta}\right)^{1/3}, \qquad D_1 = q_{eff}(h)\,hL\,C\,p .
```

A `sheet_joint` uses the printed coefficient of the matched Fig. 10 sketch and requires `matched_profile: true` and positive sheet thickness. A `forward_joint` is a screen for the sharp c or g sketch only. See [sources](sources.md) for the chart readings and their uncertainty.

**Supplied step curve.** For data at fixed flow and shape, $C$ is linearly interpolated in $h/\delta$ on the edge pressure and frontal area:

```math
D_1 = q_e\,\lvert h\rvert L\;C\!\left(\frac{\lvert h\rvert}{\delta}\right) p .
```

The step direction must match the curve's `facing`, and `matched_conditions: true` confirms flow and shape.

## Sharp strips across the flow

Rain gutters and strips standing on the surface. The pressure is that of the sheet joints, with Hoerner's Fig. 9 coefficient for the section:

```math
D_1 = q_{eff}(h)\,hL\;c_{D\bullet}\,p .
```

| `section` | Shape, seen with the flow from the left | $c_{D\bullet}$ |
|---|---|---|
| `plate` | Thin plate normal to the wall | 1.25 |
| `square` | Square bar | 1.20 |
| `triangle` | Symmetric triangle | 1.00 |
| `vertical_front` | Vertical face upstream, sloped back | 1.28 |
| `vertical_back` | Sloped face upstream, vertical back | 1.03 |

Requires attached turbulent flow, edges at 90° to the flow and $0.075 \le h/\delta \le 1$. The lower limit is the ratio Fig. 9 was tested at.

**Check.** NACA TR 446 measured thin strips across a NACA 0012 airfoil at $Re_c = 3.1 \times 10^6$ and $C_L = 0.2$. TR 446 gives no boundary-layer thickness, so it is estimated from a flat plate. Measured over estimated drag, for the points with $h \le \delta$:

| $\delta$ used | Points | Median | Range |
|---|---:|---:|---|
| Flat-plate estimate | 19 | 1.13 | 0.68 to 1.88 |
| Half of it | 12 | 0.89 | 0.66 to 1.42 |
| Twice it | 26 | 1.41 | 0.79 to 2.37 |

- **Read the estimate as approximate.** At 65% chord, where the layer is surest to be turbulent, five points measure 1.06 to 1.79 times it.
- **Only the thin plate is checked.** The other sections rest on Fig. 9 alone, and the row says so.
- **Not priced:** lengthwise and oblique strips, which have no independent check, and rounded or faired ridges, whose coefficient falls with Reynolds number (Fig. 9; NACA TM 1299 Fig. 8a).
- **Excluded:** shelter between strips in line, pressure-gradient effects and compressibility.

## Grooves and cavities

All groove methods require a blind, flush, rectangular transverse groove and a long slot, $L/e > 8$. This is a conservative software guard, not a Hoerner threshold.

**Hoerner asymptotes.** Two published limits, with no interpolation between them:

| Regime | Condition | Size $s$ | Area | $C$ |
|---|---|---|---|---|
| Deep (Fig. 20) | $d/e > 0.7$ | $e$ | $eL$ | 0.014 |
| Shallow (Fig. 21) | $e/d > 7$ | $d$ | $dL$ | 0.29 |

```math
D_1 = q_{eff}(s)\,A\,C\,p, \qquad \frac{s}{\delta} = 0.06 .
```

The charts are drawn at $s/\delta \approx 0.06$, and the method refuses any other ratio. A groove between the limits, or at another ratio, needs a matched `groove_curve`.

**Supplied groove and cavity curves.** Data at a fixed width or diameter ratio, interpolated linearly in the depth ratio:

```math
D_1^{groove} = q_e\,eL\;C\!\left(\frac{d}{e}\right) p, \qquad
D_1^{cavity} = q_e\,\frac{\pi D^2}{4}\;C\!\left(\frac{d}{D}\right) p .
```

The station's $e/\delta$ or $D/\delta$ must equal the curve's stated ratio to a relative $10^{-6}$. A cavity is a sharp circular blind hole with vertical walls and a flat bottom.

To price an unresolved groove, change its `type` to `groove_curve`, keep its dimensions and add `width_over_delta`, increasing `depth_over_width`, matching `cd_edge`, `source` and `matched_conditions: true`. Supply $`\Delta D/(q_e\,e\,L)`$ with $e$ measured in the flow direction. `test_measured_gap_adapter` shows this with synthetic numbers.

**Tabulated data rules.** Independent values must increase, arrays must have equal length and coefficients must be nonnegative. Interpolation is linear within the data. Endpoint roundoff is tolerated, extrapolation is not.

## Bodies on walls

**Wall body.** A compact body on a plane wall, normal to the flow: a plate, block, probe base or antenna base. Its free-flow ("independent") coefficient $c_{D\bullet}$ applies at the effective dynamic pressure, which follows Hoerner V Eq. 9 inside the layer and Hoerner VIII Eq. 1 above it (Hoerner 1965, p. 8-3):

```math
\frac{q_{eff}}{q_e} = \begin{cases} 0.75\,(h/\delta)^{1/3} & h \le \delta \\ 1 - 0.25\,\delta/h & \delta < h \le 4.4\,\delta \end{cases}, \qquad
D_1 = q_{eff}\,A_{frontal}\,c_{D\bullet}\,p .
```

Above the edge only the body's base sits in slow air, so Hoerner treats the momentum loss as a sheet of thickness $`0.25\,\delta`$. Both laws give 0.75 at $h = \delta$. Square plates tested at Munich and Göttingen follow the curve with $c_{D\bullet} = 1.16$, the free-flow value (Fig. 7). Their markers span $h/\delta$ from 0.14 to 4.4. The drawn curve continues to 8 but no test confirms it, so the method refuses $h/\delta > 4.4$ for every body. `shape: square_plate` uses 1.16 on $h^2$ and also refuses $h/\delta < 0.14$. For any other body give `shape: supplied` with its `frontal_area_m2`, a free-flow `cd_independent` on that area and its `source`; inside the layer Eq. 9 applies as for the joints.

![Effective pressure over edge pressure against h/δ: 0.75 (h/δ)^(1/3) inside the layer, 1 − 0.25 δ/h above it, with the square-plate data from 0.14 and refusal above 4.4.](../figures/wall_body.svg)

This is plane-wall drag. It excludes interference with the parent body: on a fuselage a small plate gives between 0.3 and 3.9 times its free-flow coefficient of 1.17 depending on position, up to $c_{D\bullet} = 4.5$ on top of the cabin; a nacelle reaches 3 to 4; and a rod gives about 1.7 times its free-flow value (Hoerner VIII, pp. 8-9 to 8-10, Figs. 20–22). Book that interference separately, or use an `installed_area` from a matched test. Two-dimensional strips are not wall bodies: Hoerner gives $c_{D\bullet} \approx 1.25$ for them on a wall against 1.97 in free flow. Attached turbulent flow and an edge thickness are required. Compressibility is not modeled.

### Generic shapes for fittings

Few open reports measure a modern antenna or light, so ExDrag prices the nearest simple shape. All four use the wall-body pressure law above, require attached turbulent flow and exclude interference with the parent body.

| Fitting | Type | Domain |
|---|---|---|
| Whip or rod antenna | `rod` | $\alpha$ 20° to 90°, $l/d \ge 10$, $Re_d$ $10^3$ to $2 \cdot 10^5$ |
| Beacon or dome light | `dome` | $h/d$ 0.2 to 0.5, $h/\delta$ 0.066 to 4.4 |
| Faired light or small radome | `blister` | $l/h$ 3.99 to 11.9, $b/h$ 2 to 4, $h/\delta$ 0.2 to 7.4 |
| Blade antenna, mast or probe stem | `strut` | $t/c$ 0.05 to 0.40, $Re_c$ $10^5$ to $10^7$, $h/\delta \ge 0.14$ |

`rod`, `dome` and `strut` need the station's speed and viscosity, so give it a `flat_plate` or `smooth_wall`. Their Reynolds number uses the diameter, or the chord of a strut, and the effective speed $\sqrt{q_{eff}/q_e}\,U_e$.

**Rod.** The drag follows the velocity component normal to the axis, at angle $\alpha$ to the flow:

```math
D_1 = q_{eff}\,d\,l\,\left(1.1\sin^3\alpha + 0.02\right) p .
```

The 22 plotted points from 20° to 90° lie within 0.07 of this coefficient. There is no upper limit on $h/\delta$: a uniform rod loses a fixed sheet of slow air, so its correction fades as the rod grows. This goes beyond the plate tests, but the correction there is already below 6%.

**Dome.** A spherical cap. The coefficients on frontal area are Fig. 17, converted from outer pressure and planform area:

| $h/d$ | $Re < 10^4$ | $Re > 10^5$ |
|---|---|---|
| 0.2 | 0.282 | 0.056 |
| 0.3 | 0.348 | 0.116 |
| 0.5 | 0.577 | 0.189 |

Drag falls between the two series, and no test fixes where for a given dome. The method keeps the higher coefficient up to $10^5$ and then uses the lower one, so **the result steps down there by a factor of 3 to 5**. The row's note gives the other value. Check both when a dome is near $10^5$.

The dome tests cover $h/\delta$ 0.067 to 0.17 only. From there to 4.4 the method relies on the pressure law confirmed for square plates, and the note says so. The dome in the example below, at $h/\delta = 1.78$, is in that range.

**Blister.** A streamline fairing with a half-elliptical cross-section. The coefficient falls from 0.061 at $l/h = 3.99$ to 0.042 at 11.9 on a plane wall. The same figure shows higher drag on fuselages, 0.179 at $l/h = 5.67$. The note quotes that value for comparison; it is never summed.

**Strut.** A streamline section standing on the wall, thickest near 30% of its chord. Give the mean streamwise chord $c$, the mean maximum thickness $t$ and the exposed height $h$.

```math
D_1 = \left[ q_{eff}\,c\,h\;k_b\,2C_f\left(1 + 2\frac{t}{c} + 60\left(\frac{t}{c}\right)^{4}\right) + q_e\,0.75\,\frac{t}{c}\,t^2 \right] p,
\qquad \frac{1}{\sqrt{C_f}} = 3.46\log_{10} Re_c - 5.6 .
```

| `build` | $k_b$ | Use for |
|---|---|---|
| `fabricated` (default) | 1.3 | A blade as fitted |
| `smooth` | 1.0 | A machined section held true to shape |

- **The 1.3** is the median of nine readings, to Mach 0.5, on three sheet-metal antenna rods (Hoerner XV Fig. 9, $t/c = 0.2$, $Re_c$ 1.3 to 2.1 × 10⁵), which lie between 1.0 and 1.7 times the equation. A fourth, thickest near three quarters of its chord, lies at 3.3 to 4.3 and is left out. No independent test checks the factor.
- **The section equation** has one check: a strut-type wire at $Re_c \approx 10^5$ and Mach about 0.5 (NACA TN 480) measures 1.16 to 1.2 times it, so the equation may be low near that Reynolds number.
- **The junction** is Hoerner's Eq. 12, $\Delta D/(q\,t^2) = 0.75\,t/c - 0.0003/(t/c)^2$, without its second term. That term, about $-0.0003\,c^2$ of drag area, is what the slow air at the wall removes at the tests' $\delta/c \approx 0.1$, and the wall-body law already takes it off the section. Eq. 11 prints 0.8 for the first term's constant; ExDrag uses the 0.75 of Eq. 12 and Fig. 23.
- **Limits.** The row's note gives $\delta/c$; the junction tests sit near 0.1. A tapered blade uses its mean thickness at the junction, which understates that term. There is no upper limit on $h/\delta$, as for the rod. No relief is taken for sweep, the free tip is not counted, and compressibility is not modeled (Mach 0.5 and below).

**Example.** On the `fuselage` station of [`aircraft_inventory.yaml`](../../cases/aircraft_inventory.yaml), with $S_{ref} = 60\ \mathrm{m^2}$:

| Shape | Size | Drag area, cm² | Counts |
|---|---|---|---|
| `rod`, 90° | 6 mm × 400 mm | 26.50 | 0.442 |
| `rod`, 45° | 6 mm × 400 mm | 9.62 | 0.160 |
| `dome` | 80 mm diameter, 40 mm high | 4.08 | 0.068 |
| `blister` | 320 × 120 × 40 mm | 1.56 | 0.026 |
| `strut`, fabricated | chord 200, thickness 24, height 250 mm | 7.46 | 0.124 |
| `strut`, smooth | chord 200, thickness 24, height 250 mm | 5.86 | 0.098 |
| `strut`, smooth | chord 60, thickness 12, height 100 mm | 1.17 | 0.020 |

## Open pipe ends: vents and drains

A fuel vent or drain pipe standing off the surface with nothing flowing through it. The pressure law is that of [bodies on walls](#bodies-on-walls):

```math
D_1 = q_{eff}(h)\,w\,h\;C_D\,p
```

$w$ is the width across the flow. $h$ is the height from the wall to the pipe's axis at the end, as NACA TN 3359 measures it: for a swept or cut end, to the centre of the opening, not to its farthest point. `axis_to_flow_deg` is 90 for an upright pipe and 30 for one swept aft to 30° from the surface.

| `section` | `end` | `axis_to_flow_deg` | Fig. 31, on freestream $q$ | $C_D$ used, on $q_{eff}$ |
|---|---|---|---|---|
| `round` | `square` | 90 | 0.83 | 0.857 |
| `round` | `chamfer`, 45° facing aft | 90 | 0.76 | 0.785 |
| `round` | `square` | 30 | 0.47 | 0.485 |
| `elliptical`, about 2:1, long axis along the flow | `square` | 90 | 0.56 | 0.578 |
| `elliptical` | `square` | 30 | 0.26 | 0.268 |

Hoerner's Fig. 31 is the NACA TN 3359 wind-tunnel data at Mach 0.5, on freestream pressure. All five values are pipes 1.00 in high in a layer of about 0.125 in, $h/\delta = 8$, so the slow air at the wall is already in them. The method applies $q_{eff}$, so it divides each by $q_{eff}/q_e$ at that height:

```math
C_D = \frac{C_{D,31}}{1 - 0.25/8} = 1.032\,C_{D,31} .
```

At $h/\delta = 8$ the method therefore returns the measured drag.

- **Separate laboratory, upright round square end only.** Closed-end cylinders on a flat plate ([Okamoto and Yagita](sources.md#protuberances-and-bodies-on-walls)), $h/w$ 2 to 4 at $Re_w$ $1.3 \cdot 10^4$, low speed and $h/\delta$ 13 to 26 in a laminar layer, measured 0.87 to 0.88 times the method. Their end is closed, not open.
- **The TN 3359 points** did not set $C_D$: they are other heights of the round pipe and, for the ellipse, other end cuts, read by eye at $h/\delta$ 4 to 7.4. They measure 1.00 to 1.23 times the method.
- **The other four shapes** have no check from a separate laboratory. The upright chamfer and the upright ellipse have none at all.
- **Hoerner's Fig. 30** also gives open pipe ends, but on the cross-section $\pi d^2/4$ and for an unstated length, so it cannot be compared. It shows only that the upright square end is level below $Re_d$ $3 \cdot 10^5$ and lower above $5 \cdot 10^5$.

**Domain.** Only the five shapes above, with $2 \le h/w \le 4$, $10^4 \le Re_w \le 3 \cdot 10^5$ and $h/\delta \ge 0.14$, on attached turbulent flow. Give the station a `flat_plate` or `smooth_wall` for the Reynolds number.

Read the estimate with these limits:

- **Height over the layer.** The tests ran at $h/\delta$ 4 to 8. Below $h/\delta = 4$ the method relies on the plate pressure law, and the row says so. TN 3359 gives the layer as about 0.125 in; a layer half as thick again would raise $C_D$ by 1.6%.
- **Reynolds number.** These shapes were tested near $10^5$ only, and the upright square end also has the check at $1.3 \cdot 10^4$. The range above is wider than the tests.
- **Mach.** Above 0.5 upright pipes measured more: on freestream pressure, about 0.90 at Mach 0.7 for the round square end (0.83 at Mach 0.5) and 0.64 for the ellipse (0.56). That is not priced.
- **No interpolation between angles.** A round pipe leaning 60° from the surface still measures 0.75 to 0.80 on freestream pressure (TN 3359 Figs. 10f and 10g). A straight line between the 90° and 30° values would give 0.65.
- **Not priced:** a cut facing forward, any flow through the pipe ([`cooling_stream`](#systems)), and interference with the parent body. A streamlined mast is a [`strut`](#generic-shapes-for-fittings).

**Example.** A round square-ended pipe 25 mm across and 75 mm high on the `fuselage` station of [`aircraft_inventory.yaml`](../../cases/aircraft_inventory.yaml), with $S_{ref} = 60\ \mathrm{m^2}$, gives 14.86 cm², 0.248 counts, upright, and 8.42 cm², 0.140 counts, swept to 30°.

## Surfaces and transition

**Finish patch.** A supplied local friction difference at fixed transition, on attached turbulent flow:

```math
D_1 = q_e\,A_{wet}\,\left(C_{f} - C_{f,0}\right) p .
```

**Rough wall.** The same form, with both friction coefficients from the rough-wall closure in [flow and atmosphere](flow.md#rough-wall).

**Transition strip.** A uniform rectangular strip with clean transition at $x_c$, as a chord fraction. Trip $k$ sits at $x_{t,k}$ and disturbs the span band $[\eta_{0,k}, \eta_{1,k}]$, a fraction of the strip width. Its footprint is the rectangle from $x_{t,k}$ to $x_c$ across that band. The lost laminar fraction is the area of the union of the footprints. At each span station the earliest covering trip sets the disturbed front:

```math
x_1(\eta) = \min\left(x_c,\ \min_{k:\ \eta_{0,k} \le \eta \le \eta_{1,k}} x_{t,k}\right), \qquad
D_1 = q_e\,A_{strip}\,\Delta C_f\,p \int_0^1 \left(x_c - x_1(\eta)\right) d\eta .
```

The integral is exact: between consecutive band edges the covering set is constant. Overlapping footprints count once, a trip behind another footprint adds nothing, and a trip aft of $x_c$ costs nothing. With every band at $[0, 1]$ this is the earliest trip, as in `transition_strip_v1`.

![A strip with clean transition at 0.45 of chord and four trips. The shaded union of the footprints is the lost laminar area, 0.2125 of the strip; the footprints summed give 0.2325. The trip aft of clean transition costs nothing.](../figures/transition_footprint.svg)

The baseline transition must be known. A fully turbulent baseline requires $x_c = 0$. Put all trips on one strip in one row. Under the uniform-strip assumption a span fraction is an area fraction. The band is supplied: ExDrag applies no wedge spreading angle, so include any spread of a turbulent wedge in the band, or split a tapered strip into strips of nearly uniform chord.

## Systems

**Cooling stream.** Uniform capture from the freestream to a prescribed exit state (Brelje et al., §2.6 Eq. 22, unity gross-force factor):

```math
D_1 = \dot m\,\left(V_\infty - V_{exit,x}\right) - \left(p_{exit} - p_\infty\right) A_{exit}\, n_x .
```

Losses used to derive the exit state are already in it. External nacelle drag, heat balance, fan power and nonuniform propwash are separate effects. A closed, pressurized exit with $\dot m = 0$ is refused. Each circuit has exactly one row.

**Installed drag area.** A supplied, signed increment relative to freestream, with no local scaling:

```math
D_1 = q_\infty\,\Delta f .
```

Use `covers` to list the keys a combined increment represents.

**Leaks.** ExDrag has no leak method; [the guide](../guide/aircraft-inventory.md#leaks) says how to enter one. Where outside pressure drives air in and out through flush openings, Hoerner (XIII p. 13-5, Eqs. 4 and 5) gives the largest possible drag, losing both the inlet and the outlet momentum:

```math
\frac{D_{max}}{q_\infty S} = 2 \sqrt{\frac{p_{in} - p_{out}}{q_\infty}}
```

$S$ is the area of the inlet or the outlet openings, whichever is smaller, and $p_{in}$ and $p_{out}$ are the static pressures outside them. For 10 cm² and a pressure coefficient difference of 0.1, $D_{max}/q_\infty$ is 6.3 cm².

- It is a bound, not an estimate. Hoerner says the factor 2 is too large where boundary-layer air is drawn in, and suggests less than 1 for scattered openings in a skin.
- It has no check against data held back from it.

## Adding a method

The steps are in [contributing](../../CONTRIBUTING.md#add-a-geometry-or-correlation). Add the new method to the [summary](#summary) table.

## Sources

Every source, with its pages, figures, role and reading uncertainty, is in the [source register](sources.md). Read it before using these values for release.
