> **Historical design study.** This document records the original research and proposals. See the [current method reference](../theory/methods.md) for implemented behavior and the [roadmap](../development/roadmap.md) for outstanding work.

# Excrescence drag for a regional hybrid-electric aircraft

**Design plan · Python · Revision 0.1**  
**Decision to support**  Where would a tighter joint, better seal, smoother finish or different cooling installation save the most cruise energy, and what penalty remains in climb?

## 1. Start with a defined baseline

Build an itemized increment to a named aircraft solution. Use force in newtons as the common quantity, then report equivalent drag area and counts. Keep a record of what is missing. Begin with attached subsonic flow, gear up and high-lift devices stowed. Use separate cases for power, cooling demand, surface condition and assumed transition. Expand to deployed configurations only as suitable evidence becomes available.

The earlier ES-30 X2 conceptual specification (TLG-HA-ES30-001, IR, §6.2.4, printed pp. 6-11 to 6-13, Fig. 6-8) describes **47 counts** as a fully burdened regional metallic-aircraft estimate. It includes cooling, drains, antennas, wipers, gutters, surface finish and joint effects. The nominal polar also uses an equivalent friction benchmark, and the report treats propeller scrubbing and trim separately. The 47 counts are a historical comparison for matched scope. They are neither a clean-airframe correction to apply automatically nor a calibration target for a new composite aircraft.

Before summing anything, record the baseline mesh and geometry revision, reference area, force surfaces, trim state, transition assumption, roughness, propeller model, inlet/exit planes, cooling state, engine deck accounting and allowances already present. If a legacy polar contains a blended allowance of unknown size, compare in parallel until the original clean datum can be reconstructed. Do not subtract 47 from a nominal polar on inference.

| Contribution | What the module owns | What can already own it |
|---|---|---|
| Local detail | Incremental pressure and shear for joints, gaps and small hardware | Detailed CFD, wind-tunnel model or installation delta |
| Finish | Increment over the same turbulent baseline for the affected surface | Rough-wall CFD or calibrated finish allowance |
| Transition | Lost laminar area relative to the named clean transition field | Free-transition CFD with defects, paired polars or a separate laminar credit model |
| Cooling exterior | Lip, scoop, door, spillage and external interference at the operating flow | Powered or flow-through CFD |
| Cooling stream | Momentum and pressure force for each independent cooling circuit | Thermal performance model or integrated CFD force balance |
| Propulsion and trim | Pass through named interfaces for final reconciliation | Engine deck, propeller installation model, performance trim solver |

Each physical effect has exactly one owner per case. A single component may have several effects. A detailed inlet lip in CFD does not establish that internal cooling drag was included. Preserve partial coverage explicitly.

## 2. Force accounting and the first hand check

For nonzero freestream dynamic pressure, use

$$
q_\infty=\tfrac12\rho_\infty V_\infty^2,\qquad
f_i=\Delta D_i/q_\infty,\qquad
\Delta C_{D,i}=f_i/S_{ref},\qquad n_i=10^4\Delta C_{D,i}.
$$

A method with coefficient $C_i$ returns $\Delta D_i=N_i q_{basis,i}A_{basis,i}C_i$ when its native output is streamwise drag. If it returns a local force vector, transform it to wind axes once. A section coefficient on chord requires integration across span. An installed aircraft delta needs no additional local pressure factor. Keep counts unrounded until presentation. At static conditions return forces, cooling feasibility and power only.

**Synthetic check.** Let $S_{ref}=60$ m², $q_\infty=5000$ Pa and $q_e=6000$ Pa. One count equals 0.006 m² or 30 N. A transverse aft-facing plain lap has $h=0.6$ mm, length 10 m and upstream turbulent thickness $\delta=10$ mm. The TN 695 estimate uses the dynamic pressure at the top of the lap, with its historical one-seventh-power velocity approximation [N1].

$$
q(h)=q_e(h/\delta)^{2/7}=2685.66\ \mathrm{Pa},\quad
D=0.20\,q(h)\,hL=3.223\ \mathrm{N}=0.1074\ \mathrm{counts}.
$$

