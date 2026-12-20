# Flow and atmosphere

[Docs](../README.md) · [Methods](methods.md) · [Force accounting](accounting.md)

Every method acts on a **station**: the local edge pressure, flow state and boundary-layer thickness upstream of a feature. This page defines how the freestream is resolved from a flight condition, how a station gets its thickness, how a CFD profile is reduced, and the rough-wall closure. The code is in `exdrag/conditions.py`, `exdrag/boundary_layer.py`, `exdrag/profiles.py`, `exdrag/roughness.py` and `exdrag/studies/local_flow.py`.

## Flight condition

A study declares an operating point with pressure altitude $h$ in feet, true airspeed in knots and an optional ISA temperature offset $\Delta T$. ExDrag resolves it in the standard troposphere, $`0 \le h \le 11\,\text{km}`$:

```math
T_{std} = 288.15 - 0.0065\,h, \qquad
p = 101325\left(\frac{T_{std}}{288.15}\right)^{g_0/(0.0065\,R)}, \qquad
T = T_{std} + \Delta T,
```

```math
\rho = \frac{p}{R\,T}, \qquad
\mu = \frac{1.458\times10^{-6}\,T^{3/2}}{T + 110.4}, \qquad
M = \frac{V}{\sqrt{\gamma R T}}, \qquad
q_\infty = \tfrac12 \rho V^2 ,
```

with $h$ in metres, $R = 287.05287$ J/(kg·K), $g_0 = 9.80665$ m/s² and $\gamma = 1.4$. The offset changes temperature at fixed pressure, so density and viscosity move and $q_\infty$ follows.

A case's `q_inf_Pa` and `V_inf_m_s` must reproduce the declared condition to a relative $10^{-4}$, or the case is rejected. The methods see only the resolved SI freestream.

**Derived state.** When the optional fields are declared, the report also gives

```math
L = m\,g_0\,\frac{L}{W}, \qquad
C_L = \frac{L}{q_\infty S_{ref}}, \qquad
Re_{ref} = \frac{\rho V c_{ref}}{\mu}.
```

An undeclared input leaves its result null and is listed under `undeclared_conditions`. ExDrag has no trim or power solver. Attitude, CG, flap and elevator settings, each propeller's power and rpm, and the cooling schedule are recorded so matched comparisons can check them.

## Station thickness

Methods need a thickness on a known definition. A station supplies it in one of four ways:

