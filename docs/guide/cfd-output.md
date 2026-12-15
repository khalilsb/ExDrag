# Standard CFD output

[Docs](../README.md) · [Studies](studies.md#supplying-an-extracted-cfd-line) · [Extraction method](../theory/flow.md#extracted-cfd-profiles) · [Program workflow](program-workflow.md)

What to export from every FUN3D bare-airframe case, so ExDrag can take local flow from it now and years later.

> **Provisional.** Settings come from the FUN3D 14.2 manual and have not been run. ExDrag has no FUN3D reader yet, so lines are entered by hand as [`kind: extracted`](studies.md#supplying-an-extracted-cfd-line). See [open checks](#open-checks).

A bare-airframe case leaves out the excrescences that ExDrag adds. List anything the mesh does resolve in the baseline's `embedded_effects`.

## What to export

```mermaid
flowchart LR
    R["Converged solution"] --> S["Surface solution<br/>whole aircraft"]
    R --> M["Boundary-layer map<br/>whole aircraft, by patch"]
    R --> L["Wall-normal profiles<br/>at listed stations"]
    R --> A["Archive<br/>grid, inputs, restart"]
    S -->|"wall shear, dp/ds"| X["ExDrag station"]
    L -->|"edge, q_e, δ99"| X
    M -->|"choose and check stations"| L
    A -.->|"add stations later"| L
```

| Output | Coverage | Use | FUN3D control |
|---|---|---|---|
| **Surface solution** | Every solid surface | Wall shear, $C_p$, pressure gradient, $y^+$ | `&boundary_output_variables` |
| **Boundary-layer map** | Every wetted patch | Choose stations and check that each represents its region. Never priced. | `analyse_boundary` |
| **Wall-normal profiles** | Listed stations | The priced input: edge, $q_e$, $\delta_{99}$ | `analyse_line` |
| **Archive** | Whole case | Add a station without solving again | Files listed below |

Do not export the full flow field as routine. It is large, and the lines would still have to be extracted from it. The restart file can regenerate it.

## Choose the stations

Keep one station table for the aircraft, under configuration control, and reuse it for every condition and mesh. Differences between cases then come from the flow and not from moved points.

| Column | Content |
|---|---|
| `station` | Stable name, used as the ExDrag station name and the FUN3D `label` |
| `patch_family`, `patch` | Surface family and its boundary number in this grid |
| `x`, `y`, `z` | Surface point in grid units |
| `search_extent` | Line length in grid units, about three times the expected $\delta_{99}$ |
| `effects` | The effect keys the station serves |

Put stations where the features are. This starting set suits a twin turboprop. It is a judgement to refine against the map, not a requirement.

| Region | Starting stations | Count |
|---|---|---|
| Wing, each side | Upper and lower, at inboard, propwash and outboard spans, at 15, 40 and 70% chord | 18 |
| Horizontal tail, each side | Upper and lower, at mid span, at 15 and 60% chord | 4 |
| Vertical tail, each side | Mid span, at 15 and 60% chord | 2 |
| Fuselage | Crown, side and belly, at nose, forward, mid and aft | 12 |
| Nacelle, each | Top, side and bottom, ahead of and behind the wing leading edge | 6 |

Add a station for any large single feature, such as an antenna or a door. Split a region when the map shows $\delta_{99}$ or the edge speed changing by more than the study can accept. Use a full-span model with power on: propeller swirl makes the two sides differ.

## Set up the export

Name the patches by family in the `.mapbc` file (`wing_upper_L`, `fuselage`, `nacelle_R`). Boundary numbers change with the grid and with `patch_lumping`, so look them up again for each mesh.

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
  shear_x = .true.                      ! SI
  shear_y = .true.
  shear_z = .true.
  yplus = .true.
  surface_normals = .true.
  turbindex = .true.
/
&sampling_parameters
  number_of_geometries = 2              ! one per station, plus one per mapped patch

  type_of_geometry(1) = 'analyse_line'  ! profile at one station
  label(1) = 'wing_L_up_prop_40'
  boundary(1) = 6
  boundary_point(:,1) = 0.589, -0.500, 0.258
  boundary_layer_edge_parameter(1) = 'velocity'
  boundary_layer_edge_value(1) = 0.99
  boundary_layer_search_extent(1) = 5.0
  variable_list(1) = 'x,y,z,rho,u,v,w,p,temperature,ptot,slen'
  plot(1) = 'tecplot'                   ! ASCII
  sampling_frequency(1) = -1

  type_of_geometry(2) = 'analyse_boundary'  ! map of one patch
  label(2) = 'map_wing_upper_L'
  boundary(2) = 6
  boundary_layer_edge_parameter(2) = 'velocity'
  boundary_layer_edge_value(2) = 0.99
  boundary_layer_search_extent(2) = 5.0
  sampling_frequency(2) = -1
/
```

The patch, point and extent are the manual's example values. Replace them from the station table.

- **Edge setting.** FUN3D defaults to 0.995 of enthalpy. Set velocity at 0.99 as shown. ExDrag computes its own edge from the samples, and FUN3D's value is only a cross-check.
- **Line length.** ExDrag needs samples past $`1.2\,\delta_{99}`$. Stop short of a slipstream boundary, a shock or another surface, because a total-pressure change outside the layer [breaks the edge method](../theory/flow.md#extracted-cfd-profiles).
- **Resolution.** ExDrag rejects a line with fewer than 10 samples inside the layer. Record $y^+$ and whether the wall boundary condition used a wall function.

## Units

FUN3D's compressible path writes nondimensional values. Map them to the [extracted-line fields](studies.md#supplying-an-extracted-cfd-line) like this:

| Quantity | FUN3D scale | ExDrag field |
|---|---|---|
| Distance from the wall | Grid unit | `length_scale_m` |
| `u`, `v`, `w` | $a_{ref}$ | `velocity_scale_m_s` |
| `p` | $`\rho_{ref} a_{ref}^2`$, absolute | `pressure_scale_Pa`, with `pressure_offset_Pa: 0` |
| `rho` | $\rho_{ref}$ | `density_scale_kg_m3` |
| `shear_x`, `shear_y`, `shear_z` | Already SI | Divide the streamwise shear by `pressure_scale_Pa` to give `tau_wall` |

The incompressible path uses the reference flow speed in place of $a_{ref}$. FUN3D velocities are in grid axes. ExDrag needs `y` along the wall normal, `u` tangential to the wall in the local flow direction, and `v` along the normal.

## Package each case

Use one folder per configuration, condition and mesh: `<configuration>/<condition>/<mesh>/`.

| File | Content |
|---|---|
| `fun3d.nml`, `.mapbc`, grid files | Inputs needed to rebuild the case |
| `<project>.flow` | Restart |
| `<project>_tec_boundary.*` | Surface solution |
| Sampling files | One per station and one per mapped patch |
| `<project>_hist.dat`, `<project>.forces` | Convergence history and force breakdown |
| Station table | The revision used |
| Case note | FUN3D version, grid unit, $a_{ref}$, $\rho_{ref}$, $T_{ref}$, altitude, speed, incidence, power setting, turbulence model, transition treatment, wall treatment |

Run every [operating point](cases.md#operating-point) in the study. Repeat at least one on a second mesh, with the same station table, so ExDrag can apply its [mesh check](../theory/flow.md#quality-checks). Keep these files outside this repository.

**Add a station later.** Extend the namelist, set `restart_read = 'on'` and `steps = 1` in `&code_run_control`, and run again. The manual allows `steps = 0` too, but one iteration is needed to compute skin friction. Work on a copy, because the run can overwrite the restart file.

## Open checks

Settle these with one small case before making the package a program requirement.

| Question | If not |
|---|---|
| Does `analyse_line` write every sample, with the variables in `variable_list`? The manual does not list its columns. | Use `volume_points` at wall-normal points generated from the station table |
| Does the line include the wall point? | Add the no-slip point when reading. `line` sampling returns element centers, so it is the weaker alternative. |
| Do `shear_*` and `cf_*` agree once converted? | Find the reference state behind the difference before using either |
| Does one run accept every station and map? | Split them over several restart runs |

## Source

W. K. Anderson et al., [*FUN3D Manual: 14.2*](https://ntrs.nasa.gov/api/citations/20250002308/downloads/NASA-TM-20250002308.pdf), NASA/TM-20250002308, April 2025: section 2 (scales), 5.3 (output files and restart), B.4.2 (patch lumping), B.4.31 (surface variables), B.4.32 and B.4.33 (sampling).