Halving the height gives **0.0441 counts** at fixed thickness and edge flow. This is a geometry-specific historical calculation. It excludes pressure-gradient amplification and transition. A 4 m² patch losing laminar flow with a prescribed mean $\Delta C_f=0.002$ at the same $q_e$ would cost **48 N or 1.60 counts**. These independent examples show why a leading-edge tolerance deserves a transition assessment. They are not predictions for the aircraft.

## 3. Reading Hoerner as an implementation guide

Use S. F. Hoerner, *Fluid-Dynamic Drag* (1965), as a geometry and normalization reference [H]. Chapter V addresses distinct physical processes. Chapter IX treats through-flow systems. Keep a separate method identifier for each documented shape and reference convention. The accessible scan has imperfect equation and figure recognition. The numerical chart entries below are **candidates for checking against a clear original** before enabling them in production.

| Location in Hoerner | What to extract | Consequence for the code |
|---|---|---|
| V, pp. 5-1–5-5, Figs. 1–6 | Permissible grain size, equivalent sand roughness, rough-wall friction, dependence on grain form and coverage | Distinguish a smoothness screen from a friction increment. Preserve finish metrology and calibration. |
| V, pp. 5-6–5-7, Eqs. 9–10, Figs. 9–11 | Effective pressure on an immersed projection, strip shapes, sheet joints, edge finishing and open laps | Store the upstream boundary layer. Differentiate proud, recessed, chamfered, rounded and open joints. |
| V, pp. 5-7–5-9, Figs. 12–18 | Waves, isolated fittings, head shape and flushness, alignment, Reynolds effects | Keep wave height and wavelength together. Check each head's reference area. Treat rows separately from isolated fasteners. |
| V, p. 5-10, Figs. 19–22 | Holes, deep and shallow transverse grooves, offset lips | Geometry and pressure reference change between plots. Classify a blind opening before selecting a coefficient. |
| V, pp. 5-11–5-14, Figs. 24, 26–30 | Wake evidence, longitudinal and hinge gaps, edge position, flow through a gap and surrounding pressure field | Separate local defect drag from downstream effects. Store lift, seal position and the two exposed openings. |
| IX, §§A–B, Figs. 1–2 and radiator examples | Duct losses, momentum balance, internal and external radiator drag | Make the operating flow and exit state inputs to the force calculation. |
| IX, §E, Figs. 18–24, 25–29 and 30–31 | Scoops and recessed inlets, discharge openings, vent and drain shapes | Cross-check external versus total drag, area basis and flow ratio. A protruding drain with negligible flow is a different case from a cooling outlet. |

### Three pressure conventions that must stay separate

1. **Hoerner independent coefficient.** For a small projection immersed in an attached turbulent boundary layer, his approximate reduction is $q_{eff}/q_e\simeq0.75(h/\delta)^{1/3}$ [H, §V.2, Eqs. 9–10, H2]. Apply this only to a compatible independent coefficient. Check the source definition of thickness. For the example above the ratio is 0.294. An exposed antenna extending outside the layer needs a different method.
2. **Wieghardt and Tillmann.** Their generalized coefficient uses $\bar q_h=h^{-1}\int_0^h q(y)\,dy$ [N2]. For a constant-density one-seventh-power profile this becomes $(7/9)q_e(h/\delta)^{2/7}$. The example ratio is 0.348. When available, integrate the actual undisturbed profile for this convention.
3. **TN 695.** Use $q(h)$, giving a ratio of 0.448 here. The report gives 0.20 on frontal area for a plain aft lap lying within the intended profile, as much as 0.30 for an external lap, and 0.32 for its turbulent brazier-head rivet on head frontal area [N1, pp. 15–16]. These are separate geometries. A generic forward-facing step, flush screw or composite butt joint needs its own data.

Do not average these pressure ratios or treat their spread as a statistical uncertainty. The coefficients were defined using different denominators. A fourth possibility is a coefficient already based on the outer flow. It needs no immersion correction.

### Hoerner gap example worth reproducing

For a flush, transverse, blind groove define $e$ along the flow, $b$ along the groove and $d$ into the skin. The Chapter V text describes two limits [H, Figs. 20–21].

