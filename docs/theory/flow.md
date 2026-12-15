# Flow and atmosphere

[Docs](../README.md) · [Methods](methods.md) · [Force accounting](accounting.md)

Every method acts on a **station**: the local edge pressure, flow state and boundary-layer thickness upstream of a feature. This page defines how the freestream is resolved from a flight condition, how a station gets its thickness, and the rough-wall closure. The code is in `exdrag/conditions.py`, `exdrag/boundary_layer.py`, `exdrag/roughness.py` and `exdrag/studies/local_flow.py`.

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

An undeclared input leaves its result null and is listed under `undeclared_conditions`. ExDrag has no trim or power solver. Elevator, power, rpm and cooling schedule are recorded so matched comparisons can check them.

## Station thickness

Methods need a thickness on a known definition. A station supplies it in one of three ways:

| Station input | Thickness used |
|---|---|
| Measured `thickness_m` with `thickness_definition` | As supplied |
| `flat_plate` (x, $U_e$, ρ, μ) | Analytic $\delta_{99}$, or the power-law edge where the method needs it |
| A supplied velocity profile, in a flow study | $\delta_{99}$ interpolated from the samples |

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

## Limits

- All boundary-layer models are incompressible and zero-pressure-gradient. A nonzero $dp/ds$ on a supplied profile is recorded with an applicability statement but not used.
- Separated, strongly curved or laminar regions need their own analysis. A thickness-based method refuses any state other than attached turbulent.
- Station proxies in studies scale freestream speed by a fixed ratio. They are planning assumptions, not local-flow predictions.

## References

- Blasius plate and one-fifth-power turbulent plate: standard results. See, for example, Cimbala, [turbulent flat-plate notes](https://www.me.psu.edu/cimbala/me320web_Spring_2015/pdf/Flat_plate_turbulent_BL.pdf).
- Flack, K. A. and Schultz, M. P., [Review of hydraulic roughness scales](https://usna.edu/NAOE/_files/documents/Faculty/schultz/Flack%2C%20Schultz%20-%20Hydraulic%20Roughness%20Scales%2C%202010.pdf), *J. Fluids Eng.* 132, 2010, Eq. 27.
- Chung, D., Hutchins, N., Schultz, M. P. and Flack, K. A., [Predicting the drag of rough surfaces](https://usna.edu/NAOE/_files/documents/Faculty/schultz/papers_updated2025/Chung%2C_Hutchins%2C_Schultz___Flack_ARFM_2021.pdf), *Annu. Rev. Fluid Mech.* 53, 2021, §2.2.2.
- NACA TN 695 and Hoerner (1965) for the pressure laws: see [sources](sources.md).
