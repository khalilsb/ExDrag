# ATR 42-scale uncertainty

[Docs](../README.md) · [Uncertainty statements](../../cases/atr42_uncertainty.yaml) · [Inventory example](atr42-inventory.md) · [Studies guide](../guide/studies.md#uncertainty-studies)

The [inventory](atr42-inventory.md) plan at cruise, with eight stated uncertainties sampled 400 times per set. It asks how far the nominal counts could move, and which kind and which single statement move them most. Every distribution is synthetic.

```sh
python -m examples.atr42_uncertainty                                     # 5,200 samples: 13 sets × 400
python -m examples.atr42_uncertainty --verify results/atr42_uncertainty
```

Use `exdrag-study uncertainty plan.yaml uncertainty.yaml -o <fresh folder>` for other inputs.

## Statements

| Source | Kind | Acts on | Distribution |
|---|---|---|---|
| `ring_gauge` | Metrology | Step height of the four fuselage ring joints, `body.rings`, one draw | Uniform 0.75 to 0.85 mm (nominal 0.8) |
| `cowl_texture` | Metrology | Cowl finish $k_s$, both sides, one draw | Triangular 8, 10, 14 µm |
| `wing_rivet_tool` | Batch | Fastener head height on both wings, one tool setting | Uniform offset −0.1 to +0.1 mm on the plan's 1.0 mm |
| `paint_lot` | Batch | Finish $k_s$ of both wings (8 µm) and both tail surfaces (6 µm), one lot | Triangular factor 0.8, 1.0, 1.5 |
| `airspeed` | Operating point | True airspeed | Uniform ±3 kt |
| `temperature` | Operating point | ISA offset | Triangular −2, 0, 2 K |
| `joint_method` | Model | Every row priced by `hoerner_fig10_c_v1` | Triangular factor 0.7, 1.0, 1.5 |
| `rough_wall_method` | Model | Every row priced by `rough_wall_v1` | Uniform factor 0.8 to 1.2 |

Seed 20261215. At nominal cruise the Fig. 10c rows price 0.318515 counts and the rough-wall rows 0.397456, of 0.756008. The paint lot covers 0.231672 counts of the rough-wall rows; the wing fasteners price 0.040037.

## Results

Cruise, counts. Every sample is in scope. Variance is given as a fraction of the `all` set's 0.006678 counts²; the fractions are not shares and need not add to 100%.

| Set | Mean shift | SD | SE of mean | 5% | 95% | Variance / all |
|---|---:|---:|---:|---:|---:|---:|
| Metrology | +0.008596 | 0.021032 | 0.001052 | 0.731061 | 0.801326 | 6.6% |
| Batch | +0.023156 | 0.031085 | 0.001554 | 0.731337 | 0.831905 | 14.5% |
| Operating point | +0.000024 | 0.001842 | 0.000092 | 0.753109 | 0.759032 | 0.1% |
| Model | +0.025979 | 0.069225 | 0.003461 | 0.668603 | 0.900430 | 71.8% |
| All | +0.057788 | 0.081717 | 0.004086 | 0.676421 | 0.957363 | 100% |

By single statement, on the same draws:

| Source | Mean shift | SD | Variance / all |
|---|---:|---:|---:|
| `joint_method` | +0.026509 | 0.050605 | 38.3% |
| `rough_wall_method` | −0.000530 | 0.046878 | 32.9% |
| `paint_lot` | +0.023179 | 0.031152 | 14.5% |
| `cowl_texture` | +0.008991 | 0.019088 | 5.5% |
| `ring_gauge` | −0.000395 | 0.010993 | 1.8% |
| `airspeed` | +0.000016 | 0.001276 | < 0.1% |
| `temperature` | +0.000008 | 0.001259 | < 0.1% |
| `wing_rivet_tool` | −0.000023 | 0.000672 | < 0.1% |

The interaction is +0.000033 counts in the mean and 0.000388 counts² in variance, 5.8% of the `all` variance, by kind and by source alike to six decimals. It comes from the rough-wall factor acting on the drawn paint and cowl roughness. Within a kind the statements nearly add: the metrology and batch statements act on separate rows and the model factors act linearly. Airspeed and temperature act on every row, nonlinearly; their kind's samples differ from the sum of their own changes by at most 0.000011 counts, 0.00000015 on average.

- **Model uncertainty dominates.** Its variance is 72% of the total, split almost evenly between the two methods. The Fig. 10c factor has mean $(0.7+1.0+1.5)/3 = 1.0\overline{6}$, so it shifts the mean up by $0.318515 \times 0.0\overline{6} = 0.021234$ counts. The sampled shift is 1.4 standard errors above that. The closed-form spread of the two factors is 0.069771 counts; the sample gives 0.069225.
- **The metrology shift comes from the cowl.** The texture triangle has mean $(8+10+14)/3 = 10.\overline{6}$ µm against the plan's 10. Sampled alone it shifts the counts by +0.008991. The ring range is centred on nominal, and although its force grows as $h^{4/3}$, the closed-form shift is only +0.000067 counts; alone it samples −0.000395 ± 0.000550.
- **One paint lot moves four surfaces together.** The lot's SD is 0.031152 counts. The same statement drawn as four independent lots, one per surface, gives 0.017938: a separate run of `paint_lot` alone, split into batches `lot_wing_l_finish`, `lot_wing_r_finish`, `lot_tail_l_finish` and `lot_tail_r_finish` with seed 20261215 and 400 samples, read from its `batch` set. independent errors partly cancel and a shared one does not. The triangular factor has mean 1.1, so the lot also shifts the mean by +0.023179.
- **The rivet tool hardly matters here.** ±0.1 mm on 1.0 mm Brazier heads moves the counts by 0.000672 (SD). A force proportional to height would give $0.040037 \times 0.1/\sqrt{3} = 0.002312$. The method prices the declared frontal area, which the batch does not change, so height enters only through the pressure at the head top, as $(h/\delta)^{2/7}$. A batch moves only its stated dimension.
- **The operating point barely moves the counts.** Force varies by 0.389 N (SD), but the counts are normalized on the same sampled $q_\infty$, so most of it cancels.

A positive mean shift means the nominal buildup is below the expected value of these statements, not that the nominal is wrong. Replace the synthetic ranges with measured gauge capability, air-data tolerance and method validation before using any of these numbers.