| Geometry | Candidate coefficient | Reference area | Effective pressure evaluated with |
|---|---:|---|---|
| Deep, $d/e>0.7$ | ≈0.014 | $be$ | characteristic length $e$ |
| Shallow, $e/d>7$ | ≈0.29 | $bd$ | characteristic length $d$ |

The figure captions indicate characteristic length to thickness near 0.06. The two numbers cannot be compared directly. At intermediate ratios use actual curve data or mark the case unresolved. Tillmann reports a pronounced peak for slot-shaped cavities near $d/e\approx0.1$ and a dependence on $e/\delta$ [N2, Figs. 14, 17]. Treat the historical limits as checks at matched conditions. A universal interpolation between plateaus would miss this behavior. A groove with mismatched lips needs combined geometry evidence. Adding a full groove and two steps can count the same separated flow twice.

For conventional control gaps Hoerner uses an effective opening area $b e$, including both exposed widths where applicable [H, Fig. 27]. His discussion of edge alignment and crossflow at lift makes a constant drag-per-metre deduction for all seals unreliable. Use the exact sketch and measured effective width. Keep side-edge gaps, spanwise hinges and true pressure-side to suction-side leaks distinct.

## 4. Empirical methods to build and validate

| Family | Preferred first implementation | Domain checks and upgrade path |
|---|---|---|
| Steps and ridges | TN 695 aft lap as a narrow reference. Use matched Hoerner joints or measured step curves for the relevant face. | ESDU 75031 covers turbulent transverse forward/rear steps, ramps, rounding and specific ridge shapes. Check height, thickness, Reynolds number, edge treatment, angle and Mach. Validate against [M] at Mach 0.5 first. |
| Long blind gaps | Tillmann Fig. 17 and Hoerner V.20–22 with dimensions and pressure convention verified | ESDU 75028 treats elongated grooves of planform aspect ratio above 8. Its guidance changes with alignment. Do not use a generic cosine exponent. |
| Holes and cavities | Tillmann Figs. 14–18, including cover condition. Separate recessed lights, fastener wells and open cavities. | ESDU 74036 is for sharp circular blind cavities with normal walls and a flat bottom. Tested depth/diameter spans 0.04–1.5. Rectangular recesses require separate data. |
| Hinges and leakage | Component-level sealed versus unsealed data at matched lift. If absent, report a bounded scenario or missing term. | ESDU 92039 covers undeflected controls, chord ratio 0.1–0.3, sweep up to 30°, wing $C_L$ 0–0.6 and everywhere subsonic flow. Chordwise data are limited. Keep deployed flaps separate. |
| Fasteners | TN 695 for the tested head. Use Hoerner Figs. 14–17 and Tillmann for other shapes and arrangements. | ESDU 76008 spherical heads at $M<0.5$ have $h/D=0.2$–0.5 and about $h/\delta=0.05$–0.35. Flushness distributions require different evidence. |
| External fittings | Vendor drag area or installed A/B test, then matched empirical body/strut method | ESDU 84035 for blade antennas and fairings, 83025 for normal cylinders. Include mount and junction once. Split wiper blade/arm only if an assembly result is unavailable. |
| Finish and waviness | Differential patch friction and a separate transition assessment | Use [R1–R3] and ESDU 12006 for finish screening. Measure wavelength, amplitude and slope for print-through and waviness. A wave is not grit. |
| Cooling and ventilation | Installed A/B difference, or external coefficient map plus a 1-D flow balance | Hoerner IX, [C1–C4]. Use geometry-specific inlet, exit and flow data for each circuit. |
| Pressure-gradient response | Keep the uniform-flow result visible. Flag omitted amplification on lifting surfaces. | ESDU 91028 uses pressure and momentum-thickness histories for turbulent subcritical flow. Check whether its factor already includes velocity scaling. Prefer an installed delta near separation. |

**Evidence levels.** The public ESDU summaries support the method choices and stated applicability, not numerical implementations of their paid tables. Use licensed data locally if available. Otherwise build the open path from primary reports, documented table readings and paired CFD. Do not infer a formula from an abstract. Keep source data and fitted surfaces separately versioned.