| Station input | Thickness used |
|---|---|
| Measured `thickness_m` with `thickness_definition` | As supplied |
| `flat_plate` (x, $U_e$, ρ, μ) | Analytic $\delta_{99}$, or the power-law edge where the method needs it |
| A supplied velocity profile, in a flow study | $\delta_{99}$ interpolated from the samples |
| An extracted CFD line, in a flow study | $\delta_{99}$ from the [reconstructed inviscid velocity](#extracted-cfd-profiles) |

Plate and smooth-wall inputs must reproduce the station's $q_e = \tfrac12\rho U_e^2$ to 0.1%.

| Definition | Meaning |
|---|---|
| `delta99` | Height where $`u = 0.99\,U_e`$ |
| `one_seventh_power_edge` | Edge $\delta_e$ of $u/U_e = (y/\delta_e)^{1/7}$, with $`\delta_{99} = 0.99^7\,\delta_e \approx 0.932\,\delta_e`$ |
| `historical_power_law_edge` | A historical source's power-law edge, entered as published |

The TN 695 methods use the power-law edge. A measured `delta99` is converted by $\delta_e = \delta_{99}/0.99^7$. All other thickness methods use the supplied value or the analytic $\delta_{99}$ directly. Check the source's own definition before entering a measured thickness.

![Left: one-seventh-power velocity profile with an immersed feature. Right: the two local pressure laws against h/δ.](../figures/immersion.svg)

The two pressure laws used for immersed features, as fractions of edge pressure:

```math
\frac{q(h)}{q_e} = \left(\frac{h}{\delta_e}\right)^{2/7} \quad\text{(TN 695, at the feature top)}, \qquad
\frac{q_{eff}}{q_e} = 0.75\left(\frac{h}{\delta}\right)^{1/3} \quad\text{(Hoerner, Ch. V Eqs. 9–10)}.
```

## Flat plate

A smooth, incompressible, zero-pressure-gradient plate with $x$ measured from the effective origin of the chosen regime:

```math
Re_x = \frac{\rho U_e x}{\mu}, \qquad \tau_w = q_e\,C_f, \qquad u_\tau = \sqrt{\tau_w/\rho}.
```

| Regime | Thickness | Friction | Range |
|---|---|---|---|
| Laminar (Blasius) | $`(\delta_{99},\ \delta^*,\ \theta) = (4.91,\ 1.7208,\ 0.664)\,x\,Re_x^{-1/2}`$ | $`C_f = 0.664\,Re_x^{-1/2}`$ | any $Re_x > 0$ |
| Turbulent | $`\theta = 0.037\,x\,Re_x^{-1/5}`$ | $`C_f = 0.0592\,Re_x^{-1/5}`$ | $5\times10^5 \le Re_x \le 10^7$ |

The turbulent plate takes its profile as $u/U_e = (y/\delta_e)^{1/7}$, which integrates to

```math
\theta = \tfrac{7}{72}\,\delta_e, \qquad \delta^* = \tfrac18\,\delta_e, \qquad \delta_{99} = 0.99^7\,\delta_e .
```

![Local skin friction of the laminar and turbulent plate models over their implemented Reynolds-number ranges.](../figures/flat_plate.svg)

## Supplied velocity profiles

A flow study can supply a wall-normal profile $(y_j, u_j)$ from CFD or measurement. The samples are treated as piecewise linear in $\hat u = u/U_e$. With $a_j = \hat u_j$, $b_j = \hat u_{j+1}$ and $\Delta y_j = y_{j+1} - y_j$:

```math
\delta^* = \sum_j \Delta y_j\left(1 - \frac{a_j+b_j}{2}\right), \qquad
\theta = \sum_j \Delta y_j\left(\frac{a_j+b_j}{2} - \frac{a_j^2 + a_j b_j + b_j^2}{3}\right),
```

which are the exact integrals of $1-\hat u$ and $\hat u(1-\hat u)$ over linear segments. $\delta_{99}$ is the first linear crossing of $\hat u = 0.99$ from the wall. The station receives $q_e = \tfrac12 \rho U_e^2$ and $\delta_{99}$. The diagnostics table also reports

```math
H = \frac{\delta^*}{\theta}, \qquad Re_\theta = \frac{\rho U_e \theta}{\mu}, \qquad C_f = \frac{\tau_w}{q_e}\ \text{(when a smooth-wall shear is supplied)}.
```

The profile must be attached and turbulent, end at $U_e$ and bracket the 99% point with interior samples. See [studies](../guide/studies.md#supplying-a-velocity-profile) for the input rules.

## Extracted CFD profiles

A line extracted from a CFD solution rarely ends at a clean plateau. Over a curved surface or in a slipstream, the outer speed changes with height, so the speed where the profile flattens is not an edge. `exdrag/profiles.py` compares the extracted velocity with the velocity the flow would have without viscosity, reconstructed from static pressure, which viscosity hardly changes across the layer. This follows Griffin, Fu and Moin (2021).

![Extracted velocity and reconstructed inviscid velocity against height, with the two edge estimates.](../figures/profile_edge.svg)

**Incompressible reconstruction** (Griffin et al., Eq. 11), with $P_o = P + \tfrac12\rho(u^2+v^2)$:

```math
U_I(y) = \sqrt{\frac{2}{\rho}\Big(P_{o,ref} - P(y)\Big) - v(y)^2}, \qquad P_{o,ref} = \max_y P_o .
```

**Compressible reconstruction** (ExDrag closure). Take the sample $r$ of maximum total pressure, $`P_t = P\,(1 + \tfrac{\gamma-1}{2}M^2)^{\gamma/(\gamma-1)}`$, and expand isentropically from it:

```math
U_I(y)^2 = 2\left(h_{o,r} - h_r\left(\frac{P(y)}{P_r}\right)^{(\gamma-1)/\gamma}\right) - v(y)^2, \qquad
h = \frac{\gamma}{\gamma-1}\frac{P}{\rho}, \quad h_o = h + \tfrac12(u^2+v^2).
```

This reduces to Bernoulli at low Mach number and, like Eq. 11, depends only on $P$ and $v$ inside the layer. Griffin et al. (Appendix D) write $U_I^2 = 2(h_{o,ref} - h(y)) - v^2$ with $h$ "the sensible enthalpy", listed with $P(y)$ and $V(y)$ as profile inputs, and state no isentropic relation. Read literally, with the profile's own $h(y)$, viscous heating raises $h$ inside the layer, and on an adiabatic wall with recovery factor 0.89 that form puts the edge at $`0.59\,\delta_{99}`$. The paper does not specify the reference state for either compressible form.

**Edge.** Searching from the wall outward (Griffin et al., Eq. 9):

```math
\frac{u}{U_I}\bigg|_{y=\delta_{99}} = 0.99, \qquad U_e = U_I(\delta_{99}), \qquad \rho_e = \rho_I(\delta_{99}), \qquad q_e = \tfrac12\rho_e U_e^2 .
```

The edge state is inviscid. $\rho_I$ is the constant density in the incompressible case, and $\rho_r (P/P_r)^{1/\gamma}$ in the compressible one, so a thermal layer thicker than the velocity layer does not bias $q_e$. Taking $U_e$ from $U_I$, which the paper allows, keeps ExDrag's meaning of `delta99`: $`u = 0.99\,U_e`$ at the edge. In a uniform outer flow this gives the familiar $`\delta_{99} = 0.99^7\,\delta_e`$ of a one-seventh profile.

**Integral thicknesses** (ExDrag choice; the paper defines none). Density weighted and truncated at the edge, with $f = \rho u/(\rho_e U_e)$:

```math
\delta^* = \int_0^{\delta_{99}} (1 - f)\,dy, \qquad \theta = \int_0^{\delta_{99}} f\left(1 - \frac{u}{U_e}\right) dy .
```

They are evaluated exactly for piecewise-linear $u$ and $\rho$. Truncation drops about 0.3% of $\delta^*$ on a one-seventh profile. These values are diagnostics; the methods use $\delta_{99}$, $q_e$ and the wall shear.

### Quality checks

| Check | Rule | Outcome |
|---|---|---|
| Separation | $\tau_w \le 0$, or $u < 0$ anywhere | Rejected |
| No edge | $u/U_I$ never reaches 0.99 | Rejected |
| Ambiguous edge | $u/U_I$ falls below 0.98 after the edge. Without pressure: $u$ overshoots the top speed by over 1%. | Rejected |
| Under-resolved | Fewer than 10 samples inside the layer | Rejected |
| Short profile | Profile top below $`1.2\,\delta_{99}`$ | Rejected |
| Edge agreement | $\lvert\delta_{outer} - \delta_{99}\rvert/\delta_{99}$, with $\delta_{outer}$ the 0.99 crossing of the top speed | Rejected above the user's `max_edge_disagreement` |
| Edge stability | $`\lvert\delta_{99}^{0.75} - \delta_{99}\rvert/\delta_{99}`$, with $`\delta_{99}^{0.75}`$ from the samples up to 0.75 of the profile top | Rejected above the user's `max_edge_shift`, when the cut profile is rejected, or when it would end below $`1.2\,\delta_{99}`$ (profile top below $`1.6\,\delta_{99}`$) |
| Mesh dependence | Largest relative change in $\delta_{99}$, $\theta$ and $C_f$ from fine to coarse mesh | Rejected above the user's `max_mesh_difference` |
| Interpolation | Largest relative change in $\delta_{99}$, $\delta^*$, $\theta$ at half resolution, divided by $2^2-1$ | Reported |

Mesh dependence is also reported in drag. The flow study prices each phase twice, with every line taken from its fine and from its coarse mesh, and reports the change in counts per effect and per phase. See [studies](../guide/studies.md#supplying-an-extracted-cfd-line).

Without static pressure only the outer-velocity edge is available. The station reports `edge_method: outer_only`, and the agreement check is not made. On the curved-flow figure above that edge lands at $`3.1\,\delta_{99}`$.

Edge stability tests the assumption the reconstruction rests on: total pressure uniform outside the layer. A line that ends inside a wake, another body's layer or a slipstream takes its reference total pressure from the line top, so its edge moves with the line end; in uniform outer flow the cut changes nothing. A line that runs on through a non-uniform region into uniform flow again is stable and can still be wrong, so the check does not replace choosing where to sample.

Three synthetic one-seventh lines, each ending at 2.68, 4.29 and 6.44 $\delta_{99}$ (`test_synthetic_lines_quoted_in_the_quality_checks` in `tests/test_profiles.py`):

| Outer flow | $\delta_{99}$ / true | Edge disagreement | Edge shift |
|---|---|---|---|
| Uniform | 1.00, 1.00, 1.00 | 0, 0, 0 | 0, 0, 0 |
| Speed rising with height, total pressure uniform (curved surface) | 1.00, 1.00, 1.00 | 1.60, 3.19, 5.32 | 0, 0, 0 |
| Speed rising 0.5 % per $\delta_e$ above the layer at constant static pressure (total pressure rising, as in a slipstream) | 1.05, 2.11, 4.24 | 0, 0, 0 | 0.022, 0.49, too short to test |

Edge disagreement rejects the good curved-flow line and passes the wrong one at any length. Edge stability does the reverse, except on the shortest wrong line, which moves 2 % and is 5 % off. No synthetic case sets the limit: `max_edge_shift` is the study's choice, and validation on real solutions is still open.

The 10-sample, $`1.2\,\delta_{99}`$, 0.98 and 0.75 limits are ExDrag screening guards, set in `exdrag/profiles.py`. A rejected station falls back to a named flat plate, or every method on it is unresolved with the reason in the ledger note.

## Rough wall

**Equivalent sand-grain height.** Enter a measured $k_s$, or the RMS height and elevation skewness for the Flack–Schultz (2010) fully rough correlation:

```math
k_s = 4.43\,k_{rms}\,(1 + Sk)^{1.37}, \qquad Sk > -1.
```

**Friction shift.** At fixed edge speed and outer scale, the rough-wall friction velocity ratio $r = u_\tau/U_e$ solves

```math
\frac{1}{r} - \frac{1}{r_0} + \Delta U^+(r) = 0, \qquad
r_0 = \sqrt{C_{f,0}/2},
```

```math
\Delta U^+ = \frac{1}{\kappa}\ln\!\left(1 + e^{\kappa(A - B_s)}\,k_s^+\right), \qquad
k_s^+ = \frac{k_s U_e r}{\nu}, \qquad \kappa = 0.4,\ A = 5,\ B_s = 8.5 .
```

The log shift matches the fully rough sand-grain asymptote. The ratio is bracketed between $r_0$ and 0.1 and solved by bisection, giving $C_f = 2r^2$. The increment is taken against a baseline roughness at the same station:

```math
D_1 = q_e\,A_{wet}\,\left(C_f(k_s) - C_f(k_{s,baseline})\right)\,p .
```

The screen requires attached turbulent flow and $0 \le k_s/\delta_{99} \le 0.02$. The smooth $C_{f,0}$ comes from the turbulent plate or a supplied smooth-wall shear $\tau_w/q_e$. It is a local equilibrium patch estimate. A coating's transitional-roughness response, a texture change along a streamline and any effect on laminar transition need separate evidence.

![Percentage increase in local friction against equivalent sand-grain height at the example cowl station.](../figures/rough_wall.svg)

**Onset regime.** The shift above is the Colebrook form: roughness acts at every $k_s^+ > 0$, so friction rises gradually from a smooth wall (Chung et al. 2021, §2.2.1). Nikuradse's uniform sand is instead hydraulically smooth below $k_s^+ = 5$ and transitionally rough for $5 < k_s^+ < 70$. Other surfaces depart from smooth anywhere between $k_s^+ = 1.4$ (commercial steel pipe) and 15 (packed sphere bed) (Flack and Schultz 2010, p. 041203-3). Which applies to a given coating is unknown until it is measured.

Because finishes like the example's sit below 5 ([ATR-scale example](../examples/atr42-inventory.md#onset-regime)), every `rough_wall` row also carries a **critical-onset** alternative. With the smooth-wall friction velocity,

```math
k_{s,0}^+ = \frac{k_s U_e r_0}{\nu}, \qquad
D_{1,\,crit} = \begin{cases} 0 & k_{s,0}^+ < 5 \text{ for both } k_s \text{ and } k_{s,baseline} \\ \text{not available} & \text{otherwise.} \end{cases}
```

No sourced transitional curve is used above onset, so the alternative is null there rather than a guess. It is a comparison only. It never enters a priced subtotal. It appears as `critical_onset_force_N` and `critical_onset_counts` in the ledger and as `critical_onset_subtotal` in the report. The ledger note states both smooth-wall $k_s^+$ values. Onset is set by `CRITICAL_ONSET_KS_PLUS` in `exdrag/roughness.py`.

## Limits

- The plate and roughness models are incompressible and zero-pressure-gradient. A nonzero $dp/ds$ on a supplied profile is recorded with an applicability statement but not used. Only the extracted-profile edge and thicknesses account for compressibility and outer-flow gradients.
- Separated, strongly curved or laminar regions need their own analysis. A thickness-based method refuses any state other than attached turbulent.
- Station proxies in studies scale freestream speed by a fixed ratio. They are planning assumptions, not local-flow predictions.
- The reconstruction assumes total pressure is uniform outside the layer. In a propeller slipstream or behind a shock it is not, and the maximum-total-pressure reference can sit in the slipstream core rather than at the local edge. Check such stations with the [edge-stability limit](#extracted-cfd-profiles) and a second mesh.

## References

- Blasius plate and one-fifth-power turbulent plate: standard results. See, for example, Cimbala, [turbulent flat-plate notes](https://www.me.psu.edu/cimbala/me320web_Spring_2015/pdf/Flat_plate_turbulent_BL.pdf).
- Griffin, K. P., Fu, L. and Moin, P., [General method for determining the boundary layer thickness in nonequilibrium flows](https://arxiv.org/abs/2010.14656), *Phys. Rev. Fluids* 6, 024608, 2021. Eqs. 9 and 11, Appendix D.
- Flack, K. A. and Schultz, M. P., [Review of hydraulic roughness scales](https://usna.edu/NAOE/_files/documents/Faculty/schultz/Flack%2C%20Schultz%20-%20Hydraulic%20Roughness%20Scales%2C%202010.pdf), *J. Fluids Eng.* 132, 2010, Eq. 27.
- Chung, D., Hutchins, N., Schultz, M. P. and Flack, K. A., [Predicting the drag of rough surfaces](https://usna.edu/NAOE/_files/documents/Faculty/schultz/papers_updated2025/Chung%2C_Hutchins%2C_Schultz___Flack_ARFM_2021.pdf), *Annu. Rev. Fluid Mech.* 53, 2021, §2.2.2.
- NACA TN 695 and Hoerner (1965) for the pressure laws: see [sources](sources.md).
