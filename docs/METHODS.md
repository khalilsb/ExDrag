# Calculation methods and limits

[Project guide](../README.md) · [Case format](CASE_FORMAT.md) · [Evidence and validation](VALIDATION.md)

## Implemented scope

| Geometry type | Model and restrictions |
|---|---|
| plain_lap | NACA TN 695 pp. 15–16. Plain transverse aft lap within intended contour. C = 0.20 on hL, q at the top from a one-seventh-power profile. |
| brazier_head | TN 695 C = 0.32 on individual head frontal area at the top pressure. Assumes independent immersed heads. |
| sheet_joint | [Hoerner V Fig. 10](HOERNER.md), c/d/e/g printed values. Positive transverse sheet thickness, matching profile, attached turbulence and h < δ. |
| forward_joint | Hoerner V Fig. 10 c/g sharp sheet joint screen only. Approximate C = 0.4 on hL with effective q. Confirm the illustrated shape before applying. |
| groove | Hoerner V Figs. 20–21. Blind flush transverse rectangular groove. Deep d/e > 0.7 uses C ≈ 0.014 on width × length. Shallow e/d > 7 uses C ≈ 0.29 on depth × length. Use the corresponding width or depth for effective pressure. |
| step_curve | User data at fixed flow and shape, C on frontal area and edge pressure against positive h/δ. See the synthetic interpolation case. |
| groove_curve | User data at fixed e/δ, C on opening area and edge pressure against d/e. See below. |
| cavity_curve | Supplied edge-pressure coefficients on πD²/4 for a sharp circular blind cavity with vertical walls and flat bottom. Linearly interpolate depth/D at the matched D/δ. |
| rough_wall | Local equilibrium rough-wall increment on wetted area. Requires a turbulent analytic station. |
| finish_patch | Differential turbulent skin friction using supplied local coefficients and wetted area. No assumed conversion of Ra to sand grain height. |
| transition_strip | Prescribed clean and disturbed transition on a rectangular, uniform strip. Full strip area × loss of chord fraction × ΔCf × edge q. Combine all full-width trips on the same strip in one row. |
| cooling_stream | Given uniform upstream and exit states, D = mdot (V∞ − Vexit,x) − (pexit − p∞) Aexit nx. Include each circuit once. External drag, heat balance, fan power and nonuniform propwash are separate. |
| installed_area | Supplied signed incremental drag area relative to freestream, per item. No further local pressure scaling. |
| unmodeled | Explicit pending item or external owner. |

The sheet-joint and asymptotic groove methods use qeff/qedge = 0.75 (size/δ)^(1/3) and stay labeled as screening estimates. The groove implementation deliberately requires the figure caption's approximate size/δ of 0.06 within numerical tolerance. This is a conservative software restriction. A separate long-slot guard L/e > 8 is adopted for both groove paths. No interpolation between Hoerner limits is assumed. Laminar, separated and oblique joint flows require further evidence. The caller must match flow regime, Mach, Reynolds number and thickness convention to source data.

### Using measured groove data

For the regional case's unresolved recess, the width is 0.003 m and δ is 0.010 m. Obtain a matched transverse curve at e/δ = 0.30. Set `type: groove_curve` on that geometry, retain its existing dimensions and add `width_over_delta`, increasing `depth_over_width` samples, corresponding `cd_edge` values, `source` and `matched_conditions: true`. Supply ΔD/(qedge e L), with e measured in the flow direction. The test `test_measured_gap_adapter` demonstrates this with synthetic numbers. Curves interpolate linearly within measured bounds and never extrapolate. Verify that a source's q and area definitions agree before importing it.

## Sources