### Finish and transition on a composite wing

For each finish zone store the measured $R_a$, $R_q$, peak statistics, sampling/filter length, lay direction, coating process, age and, where possible, a surface scan. Store equivalent sand roughness $k_s$ separately with the method and uncertainty of its conversion. Equal $R_a$ does not imply equal aerodynamic response [R1, R3].

- Estimate $k_s^+=k_s u_\tau/\nu_w$ from $u_\tau=\sqrt{|\tau_w|/\rho_w}$. Use consistent wall properties. A smooth-wall estimate is a screening value. A rough-wall solution may require iteration.
- For an incompressible fully rough zero-gradient plate, [R2, Appendix C, p. 381] gives the **local** check $C_{f,x}=[2.87+1.58\log_{10}(x/k_s)]^{-2.5}$ and the **plate average** $\bar C_f=[1.89+1.62\log_{10}(L/k_s)]^{-2.5}$. Use consistent equivalent grain size. Neither formula spans the transitionally rough regime. Use a calibrated roughness function or paired rough-wall calculation there.
- Integrate local $q_e(C_{f,rough}-C_{f,smooth})\,dS$ projected onto drag for affected turbulent patches. For a patch starting mid-chord, retain upstream development. Resetting the plate origin at every paint boundary is unjustified. A spatially developing patch may need a boundary-layer solver.
- On candidate laminar strips, compare the clean transition line with a disturbed one. Start with two explicit cases, retained transition and forced transition at the first credible defect. Later use measured or predicted transition fronts. Record step sign, $Re_h$, $h/\delta^*$, gap width, sweep, pressure gradient, contamination and turbulence. Keep each source's Reynolds convention. Historical criteria vary with sweep and flow [L1–L3]. Do not turn a threshold into an unconditional manufacturing limit.
- Compute a union of affected patches. TN 695 Fig. 13 shows why row count alone can mislead. Moving the first row from ahead of transition to behind it changed the influence of rivet spacing. Apply lost laminar credit once per patch. A fully turbulent baseline has no remaining laminar credit to lose, though direct defect drag remains.

A consistent strip calculation compares **clean transition and clean finish → disturbed transition and clean finish → disturbed transition and actual finish**. Differences telescope. If a paired CFD or wind-tunnel result already contains the complete change, use that installed delta once. For transition-induced pressure changes, prefer a matched-lift section polar delta over a friction-only estimate.

### Cooling openings and leakage

Classify each opening by function before estimating drag. A blind recess can use cavity data. A mast or drain with negligible through-flow uses external geometry data. A ventilation stream, a heat exchanger duct and a pressure-driven leak each require their own mass path. Pair inlet and outlet using a circuit ID. Tag engine induction and exhaust as propulsion-owned unless a signed installation interface says otherwise.

For a steady, single-stream control volume starting in uniform freestream and ending at a uniform exhaust plane, take positive drag downstream. Define $V_{out,x}$ as the downstream velocity component and $n_{out,x}$ as the downstream component of the outward exit normal. For a mass-balanced stream, the net internal contribution is

$$
D_{stream}=\dot m(V_\infty-V_{out,x})-(p_{out}-p_\infty)A_{out}n_{out,x}.
$$

This is the ideal gross-force convention of [C1, Eq. 22] with resolved losses in the outlet state. At ambient discharge, 2 kg/s entering at 100 m/s and leaving axially at 80 m/s costs 40 N, or 1.333 counts at the example datum. An overpressure of 500 Pa on 0.025 m² subtracts 12.5 N. Excess exit momentum can give a negative stream term. Preserve its sign.

