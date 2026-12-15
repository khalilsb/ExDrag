# ATR 42 local-flow sensitivity

Run from the ExDrag source checkout.

```sh
python -m examples.atr42_flow
python -m examples.atr42_flow --verify results/atr42_flow
```

Open `results/atr42_flow/index.html`. For a new study use `--inventory`, `--flow` and `--output` to select a manufacturing plan, a flow plan and a fresh destination. The equivalent installed command is `exdrag-study flow plan.yaml flow.yaml -o fresh/folder`. The default uses the [ATR inventory](../cases/atr42_inventory.yaml) and the [illustrative flow plan](../cases/atr42_flow.yaml). A study contains 45 cases per flow assumption, the two input snapshots, station and effect tables, and a manifest. Verification checks the files and replays the cases and rankings.

## Flow assumptions

| Variant | Inputs |
|---|---|
| Reference | Original freestream ratios with the historical barrel thickness and analytic wing, cowl and tail plates |
| Surface | Prescribed barrel, inboard wing, outboard wing, cowl and tail edge states. The cruise tail uses a synthetic velocity profile with supplied wall shear. |
| Powered | Surface inputs plus prescribed slipstream speeds at the inboard wing and cowl by phase |

The overlay assigns existing effect keys to stations. Symmetric sides share station inputs in the demonstrator. The inboard wing proxy represents the assumed fastener and access cover locations. The outboard station represents the existing finish patches. Assignments reflect the demonstrator geometry. Use separate stations for independently surveyed surfaces. The 50 unresolved effects, including the gear groups and cooling paths, retain their documented coverage.

A prescribed station sets the total ratio of local edge speed to true airspeed. The compiler evaluates local pressure as $q_e = \rho (U_\infty r)^2/2$ using ISA density. It uses the specified historic thickness or recomputes the plate with local edge velocity, density and viscosity. Local ratios affect station force before the solver divides by freestream pressure and aircraft reference area. Slipstream ratios include surface acceleration and are inputs for a sensitivity study. Shaft power and rpm identify the operating point. A powered flow or propulsor solution would require matching measured or CFD data for the installation.

## Import an upstream velocity profile

Each `profile` entry represents a supplied attached turbulent profile at one named surface and operating point. Use SI wall-normal positions and mean streamwise speeds, including the no-slip point. Supply edge speed, density and dynamic viscosity. The operating-point hash is returned by `exdrag.studies.local_flow.operating_point_digest(point, S_ref_m2)` using the [inventory's](ATR42_INVENTORY.md) declared point and area.

Samples must be monotone, reach the stated edge speed and resolve the approach to the edge. The second sample stays below 99% of edge speed and the penultimate sample reaches at least 99%. These guards reject unbracketed, overspeed and reversing profiles for this reduction. Use a reviewed upstream extraction and record the source and surface. The importer interpolates the first 99% crossing linearly and computes displacement and momentum thickness by integrating the piecewise-linear velocity profile with constant density up to the supplied edge. Shape factor and momentum-thickness Reynolds number appear in `stations.csv`. The NASA experimental archive illustrated the use of independently obtained wall shear and profiles across a pressure-gradient region. [NASA-hosted smooth-body separation study, §3.5](https://turbmodels.larc.nasa.gov/Other_exp_Data/Notredame_sep/Documentation/Simmons_Dissertation_2020.pdf#page=87)

An optional `smooth_tau_wall_Pa` represents shear on the smooth datum. The existing equilibrium rough-wall method uses $C_f=\tau_w/q_e$ and the supplied $\delta_{99}$ when this input is present. Set `applicability` to document the scope of a supplied shear or a nonzero streamwise `dp_ds_Pa_m` value. A positive gradient denotes rising pressure downstream. Gradient is reported as a diagnostic. Its effect can enter through a matched upstream profile and shear. A direct pressure-gradient correction to the historical drag correlations remains open. The profile does not imply a one-seventh-power fit for TN 695 methods. Use the [method limits](METHODS.md) when assigning data to features.

The reduced solver snapshot holds the station pressure, thickness and optional `smooth_wall` state. The raw profile and station attribution are retained in the flow-plan snapshot. The released v0.4.0 wheel can replay original inputs and new snapshots without supplied wall data. Use the current source for snapshots containing `smooth_wall`.

## Results for the supplied inputs

| Cruise quantity | Reference | Surface | Powered |
|---|---:|---:|---:|
| Nominal subtotal, counts | 0.756008 | 0.881013 | 0.942183 |
| Cowl finish range, counts | 0.214489 | 0.257611 | 0.311401 |
| Ring thickness range, counts | 0.152883 | 0.165358 | 0.165358 |

All six groups keep their rank in each phase for these assumptions. The powered climb case has the largest sampled cowl finish range at 0.371985 counts. Each run evaluates the same 18 effects and carries two baseline-owned effects, 50 unresolved effects and no missing keys. Flow-model changes at nominal geometry are available by effect in `effects.csv`. Within each flow assumption, `rankings.csv` reports the manufacturing ranges against its same-phase nominal case. Changes across flow assumptions represent sensitivity to aerodynamic inputs. The [saved-run design comparator](PROGRAM_WORKFLOW.md#compare-saved-runs) requires identical local flow.