- [NACA TN 695](https://ntrs.nasa.gov/citations/19930081552) provides the lap and rivet coefficients. [NACA TM 1299](https://ntrs.nasa.gov/citations/19930093931) documents separate pressure bases and groove behavior.
- S. F. Hoerner, [Fluid-Dynamic Drag](https://search.worldcat.org/oclc/518197), 1965, Chapter V, equations 9–10 and Figs. 10, 20–21. These historical limits are approximate. Verify the original charts for engineering release.
- [Brelje et al., OpenConcept thermal management](https://openmdao.org/pubs/NATO_AVT-323-22_Brelje.pdf), §2.6, Eq. 22 with unity gross-force factor and prescribed losses reflected in the outlet state.

### Background review

A. D. Young and J. H. Paterson, [*Aircraft Excrescence Drag*](https://ntrl.ntis.gov/NTRL/dashboard/searchResults/titleDetail/ADA106030.xhtml), edited by J. Lloyd Jones, AGARDograph No. 264 (AGARD-AG-264), July 1981. [NASA entry N82-10020](https://ntrs.nasa.gov/api/citations/19820013264/downloads/19820013264.pdf#page=34) records the publication month and ISBN 92-835-1392-4.

The review relates excrescence drag to boundary-layer characteristics. Only the bibliographic records and abstract have been checked for ExDrag. No solver coefficient or ATR geometry is attributed to this source.

## Roughness and transition

For `rough_wall` geometry, enter measured `ks_m` or supply both RMS height and skewness. The estimate uses Flack–Schultz Eq. 27 for the fully rough equivalent height. Transitionally rough friction uses a Colebrook-type log shift calibrated to the sand-grain asymptote at fixed outer scale. The implicit solver updates friction velocity in ks+ and evaluates the difference from `baseline_ks_m`. This is an equilibrium patch screen for surfaces with ks/δ99 ≤ 0.02. Texture-specific transitional behavior, texture change along a streamline, and effects on laminar transition require separate evidence. [Flack and Schultz (2010), Eq. 27](https://usna.edu/NAOE/_files/documents/Faculty/schultz/Flack%2C%20Schultz%20-%20Hydraulic%20Roughness%20Scales%2C%202010.pdf) · [Chung et al. (2021), §2.2.2](https://usna.edu/NAOE/_files/documents/Faculty/schultz/papers_updated2025/Chung%2C_Hutchins%2C_Schultz___Flack_ARFM_2021.pdf).


The code estimates $k_s=4.43 k_{rms}(1+Sk)^{1.37}$ when RMS and skewness are provided. It solves for $r=u_\tau/U_e$ using $1/r-1/r_0+\Delta U^+=0$, with $r_0=\sqrt{C_{f,0}/2}$ and

$$
\Delta U^+ = \frac{\ln(1+\exp[-3.5\kappa] k_s^+)}{\kappa},\qquad
k_s^+=\frac{k_s U_e r}{\nu},\qquad \kappa=0.4.
$$

The log shift is an engineering closure. The estimated $k_s$ alone cannot establish a coating's transitional response. The implementation brackets $r$ between $r_0$ and 0.1 and computes $C_f=2r^2$. A change in sign of $C_{f,actual}-C_{f,baseline}$ changes the sign of the increment. Measure the relevant texture and check the friction response before targeting manufacturing tolerances.

For prescribed transition, split the surface into strips over which the same trips and flow apply. The disturbed fraction is the clean transition coordinate minus the earliest of the clean transition and specified trips. A fully turbulent datum has zero initial laminar fraction. A strip represents a full-width disturbance. Partial-width wedges require subdivision and a consistent physical footprint.

## Boundary layers and reference pressure

The [local-flow study](LOCAL_FLOW.md) adds phase-specific station inputs and upstream profile reduction. The rough-wall calculation can use a documented smooth-wall shear at a supplied turbulent station. It takes the smooth coefficient from shear divided by edge pressure and uses the supplied 99% thickness in the existing equilibrium closure.

For either plate model, $Re_x=\rho U_e x/\mu$, $\tau_w=q_e C_{f,x}$ from the plate state and $u_\tau=\sqrt{\tau_w/\rho}$. The input speed and density must reproduce station pressure within 0.1%. Choose the regime explicitly. Both models assume an attached incompressible zero-pressure-gradient plate with a specified effective origin.

| Regime | Thickness and friction |
|---|---|
| Laminar Blasius | $(\delta_{99},\delta^*,\theta)=(4.91,1.7208,0.664)x/\sqrt{Re_x}$ and $C_{f,x}=0.664/\sqrt{Re_x}$ |
| Turbulent plate | $\theta=0.037x Re_x^{-1/5}$ and $C_{f,x}=0.0592 Re_x^{-1/5}$. Implementation range $5\times10^5\le Re_x\le10^7$. |

The turbulent profile $u/U_e=(y/\delta_e)^{1/7}$ gives $\delta_e=72\theta/7$, $\delta^*=\delta_e/8$ and $\delta_{99}=0.99^7\delta_e$. See the [flat-plate notes](https://www.me.psu.edu/cimbala/me320web_Spring_2015/pdf/Flat_plate_turbulent_BL.pdf) for context.

- TN 695 uses $q(h)=q_e(h/\delta_e)^{2/7}$. Measured stations need `velocity_profile: one_seventh_power`. Enter `delta99` for the 99% point, or `one_seventh_power_edge` or `historical_power_law_edge` for the full edge. The TN path converts 99% thickness to the full edge before evaluating $q(h)$.
- Other thickness-based methods use the specified measured value directly or analytic $\delta_{99}$. Confirm the exact source definition. An unsupported thickness name yields an unresolved row. A pressure profile from a separated or strongly curved region needs separate analysis.
- Tabulated methods require matched conditions, increasing independent variables, equal array lengths and nonnegative coefficients. Only linear interpolation within the input interval is available, with numerical tolerance for endpoint roundoff. Groove and cavity diameter or width ratios must match the supplied ratio to relative tolerance $10^{-6}$.

## Aircraft normalization

Use $D_i=N_i q_i A_i C_i p_i$ for local coefficient methods, where $p_i$ is the specified drag projection. The cooling method already returns axial force. The installed area method returns $q_\infty\Delta f$. Sum the signed forces of evaluated additions. Divide by $q_\infty$ for drag area and by $q_\infty S_{ref}$ for aircraft coefficient. Multiply the coefficient by 10,000 for counts.

The stream method assumes uniform capture from freestream to a prescribed outlet state. A circuit in a propeller wake or ingesting a developed boundary layer needs a consistent control-volume calculation. Include the resulting external and stream forces exactly once. Pressure-loss work used to derive an exit state is already reflected in the stream balance.