1. Derive cooling demand by operating mode. Battery, motor, inverter, generator and oil loads can differ between electric climb and hybrid cruise. Combine loads that share one air circuit before solving. Heat rejection alone does not determine drag.
2. Given inlet recovery, duct losses, core pressure-loss and heat-transfer maps, bypass, fan schedule, exit area and back pressure, solve mass flow consistently. The low-speed check is $p_{t,in}+\Delta p_{fan}-\sum\Delta p_t=p_{out}+\tfrac12\rho_{out} V_{out}^2$ with continuity and an energy balance. Use compressible relations where necessary. If required heat rejection exceeds capacity, flag infeasibility.
3. Add only the missing exterior increment at matched capture ratio, incidence and door state. Account for spillage, lip suction and jet interaction consistently. A measured recovery factor describes a loss and does not supply an external drag coefficient. A core loss already used to find the exit state cannot be added again as $\Delta p A$.
4. If capture is in propwash or a boundary layer, use a flux integral on the chosen inlet and outlet planes, including pressure forces, and reconcile pre-entry and external surfaces. Do not substitute the local propwash speed in a far-upstream formula without revising the control volume. For a sealed datum versus a resolved installation, compare matched lift, thrust convention, heat load and trim, with a clear record of any difference in operating conditions.
5. Report fan and pump electrical power separately from aerodynamic power $DV_\infty$. The mission solver applies propulsive efficiency and electrical losses. At low speed, preserve the dimensional force even where counts become misleading.

For small, low-pressure-ratio leaks, $\dot m=C_{dis} A_{eff}\sqrt{2\rho |\Delta p|}$ is a mass-flow screen with a separately recorded flow direction. Solve the receiving cavity pressure from continuity for multiple paths. A drag estimate also needs inflow and outflow momentum and pressure or measured aerodynamic deltas. Pressurized cabin outflow may require compressible treatment. Do not apply a control-gap correlation covering leakage and a second leakage term to the same path.

## 5. Proposed Python package

Keep the calculation callable from a notebook, command line or mission tool. Use typed records, SI internally, NumPy for sweeps, SciPy for interpolation and root solving, and CSV/YAML at the boundary. Use a small pure-Python core for normalization tests. Add OpenMDAO adapters only when the model needs to participate in design optimization.

| Path under the proposed repository | Responsibility |
|---|---|
| `src/exdrag/schema.py` | Aircraft reference, flow case, baseline ownership, geometry union, units and input validation |
| `src/exdrag/geometry.py` | Map CATIA IDs or surveyed stations to patches and oriented edge segments. Split at corners, seal changes and propwash boundaries. |
| `src/exdrag/flow/` | User-supplied stations, zero-gradient screening profiles, FUN3D surface and volume sampling, power-state interpolation |
| `src/exdrag/methods/` | Independent modules for steps, grooves, cavities, controls, fasteners, fittings and roughness. Each returns its native result and validity checks. |
| `src/exdrag/transition.py` | Streamline strips, clean and disturbed transition, patch union, paired section polar increments |
| `src/exdrag/cooling/` | Circuit states, heat exchanger, duct balance, external openings, force integration and ownership |
| `src/exdrag/accounting.py` | Convert native references, apply directions, exclude covered terms, audit overlap, aggregate and reconcile |
| `src/exdrag/study.py` | Case sweeps, uncertainty, sensitivity and reruns with individual changes |
| `src/exdrag/io/` | CSV inventory, YAML case definitions, Parquet flow samples, JSON output and mission adapters |
| `data/methods/`, `data/validation/` | Provenance and digitized data separate from independent validation measurements |
| `cases/regional/`, `tests/`, `docs/` | Aircraft revisions, evidence tests, numerical tests and user-facing method notes |

**Suggested interface**

```python
# Proposed API
baseline = Baseline.read("baseline.yaml")
features = Inventory.read("features.csv", geometry="geometry.yaml")
case = FlightCase.read("hybrid_cruise.yaml")
flow = FlowField.read("stations.parquet", case=case)
result = evaluate(features, case, baseline, flow, methods="reviewed")
result.write("results/hybrid_cruise")
```

### Input contract

