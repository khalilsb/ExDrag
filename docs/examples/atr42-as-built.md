# ATR 42-scale as built

[Docs](../README.md) · [Measurements](../../cases/atr42_wing_measurements.yaml) · [Inventory example](atr42-inventory.md) · [Studies guide](../guide/studies.md#as-built-studies)

The [inventory](atr42-inventory.md) plan rebuilt with measured readings on the left wing, compared with the drawing at each phase. It asks how far one measured wing moves the counts and which reading drives it. Every reading is synthetic.

```sh
python -m examples.atr42_as_built                                   # 6 cases: drawing and as built, 3 phases
python -m examples.atr42_as_built --verify results/atr42_as_built
```

Use `exdrag-study as-built plan.yaml measurements.yaml -o <fresh folder>` for other inputs.

## Records

| Record | Effect | Readings for count | Drawing | As built (mean) | Range | Limits |
|---|---|---:|---:|---:|---|---|
| `covers` | `access_L.laps`, step height | 12 for 6 covers | 0.5 mm | 0.5308 mm | 0.44 to 0.63 mm | 0.4 to 0.6 mm: 2 outside |
| `heads` | `wing_L.fasteners`, head height | 20 for 200 heads | 1.0 mm | 1.0445 mm | 0.97 to 1.12 mm | None in the plan |
| `paint` | `wing_L.finish`, texture | 6 for 1 patch | $k_s$ 8 µm | $k_s$ 9.245 µm | 5.78 to 13.96 µm | None in the plan |

The cover readings are checked against the plan's `covers` tolerance, whose drawing revision and inspection station they match. The plan has no tolerance for the heads or the paint, so their drawing revision, `DEMO-WING-A`, is recorded but checked against nothing. The texture readings are RMS height and skewness, converted to $k_s$ by Flack–Schultz.

## Results

| Phase | Drawing | As built | Change |
|---|---:|---:|---:|
| Climb | 0.757815 | 0.772397 | +0.014582 |
| Cruise | 0.756008 | 0.770543 | +0.014535 |
| Descent | 0.759831 | 0.774465 | +0.014635 |

Cruise, counts:

| Effect | Drawing | As built | Change | Mean of readings | Residual |
|---|---:|---:|---:|---:|---:|
| `access_L.laps` | 0.022323 | 0.024177 | +0.001854 | 0.024237 | +0.000060 |
| `wing_L.fasteners` | 0.020018 | 0.020269 | +0.000251 | 0.020266 | −0.000003 |
| `wing_L.finish` | 0.088535 | 0.100965 | +0.012430 | 0.100250 | −0.000716 |

- **The paint drives the change.** Its mean $k_s$ is 16% above the drawing value and gives 86% of the cruise increase. Two of the twelve cover readings are outside the tolerance, but the covers add only +0.001854.
- **The reduction matters most for the paint.** Priced reading by reading, the paint is 0.000716 counts lower than at its mean $k_s$, because the rough-wall force rises more slowly than $k_s$. The covers go the other way: the Fig. 10c force is convex in height.
- **Every other row keeps its drawing value.** `effects.csv` marks the three measured rows; the other 67 effects are unchanged.

## How firmly the readings fix it

An [uncertainty study](../guide/studies.md#uncertainty-studies) with [`atr42_as_built_uncertainty.yaml`](../../cases/atr42_as_built_uncertainty.yaml) resamples each record's readings with replacement, 400 times, and reduces each resample by the record's mean. The nominal is the article as built.

```sh
python -m examples.atr42_as_built_uncertainty                                     # 2,000 samples: 5 sets × 400
python -m examples.atr42_as_built_uncertainty --verify results/atr42_as_built_uncertainty
```

Cruise, counts, about the as-built 0.770543. Every sample is in scope.

| Set | Readings | Mean shift | SD | 5% | 95% |
|---|---:|---:|---:|---:|---:|
| `covers` | 12 | −0.000005 | 0.000946 | 0.769086 | 0.772178 |
| `heads` | 20 | +0.000002 | 0.000054 | 0.770454 | 0.770628 |
| `paint` | 6 | +0.000504 | 0.010973 | 0.753480 | 0.789999 |
| All | | +0.000502 | 0.011041 | 0.752833 | 0.789843 |

- **Six patches do not fix the paint.** Its SD of 0.010973 counts is three quarters of the +0.014535 the article adds over the drawing, and the drawing's 0.756008 lies inside the 5% to 95% band. Resampling six readings understates the spread by about 9%, so the band is if anything wider. These readings cannot tell this wing from its drawing at that level. The spread of a resampled mean falls as $1/\sqrt{n}$, so halving it takes about four times as many patches.
- **The covers and heads are well fixed.** Twelve and twenty readings leave SDs of 0.000946 and 0.000054 counts.
- **The mean shifts are not resolved.** Each is within one standard error of zero. The rough-wall force is curved in $k_s$, so the paint's expected shift is about its aggregation residual over $n$, $-0.000716/6 \approx -0.00012$ counts; 400 samples cannot tell that from zero.

The spread is that of a finite sample of readings. It includes gauge noise as far as the readings show it, but not gauge bias, nor how well six patches represent the whole surface.

Replace the synthetic readings with a controlled inspection record before using any of these numbers.
