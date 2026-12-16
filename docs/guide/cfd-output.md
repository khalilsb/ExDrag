# Standard CFD output

[Docs](../README.md) · [Studies](studies.md#supplying-an-extracted-cfd-line) · [Extraction method](../theory/flow.md#extracted-cfd-profiles) · [Program workflow](program-workflow.md)

What to export from every FUN3D bare-airframe case, so ExDrag can take local flow from it now and years later.

> **Provisional.** The surface settings ran with FUN3D 14.2. The [open checks](#open-checks) were run on one airframe (a twin turboprop, coarse grid, half model, December 2026): FUN3D's boundary-layer sampling does not deliver, and the profiles are sampled after the run instead. ExDrag has no FUN3D reader yet, so lines are entered as [`kind: extracted`](studies.md#supplying-an-extracted-cfd-line).

A bare-airframe case leaves out the excrescences that ExDrag adds. List anything the mesh does resolve in the baseline's `embedded_effects`.

## What to export

```mermaid
flowchart LR
    R["Converged solution"] --> S["Surface solution<br/>whole aircraft"]
    R --> A["Archive<br/>grid, inputs, restart"]
    A -->|"sampled after the run"| L["Wall-normal profiles<br/>at listed stations"]
    S -->|"wall normal, wall shear"| L
    S -->|"choose stations"| T["Station table"]
    T --> L
    S -->|"wall shear, dp/ds"| X["ExDrag station"]
    L -->|"edge, q_e, δ99"| X
```

| Output | Coverage | Use | Made by |
|---|---|---|---|
| **Surface solution** | Every solid surface | Wall shear, $C_p$, pressure gradient, $y^+$; choosing stations | FUN3D, `&boundary_output_variables` |
| **Wall-normal profiles** | Listed stations | The priced input: edge, $q_e$, $\delta_{99}$ | Sampled after the run from grid and restart |
| **Archive** | Whole case | Profiles at any station, now or later, without solving again | Files listed below |

FUN3D 14.2's own boundary-layer sampling is not used: `analyse_line` writes no profile and `analyse_boundary` runs the nodes out of memory ([open checks](#open-checks)). Do not export the full flow field either: the restart holds it, and the profiles are sampled from the restart.

## Choose the stations

Keep one station table for the aircraft, under configuration control, and reuse it for every condition and mesh. Differences between cases then come from the flow and not from moved points.

| Column | Content |
|---|---|
| `station` | Stable name, used as the ExDrag station name |
| `component`, `patch` | Component and its surface patch, by **name** (`.mapbc`); boundary numbers change with the grid |
| `x`, `y`, `z` | Surface point, in metres |
| `search_extent` | Expected layer extent, about three flat-plate $\delta_{99}$ at the station's running length. It sets the starting line length and the junction clearance |
| `effects` | The effect keys the station serves |

Put stations where the features are. This starting set suits a twin turboprop. It is a judgement to refine against the surface solution, not a requirement.

| Region | Starting stations | Count |
|---|---|---|
| Wing, each side | Upper and lower, at inboard, propwash and outboard spans, at 15, 40 and 70% chord | 18 |
| Horizontal tail, each side | Upper and lower, at mid span, at 15 and 60% chord | 4 |
| Vertical tail, each side | Mid span, at 15 and 60% chord | 2 |
| Fuselage | Crown, side and belly, at nose, forward, mid and aft | 12 |
| Nacelle, each | Top, side and bottom, ahead of and behind the wing leading edge | 6 |

Add a station for any large single feature, such as an antenna or a door. Split a region when the surface solution ($C_f$, $C_p$) shows the flow changing by more than the study can accept. Keep stations out of junctions: a point closer to another wall than its layer is thick measures the corner, not the component. Use a full-span model with power on: propeller swirl makes the two sides differ.

## Set up the export

The solver writes only the surface solution. This block ran unchanged with FUN3D 14.2 (December 2026); every key is in its output file.

```fortran
&global
  boundary_animation_freq = -1          ! write once, at the end of the run
/
&boundary_output_variables              ! default list: every solid surface in 3D
  primitive_variables = .true.          ! rho, u, v, w, p
  cp = .true.
  skinfr = .true.
  cf_x = .true.
  cf_y = .true.
  cf_z = .true.
  shear_x = .true.                      ! SI, Pa: the wall shear to use
  shear_y = .true.
  shear_z = .true.
  yplus = .true.
  surface_normals = .true.
  turbindex = .true.
/
```

Keep the restart (`<project>.flow`). The profiles are then sampled from grid and restart, with `heartcfd-viz bl` (`tools/cfd-viz` in the `aero-cfd-hpc` repository), which writes each line as a `kind: extracted` entry:

- **Samples.** Along the wall normal of the surface solution, one sample in the middle of each grid layer the line crosses, plus the no-slip wall point. `u` is along the velocity at the line top, `v` along the normal, `w` across.
- **Checks.** A line is not exported when $`\mu_w u_1/y_1`$ of its first sample differs from the surface wall shear by more than 10 %, or its first sample is not in the grid's first cell.
- **Line length.** ExDrag needs samples past $`1.2\,\delta_{99}`$ in uniform total pressure, because a total-pressure change outside the layer [breaks the edge method](../theory/flow.md#extracted-cfd-profiles). A line starts at twice `search_extent` and is extended 1.5 times at a time, at most 6 times and to 2 m, until total pressure over its outer third is uniform within $`0.01\,q_\infty`$. A line still not uniform is warned, and must not be used. Behind a propeller this is not enough: see the slipstream finding under [open checks](#open-checks). Set `max_edge_shift` on every line (0.15 here).
- **Junctions.** A layer thicker than the station's distance to the nearest other wall is a junction or composite profile. The sampler compares the two (the layer taken where total pressure is within $`0.02\,q_\infty`$ of the line's highest, which tracks $\delta_{99}$) and warns until the station is reviewed and its decision recorded with the station table. Only wall patches count, and only on the flow side of the station's wall: a duct behind the skin is no junction.
- **Resolution.** ExDrag rejects a line with fewer than 10 samples inside the layer; one sample per grid layer gave 31 to 89 on a coarse grid. Record $y^+$ and whether the wall boundary condition used a wall function.

## Units

FUN3D's compressible path writes nondimensional values. Map them to the [extracted-line fields](studies.md#supplying-an-extracted-cfd-line) like this:

| Quantity | FUN3D scale | ExDrag field |
|---|---|---|
| Distance from the wall | Grid unit | `length_scale_m` |
| `u`, `v`, `w` | $a_{ref}$ | `velocity_scale_m_s` |
| `p` | $`\rho_{ref} a_{ref}^2`$, absolute | `pressure_scale_Pa`, with `pressure_offset_Pa: 0` |
| `rho` | $\rho_{ref}$ | `density_scale_kg_m3` |
| `shear_x`, `shear_y`, `shear_z` | Already SI | Divide the streamwise shear by `pressure_scale_Pa` to give `tau_wall` |

The incompressible path uses the reference flow speed in place of $a_{ref}$. FUN3D velocities are in grid axes. ExDrag needs `y` along the wall normal, `u` tangential to the wall in the local flow direction, and `v` along the normal. `heartcfd-viz bl` writes the entries in these scales, with $a_{ref}$, $\rho_{ref}$ and $\mu$ from the namelist's Mach number, temperature and Reynolds number (Sutherland's law).

## Package each case

Use one folder per configuration, condition and mesh: `<configuration>/<condition>/<mesh>/`.

| File | Content |
|---|---|
| `fun3d.nml`, `.mapbc`, grid files | Inputs needed to rebuild the case |
| `<project>.flow` | Restart: **required**, the profiles are sampled from it |
| `<project>_tec_boundary.*` | Surface solution |
| Profiles | One CSV per station and the index of `kind: extracted` entries with each line's checks (`bl_lines.json`) |
| `<project>_hist.dat`, `<project>.forces` | Convergence history and force breakdown |
| Station table | The revision used |
| Case note | FUN3D version, grid unit, $a_{ref}$, $\rho_{ref}$, $T_{ref}$, altitude, speed, incidence, power setting, turbulence model, transition treatment, wall treatment |

Run every [operating point](cases.md#operating-point) in the study. Repeat at least one on a second mesh, with the same station table, so ExDrag can apply its [mesh check](../theory/flow.md#quality-checks). Keep these files outside this repository.

**Add a station later.** Add a row to the station table and sample it from the archived grid and restart. No solver run is needed. The sampler refuses a restart and surface solution from different runs.

## Open checks

Run on a twin-turboprop airframe without power, coarse grid (25 M cells, half model, M 0.3, α 2°), FUN3D 14.2, December 2026, with 70 stations on every major component, then on the same airframe and grid with the propeller on (actuator disk). The FUN3D findings are from the 14.2 source as well as the runs.

| Question | Answer |
|---|---|
| Does `analyse_line` write every sample, with the variables in `variable_list`? | **No.** It writes no file: `analyse_line_data` (`LibF90/sampling_output.F90`) only prints δ\*, θ, δ3 and H to the run log, and ignores `variable_list` and `plot`. Its edge is 0.99 of the speed at the far end of the line, so a line ending inside the layer prints nonsense (H of 35 to 42 seen). A line that FUN3D cannot place on a face (fewer than 3 samples) crashes the whole run in `libbc/src/blayer_app.cpp`. |
| Does the line include the wall point? | Moot for `analyse_line`. In the restart the wall nodes hold exactly zero velocity, so a profile sampled from it can start at the no-slip point with the wall node's `p` and `rho`. |
| Do `shear_*` and `cf_*` agree once converted? | **On average only.** $`C_f q_\infty`$ over the wall shear has a median of 1.002 over the surface, so the reference state is consistent. Node by node, a third of the nodes differ by more than 5 % (76,584 of 236,692, as vectors), worst on trailing-edge and lip patches and often in direction. Use `shear_*`: it matches FUN3D's integrated viscous force and $`\mu_w u_1/y_1`$ of the restart at every station (0.991 to 1.026). |
| Does one run accept every station and map? | **No.** FUN3D 14.2 takes at most 50 sampling geometries a run (`max_geom`). `analyse_boundary` allocates 13 × faces × 2000 doubles on every rank (`sampling_output.F90`): 12.7 GB a rank for a 61,000-face wing, which killed the run. Patch maps are not feasible; choose stations from the surface solution. |

What is done instead is in [Set up the export](#set-up-the-export): profiles sampled after the run from grid and restart, so **the restart must be kept** for every case that feeds ExDrag.

Other findings from that case:

- **Line length.** Three flat-plate $\delta_{99}$ from the part's own leading edge is 2 to 5 times too short where the layer arrives from upstream (a wing-body fairing, a nacelle's aft fairing) and at body closures. ExDrag's edge takes the line's highest total pressure as the inviscid reference, so on a line that ends inside the layer it moves out with the line end. The sampler therefore extends each line until total pressure over its outer third is uniform within $`0.01\,q_\infty`$. With that, ExDrag accepted all 70 lines of the unpowered case (two of them junction or composite layers, below), and cutting each line to 75 % of its length moved $\delta_{99}$ by 0.3 % at the median, 13 % at most.
- **A layer thicker than the gap to the next wall.** Two of the 70 accepted lines measure more than a component's own layer. A strake on the aft fuselage, 0.275 m off it, has its own thin layer inside the fuselage's 0.5 m one; ExDrag's reconstruction cannot isolate the thin layer, and the extended line reports the composite ($\delta_{99}$ 0.45 m, H 1.20). A station on the inboard side of a nacelle's aft fairing, 0.18 m from the wing, gives $\delta_{99}$ 0.23 m with strong crossflow: a junction profile. Compare each station's $\delta_{99}$ with its distance to the nearest other wall, and decide which layer an item on such a part should see.
- **Behind a propeller the edge method fails.** On the nacelle behind the disk the wall layer is 30 to 50 mm thick, then total pressure rises across the slipstream (+0.2 $q_\infty$ at 0.6 to 0.8 m) and falls outside it. With the line's highest total pressure as the reference, the edge lands in or past the slipstream: ExDrag rejected 8 of the 11 nacelle lines as ambiguous and one as too short, and the two it accepted are wrong ($\delta_{99}$ 0.17 m where the unpowered case has 0.019 m, and 0.71 m with H 1.12). A line extended into the freestream is uniform again at its end and is not warned, so with power on an unwarned line is not proof of a usable one. 61 of 70 lines were accepted; wing, tails and fuselage behaved as unpowered. No wing station of that table was inside the slipstream, so the wing in propwash is untested.
- **Edge disagreement does not separate good lines from bad.** On clean, accepted lines it is 0.12 at the median and up to 1.6 (34 of 38 lines above 0.05): the outer-velocity edge moves out with the line through a pressure gradient. A wrongly accepted short line at a nacelle closure scored 0.002. Use [edge stability](../theory/flow.md#quality-checks) instead (`max_edge_shift`): the profile reduced again on the line cut to 75 % of its height. Clean lines move $\delta_{99}$ by 0.3 % at the median and 2 % at the 90th percentile; the line cut short at the closure moved 31 %, and the two wrong slipstream lines 21 % and too short to test ($q_e$ moves at most 3 %). No limit separates every case: a too-short fairing line moved 13.0 % and the extended line at the nacelle closure (H 1.14, judged valid) 12.6 %, so the limit was set at 0.15, which accepts all 70 unpowered lines. It flags line-end dependence, not the slipstream as such: a line that runs well past the slipstream is stable and still wrong, and is caught here only by the ambiguous-edge rejection. With power on, all 11 nacelle lines are rejected at 0.15, and so are the same lines cut back to their starting length, unextended (shift 0.16 to 0.57): behind a propeller the nacelle needs a `powered` slipstream entry ([local-flow studies](studies.md#local-flow-studies)) instead of an extracted line. One way to set it from two runs on the same mesh and condition: `historical_edge_m` from the unpowered line's accepted $\delta_{99}$ divided by $0.99^7$ (the historical edge is the power-law edge; `plate_x_m` needed $Re_x$ past the turbulent plate's $10^7$ on a nacelle), and `speed_ratio` from the powered line's speed at twice that height. Hold an entry for review when the powered wall layer's thickness differs from the unpowered one by more than a factor of 2, or when its speed gain over the unpowered line falls outside 0.98 to $1+4a$, with $a$ the disk's mean axial induction from momentum theory (far-wake gain $1+2a$). The surface entry for the same station stays the unpowered extracted line.

## Source

W. K. Anderson et al., [*FUN3D Manual: 14.2*](https://ntrs.nasa.gov/api/citations/20250002308/downloads/NASA-TM-20250002308.pdf), NASA/TM-20250002308, April 2025: section 2 (scales), 5.3 (output files and restart), B.4.2 (patch lumping), B.4.31 (surface variables), B.4.32 and B.4.33 (sampling).