| Record | Required information |
|---|---|
| Baseline | Aircraft/OML revision, mesh, $S_{ref}$, axes, symmetry, force boundaries, embedded effects, trim and power basis |
| Case | Altitude, atmosphere, Mach or true speed, target lift or incidence, sideslip, flap/gear, power per propeller, heat loads, door angles and finish scenario |
| Feature | Stable ID, parent assembly, side, surface tag, position or edge endpoints, type, count, geometry, data origin, tolerances, circuit and overlap IDs |
| Geometry | Signed step height along flow, gap width normal to seam, groove depth, radius, bevel, seal state, projected area and exact definition, fastening pattern or finish patch |
| Flow sample | Case and station, edge velocity vector and density, viscosity, pressure, upstream profile, thickness definition, displacement and momentum thickness, wall stress, transition and quality |
| Method card | Version, source page/figure and revision, geometry sketch mapping, native units and reference area, pressure and force axes, regime, limits, embedded effects, interpolation rules, error evidence and review state |
| Result per effect | IDs, native coefficient and basis, force, area, counts, missing inputs, validity reason, source version, owner and uncertainty model |

Encode absent data as null. Zero denotes an actual value. Define positive signed height as a rise looking downstream, which is forward-facing. Reverse flow flips that sign. Use upstream and downstream surface elevations relative to the smooth local contour. Keep the physical edge length and incidence angle separate. On closed panels the upstream and downstream edges often belong to different classes. Do not count both an explicit left/right pair and a symmetry multiplier.

### Flow data for FUN3D

- Begin with user-supplied edge states and boundary-layer thicknesses at a few surveyed stations. A turbulent flat-plate profile can support a screened case. Mark the approximation and reject unresolved laminar or separated locations.
- For each matched case sample the undisturbed surface just upstream of a feature. Extract wall shear and pressure from the boundary solution. Use volume profiles along local normals for $U_e$, $\delta_{99}$, $\delta^*$ and $\theta$. Surface pressure alone cannot recover the velocity profile. Document edge detection, compressibility weighting, units and reference scales.
- Retain the local tangent flow direction for sweep and projection. Near propeller wakes, junctions, shocks, strong curvature or recirculation, inspect profile quality. Reject ambiguous edge detection. Treat $q_e/q_\infty$ as local loading on newly added details. Do not rescale a clean-wing scrubbing increment a second time.
- Compare installed A/B cases at matched lift and power. If trim lives downstream, export untrimmed force and any available moment increments. Avoid silently holding angle of attack when the change affects lift.

### Evaluation order

1. Resolve baseline ownership for every effect as **add**, **included**, **replace with known delta**, **comparison only** or **unresolved**. Require matching baseline and case IDs for replacements.
2. Split geometry, sample flow and form method-specific nondimensional groups. Evaluate transition scenarios first, then choose direct methods valid in the resulting flow. A first disturbance in laminar flow cannot use a turbulent correlation by default.
3. Compute direct forces, patch differences and cooling terms. Keep combined installed deltas mutually exclusive with their subterms. Use only validated corrections. A missing pressure-gradient factor leaves a labeled basic estimate.
4. Sum accepted forces, record screened estimates separately, and list unresolved items by count, edge length or area. Reject out-of-domain interpolation by default. Never report an incomplete subtotal as total aircraft drag.
5. Export a case summary, per-effect ledger, top contributors, coverage report and sensitivities. Provide $\Delta C_D(M,C_L,\mathrm{power},\mathrm{configuration},\mathrm{cooling})$ or a callable model. Record exactly where it enters the polar. Include a bridge from the historical scope to the current scope without inventing a split of the 47 counts.

### Uncertainty and design decisions

Use named scenarios until measured distributions exist. Separate nominal as-built variation, manufacturing limit cases, in-service deterioration and model uncertainty. For signed steps, sample panel offsets and derive both edges. Group finish by paint process, repeat parts by tooling batch and empirical bias by method. Keep cooling load and door schedule physically correlated. Use fixed seeds and sample convergence checks before reporting percentiles. Do not label stacked drawing maxima as a fleet percentile.

Rank options by rerunning each proposed change, including its downstream consequences. Report counts saved, cruise aerodynamic power saved, mission energy from the performance solver, uncertainty and recurring manufacturing cost if known. Recompute the combined package because two improvements may preserve the same laminar area. For a tolerance recommendation, solve for allowable height or width at the agreed drag allocation and laminar-retention criterion across cases. Return a curve and the controlling condition.

## 6. Build sequence and acceptance tests

