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
| `groove`, deep | `hoerner_groove_20_v1` | $q_{eff}(e)$ | $eL$ | 0.014 | Hoerner V Fig. 20 |
| `groove`, shallow | `hoerner_groove_21_v1` | $q_{eff}(d)$ | $dL$ | 0.29 | Hoerner V Fig. 21 |
| `step_curve` | `step_curve_v1` | $q_e$ | $\lvert h\rvert L$ | supplied $C(h/\delta)$ | user data |
| `groove_curve` | `groove_curve_v1` | $q_e$ | $eL$ | supplied $C(d/e)$ | user data |
| `cavity_curve` | `cavity_curve_v1` | $q_e$ | $\pi D^2/4$ | supplied $C(d/D)$ | user data |
| `wall_body`, square plate | `hoerner_wall_body_v1` | $q_{eff}(h)$, below or above $\delta$ | $h^2$ | 1.16 | Hoerner VIII Fig. 7 |
| `wall_body`, supplied | `hoerner_wall_body_v1` | $q_{eff}(h)$, below or above $\delta$ | frontal area | supplied $c_{D\bullet}$ | user data |
| `finish_patch` | `finish_delta_v1` | $q_e$ | wetted area | $C_{f} - C_{f,0}$ | user data |
| `rough_wall` | `rough_wall_v1` | $q_e$ | wetted area | $C_f(k_s) - C_f(k_{s,0})$ | [flow](flow.md#rough-wall) |
| `transition_strip` | `transition_strip_v2` | $q_e$ | lost laminar area | $\Delta C_f$ | user data |
| `cooling_stream` | `cooling_stream_v1` | — | — | control volume | Brelje et al. |
| `installed_area` | `installed_area_v1` | $q_\infty$ | — | supplied $\Delta f$ | user data |
| `unmodeled` | — | — | — | — | pending or external |

$h$ is step or sheet height, $L$ span normal to the flow, $e$ groove width in the flow direction, $d$ depth and $D$ diameter. The coefficients are stored in `exdrag/data/empirical.json` with their basis and source. `python -m exdrag --catalog` prints them.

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

This is plane-wall drag. It excludes interference with the parent body: on a fuselage a small plate gives between 0.3 and 3.9 times its free-flow coefficient of 1.17 depending on position, up to $c_{D\bullet} = 4.5$ on top of the cabin; a nacelle reaches 3 to 4; and a rod gives about 1.7 times its free-flow value (Hoerner VIII, pp. 8-9 to 8-10, Figs. 20–22). Book that interference separately, or use an `installed_area` from a matched test. Two-dimensional strips are not wall bodies: Hoerner gives $c_{D\bullet} \approx 1.25$ for them on a wall against 1.97 in free flow. Attached turbulent flow and an edge thickness are required. Compressibility is not modeled.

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

## Adding a method

1. Add the geometry record in `exdrag/schema.py`.
2. Write the method in `exdrag/methods/`, returning `coefficient(...)` or an `Estimate` with its basis, and raising `Unsupported` outside its domain.
3. Register it once in `LOCAL` in `exdrag/methods/__init__.py`, stating whether it needs an edge thickness or the power-law edge.
4. Add coefficients to `exdrag/data/empirical.json` with source and basis, and bump the catalog version.
5. Test the native result, the basis, the domain refusals and one hand-checked case. Add the method to the table above.

## Sources

- NACA TN 695, pp. 15–16, for lap and rivet coefficients. [NTRS 19930081552](https://ntrs.nasa.gov/citations/19930081552). NACA TM 1299 documents separate pressure bases and groove behavior: [NTRS 19930093931](https://ntrs.nasa.gov/citations/19930093931).
- S. F. Hoerner, *Fluid-Dynamic Drag*, 1965, Ch. V, Eqs. 9–10 and Figs. 10, 20–21; Ch. VIII, Eq. 1 and Fig. 7 (p. 8-3), Figs. 20–22 (pp. 8-9 to 8-10). Read the [source register](sources.md) before using these values for release.
- Brelje et al., [OpenConcept thermal management](https://openmdao.org/pubs/NATO_AVT-323-22_Brelje.pdf), §2.6, Eq. 22.
- Young, A. D. and Paterson, J. H., *Aircraft Excrescence Drag*, AGARDograph 264, 1981 ([NASA N82-10020](https://ntrs.nasa.gov/api/citations/19820013264/downloads/19820013264.pdf#page=34)). Background only. No solver coefficient is taken from it.
