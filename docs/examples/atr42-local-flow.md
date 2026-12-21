# ATR 42-scale local-flow sensitivity

[Docs](../README.md) · [Flow plan](../../cases/atr42_flow.yaml) · [Inventory example](atr42-inventory.md) · [Studies guide](../guide/studies.md#local-flow-studies) · [Profile reduction](../theory/flow.md#supplied-velocity-profiles)

The [inventory](atr42-inventory.md) tolerance ranking, repeated under three local-flow assumptions. It asks whether the ranking survives a change in the flow model. All station speeds, the profile and the wall shear are synthetic.

```sh
python -m examples.atr42_flow                              # 135 cases: 3 variants × 45
python -m examples.atr42_flow --verify results/atr42_flow
```

Use `exdrag-study flow plan.yaml flow.yaml -o <fresh folder>` for other inputs.

## Flow assumptions

| Variant | Stations |
|---|---|
| Reference | The plan's proxies: freestream speed, the 45 mm fuselage edge, and turbulent plates on wing, cowl and tail |
| Surface | Prescribed barrel, inboard wing, outboard wing, cowl and tail edge speeds by phase. The cruise tail uses a synthetic velocity profile with supplied wall shear. |
| Powered | Surface, with prescribed slipstream speeds replacing the inboard wing and cowl stations by phase |

A prescribed station sets the local edge speed as a ratio $r$ of true airspeed. The compiler uses $q_e = \tfrac12 \rho (r V_\infty)^2$ with ISA density, and recomputes a plate at the local speed, density and viscosity. Station forces change, while normalization stays on the freestream $q_\infty S_{ref}$. Slipstream ratios include surface acceleration and are sensitivity inputs, not a propeller solution.

The flow plan reassigns existing effect keys to its stations. The inboard wing station carries the fastener and access-cover effects; the outboard station carries the finish patches. Symmetric sides share stations. Geometry, scope, baseline and operating point are identical across variants. The 50 unresolved effects stay open in each.

## Results

Nominal subtotal, counts:

| Phase | Reference | Surface | Powered |
|---|---:|---:|---:|
| Climb | 0.757815 | 0.889829 | 1.021143 |
| Cruise | 0.756008 | 0.881013 | 0.942183 |
| Descent | 0.759831 | 0.892274 | 0.899230 |

![Nominal drag counts per phase with reference stations, surface speeds and surface speeds with slipstream.](../figures/local_flow.svg)

Sampled range of the two leading tolerance groups, counts:

| Phase | Group | Reference | Surface | Powered |
|---|---|---:|---:|---:|
| Climb | Cowl finish | 0.215203 | 0.258445 | **0.371985** |
| Cruise | Cowl finish | 0.214489 | 0.257611 | 0.311401 |
| Descent | Cowl finish | 0.215997 | 0.259371 | 0.265103 |
| All | Ring thickness | 0.152883 | 0.165358 | 0.165358 |

The cowl finish leads in every phase and variant, and its range grows most where the slipstream is strongest, in powered climb. The other ranks hold except in powered climb, where the cowl joints (0.024801 counts) pass the doors (0.023993) for fourth place. Ring thickness does not change between surface and powered because the slipstream does not reach the fuselage stations.

The study page (`index.html`) repeats the ranges under the [critical-onset](../theory/flow.md#rough-wall) comparison, as in the [inventory example](atr42-inventory.md#onset-regime). The cowl finish range is then zero wherever an alternative exists, so it drops from first to last and ring thickness leads. In powered climb the 20 µm cowl reaches a smooth-wall $k_s^+$ of 5.017, above the onset of 5, so no alternative exists and that phase has no onset ranks. The priced ranking keeps gradual onset.

`nominal.csv` and `effects.csv` give the flow-model change by effect at nominal geometry. `rankings.csv` gives each variant's ranges against its own same-phase nominal. `stations.csv` lists every station's speed ratio, thickness and, for the profile, $\delta^*$, $\theta$, $H$, $Re_\theta$ and $C_f$. Changes across variants measure sensitivity to aerodynamic inputs. The saved-run [comparator](../guide/program-workflow.md#compare-saved-runs) refuses them, because it requires identical local flow.

## The supplied profile

The cruise tail profile shows the import path. It is bound to the cruise condition by `operating_point_sha256`, reduced to $\delta_{99}$ and a smooth-wall state, and used by the rough-wall method with $C_{f,0} = \tau_w/q_e$. Its `dp_ds_Pa_m` is recorded as a diagnostic. No pressure-gradient correction is applied to the historical correlations, and the profile does not imply a one-seventh-power fit for TN 695. Independent wall shear and profile measurement across a pressure gradient is illustrated in the [NASA-hosted smooth-body separation study, §3.5](https://turbmodels.larc.nasa.gov/Other_exp_Data/Notredame_sep/Documentation/Simmons_Dissertation_2020.pdf#page=87).

The solver snapshot holds the reduced station. The raw profile and station attribution stay in the flow-plan snapshot.