| Stage | Smallest useful result | Acceptance test |
|---|---|---|
| 0. Baseline and survey | Matched cruise datum, ownership matrix, one measured wing strip, access door and cooling circuit | Every selected effect has an owner or appears on the unresolved list. A duplicate fails validation. |
| 1. Force ledger | Import drag areas and installed deltas, implement TN 695 lap and rivet reference cases, summarize by zone | Reproduce §2, catch wrong pressure basis, preserve force under $S_{ref}$ changes, reject missing dimensions and zero-speed normalization. |
| 2. Steps, gaps and fittings | Verified tables, edge treatments, geometry decomposition and Reynolds effects | Reproduce source knots and withheld points with documented reading uncertainty. Compare plain and treated faces separately. No extrapolation by accident. |
| 3. Finish and NLF | Compare clean, fully turbulent and disturbed strips with identical outer flow | Two trips on the same strip cost one union. A fully turbulent datum gains zero transition penalty. Reproduce the direction of the NACA row-spacing effect. |
| 4. Cooling | Fixed-state momentum balance first, then a coupled duct model | Ideal lossless equal-speed discharge gives zero. Recover pressure thrust with correct sign, close mass and energy, flag an infeasible hot climb and prevent core double counting. |
| 5. Installed checks | FUN3D spot checks, low-order versus resolved comparisons, mission export | Demonstrate grid and convergence uncertainty small relative to each delta. Match integrated forces and sum mission increments once. Hold out at least one geometry and operating point per validated family. |

Start the cooling interface during stage 0 so thermal and aerodynamic owners agree on planes and outputs before either side fits maps.

### First validation campaign

- **Historical reconstruction.** TN 695 Fig. 23 estimates $\Delta C_D=0.00115$ for the illustrated 20 ft chord wing and 0.00035 with the forward 30% cleared. These are calculated examples, not independent measurements. Use Figs. 12–19 for measured trends and compare on wing reference area.
- **Turbulent coupon.** Reproduce Tillmann's isolated versus paired protrusions and transverse groove behavior. Then reproduce [M] Fig. 15 at $M=0.5$ with matched upstream profiles. Compare total incremental force including disturbed wall shear. Check domain extent and force integration limits against a smooth case.
- **Composite wing.** Run a smooth section, forward and aft discontinuities, a blind groove and a combined mismatch at representative inner and outer stations. First fix transition to isolate direct drag. Repeat selected cases with free or prescribed disturbed transition. Compare transition location and drag separately. Check against [L1–L3] where regimes overlap.
- **Cooling circuit.** Use a faired datum plus at least two flow settings on the same external installation. Compare exterior force, recovery, core loss, air mass flow and jet force separately. Close the integrated balance with consistent planes. Extend to propeller-on after the isolated case.
- **First aircraft matrix.** At minimum compare normal cruise, high cooling-demand climb, low cooling-demand descent and a separate electric versus hybrid condition where available. Include clean and degraded seals and at least one forced-transition case. Select actual Mach, lift, power and loads from the mission model.

For empirical validation report bias, maximum absolute error in force and counts, uncertainty in the reference and any withheld data. Avoid relative error alone near zero. Set a count budget per family from mission sensitivity before declaring aircraft-level accuracy.

## 7. Reading list and source boundaries

**Direct methods and experiments**

