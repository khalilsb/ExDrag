# ATR 42-scale uncertainty

[Docs](../README.md) · [Uncertainty statements](../../cases/atr42_uncertainty.yaml) · [Inventory example](atr42-inventory.md) · [Studies guide](../guide/studies.md#uncertainty-studies)

The [inventory](atr42-inventory.md) plan at cruise, with six stated uncertainties sampled 400 times per set. It asks how far the nominal counts could move and which kind of uncertainty moves them most. Every distribution is synthetic.

```sh
python -m examples.atr42_uncertainty                                     # 1,600 samples: 4 sets × 400
python -m examples.atr42_uncertainty --verify results/atr42_uncertainty
```

Use `exdrag-study uncertainty plan.yaml spec.yaml -o <fresh folder>` for other inputs.

## Statements

| Source | Kind | Acts on | Distribution |
|---|---|---|---|
| `ring_gauge` | Metrology | Step height of the four fuselage ring joints, `body.rings`, one draw | Uniform 0.75 to 0.85 mm (nominal 0.8) |
| `cowl_texture` | Metrology | Cowl finish $k_s$, both sides, one draw | Triangular 8, 10, 14 µm |
| `airspeed` | Operating point | True airspeed | Uniform ±3 kt |
| `temperature` | Operating point | ISA offset | Triangular −2, 0, 2 K |
| `joint_method` | Model | Every row priced by `hoerner_fig10_c_v1` | Triangular factor 0.7, 1.0, 1.5 |
| `rough_wall_method` | Model | Every row priced by `rough_wall_v1` | Uniform factor 0.8 to 1.2 |

Seed 20261215. At nominal cruise the Fig. 10c rows price 0.318515 counts and the rough-wall rows 0.397456, of 0.756008.

## Results

Cruise, counts. Every sample is in scope.

| Set | Mean shift | SD | SE of mean | 5% | 95% |
|---|---:|---:|---:|---:|---:|
| Metrology | +0.008596 | 0.021032 | 0.001052 | 0.731061 | 0.801326 |
| Operating point | +0.000024 | 0.001842 | 0.000092 | 0.753109 | 0.759032 |
| Model | +0.025979 | 0.069225 | 0.003461 | 0.668603 | 0.900430 |
| All | +0.034610 | 0.073560 | 0.003678 | 0.669635 | 0.914885 |

The interaction is +0.000010 counts in the mean and 0.000128 counts² in variance, 2% of the `all` variance of 0.005411. It comes mainly from the rough-wall factor acting on the drawn cowl roughness.

- **Model uncertainty dominates.** Its variance is 89% of the total. The Fig. 10c factor has mean $(0.7+1.0+1.5)/3 = 1.0\overline{6}$, so it shifts the mean up by $0.318515 \times 0.0\overline{6} = 0.021234$ counts. The sampled shift is 1.4 standard errors above that. The closed-form spread of the two factors is 0.069771 counts; the sample gives 0.069225.
- **The metrology shift comes from the cowl.** The texture triangle has mean $(8+10+14)/3 = 10.\overline{6}$ µm against the plan's 10. Sampled alone it shifts the counts by +0.008991. The ring range is centred on nominal, and although its force grows as $h^{4/3}$, the closed-form shift is only +0.000067 counts; alone it samples −0.000395 ± 0.000550.
- **The operating point barely moves the counts.** Force varies by 0.389 N (SD), but the counts are normalized on the same sampled $q_\infty$, so most of it cancels.

A positive mean shift means the nominal buildup is below the expected value of these statements, not that the nominal is wrong. Replace the synthetic ranges with measured gauge capability, air-data tolerance and method validation before using any of these numbers.