- [H] S. F. Hoerner, [*Fluid-Dynamic Drag*, 1965](https://search.worldcat.org/oclc/518197), Chs. V and IX. [Searchable scan](https://www.scribd.com/document/724570130/Fluid-dynamic-Drag-Hoerner-1965-Text). Use printed page and figure numbers. Confirm sketches and subscripts against the original edition.
- [H2] [TU Delft design study, §8, Eq. 8.2](https://repository.tudelft.nl/file/File_8e3bd1aa-a822-4309-8698-5968a7ca2e6e#page=58). Secondary cross-check of the effective-pressure exponent.
- [N1] [NACA TN 695, *The Effects of Some Surface Irregularities on Wing Drag*](https://ntrs.nasa.gov/citations/19930081552), especially pp. 14–17, Figs. 12–19 and 23. Also see the [lap joint tests](https://ntrs.nasa.gov/citations/20090015311) and [finish tests](https://ntrs.nasa.gov/citations/20090015316).
- [N2] W. Tillmann, [NACA TM 1299](https://ntrs.nasa.gov/citations/19930093931), definitions and Figs. 1–2, 8, 13–18, 27. Tests extending Wieghardt's work. Especially valuable for geometry, pressure normalization and interaction effects.
- [M] Molton, Hue and Bur, [*Drag Induced by Flat-Plate Imperfections in Compressible Turbulent Flow Regimes*](https://doi.org/10.2514/1.C032911). Compare subsonic force measurements and RANS by geometry before transferring a correction.
- [A] Philpott et al., [ICAS 2018, ASTEROID project](https://www.icas.org/icas_archive/ICAS2018/data/papers/ICAS2018_0184_paper.pdf), §§2, 4–6. Particularly relevant to assembling panel edges, sampling the flow and separating basic drag from downstream response. Their Ref. 2 identifies Gaudet and Winter, AGARD CP-124, paper 4 (1973), as a data source to acquire.

**Finish and laminar flow**

- [R1] Schlichting, [NACA TM 823](https://ntrs.nasa.gov/citations/19930094593). Roughness forms and equivalent response.
- [R2] [NACA Report 793, Appendix C, pp. 380–381](https://digital.library.unt.edu/ark:/67531/metadc64956/m2/1/high_res_d/20050241738.pdf#page=17). Compiled local and average plate formulas.
- [R3] Yang et al., [JFM 975, A34 (2023)](https://doi.org/10.1017/jfm.2023.881). Relationship between surface statistics, spatial scales and equivalent sand-grain roughness.
- [L1] [NASA low-speed laminar wing flight experiment, printed p. 57 onward](https://ntrs.nasa.gov/api/citations/19920023862/downloads/19920023862.pdf#page=67). Preliminary PIK-20E results, limited Reynolds range.
- [L2] [NASA, *Wing Leading Edge Joint Laminar Flow Tests*](https://ntrs.nasa.gov/citations/19970003010). Combined step and gap cases on an unswept fixture at Mach 0.5–0.8.
- [L3] [NASA review of earlier step criteria in the introduction to a crossflow study](https://ntrs.nasa.gov/api/citations/20140010021/downloads/20140010021.pdf#page=2). Its own supersonic results are outside the regional aircraft application.

**Cooling**

- [C1] Brelje et al., [OpenConcept thermal management, §2.6, Eqs. 19–22](https://openmdao.org/pubs/NATO_AVT-323-22_Brelje.pdf#page=9). Duct balances and mission integration.
- [C2] Corsiglia, Katz and Kroeger, [Ames nacelle cooling study](https://ntrs.nasa.gov/api/citations/19980162985/downloads/19980162985.pdf). Full-scale semispan tests without a propeller. Use the experimental decomposition, not its aircraft-specific percentages.
- [C3] [NACA submerged duct entrance experiments](https://ntrs.nasa.gov/citations/20090012113). Lip and ramp geometry, pressure recovery and external drag.
- [C4] [NASA SCEPTOR nacelle cooling design, §IV](https://ntrs.nasa.gov/api/citations/20160007774/downloads/20160007774.pdf#page=14). Electric propulsion integration and off-design cases.

**ESDU public method descriptions**  
Use the individual data-item revision when implementing a licensed method. Record revisions and redistribution rights before storing any tables.

| Scope | Data items |
|---|---|
| Overview, examples, aircraft comparison | [90029](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_90029c&t=doc), [93032](https://www.esdu.com/cgi-bin/ps.pl?p=esdu_93032a&t=doc), [94044](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_94044a&t=doc) |
| Steps, grooves, circular cavities and controls | [75031](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_75031d&t=doc), [75028](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_75028a&t=doc), [74036](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_74036c&t=doc), [92039](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_92039&t=doc) |
| Fasteners and fittings | [76008](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_76008a&t=doc), [84035](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_84035a&t=doc), [83025](https://www.esdu.com/cgi-bin/ps.pl?p=esdu_83025&t=doc) |
| Finish and pressure gradients | [12006](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_12006&t=doc), [91028](https://esdu.co.uk/cgi-bin/ps.pl?p=esdu_91028&t=doc) |
