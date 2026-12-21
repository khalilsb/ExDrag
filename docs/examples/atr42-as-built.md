# ATR 42-scale as built

[Docs](../README.md) · [Measurements](../../cases/atr42_wing_measurements.yaml) · [Inventory example](atr42-inventory.md) · [Studies guide](../guide/studies.md#as-built-studies)

The [inventory](atr42-inventory.md) plan rebuilt with measured readings on the left wing, compared with the drawing at each phase. It asks how far one measured wing moves the counts and which reading drives it. Every reading is synthetic.

```sh
python -m examples.atr42_as_built                                   # 6 cases: drawing and as built, 3 phases
python -m examples.atr42_as_built --verify results/atr42_as_built
```

Use `exdrag-study as-built plan.yaml measurements.yaml -o <fresh folder>` for other inputs. [`atr42_wing_export.yaml`](../../cases/atr42_wing_export.yaml) takes the same readings from two synthetic [inspection exports](../guide/studies.md#inspection-exports). Its cases and tables are identical to these, and `records.csv` adds the export file and SHA-256 behind each record. The one difference is the flap gap. The export reads four of its five points again, and each point's mean is the listed reading. The gap gauge takes its [repeatability from those repeats](../guide/studies.md#as-built-studies): an SD of 0.0352 mm with 5 degrees of freedom, at $k$ = 2. That widens each gap reading's guard band to ±0.120 mm, and the decisions stay one nonconforming and one indeterminate.

## Records

| Record | Effect | Readings for count | Drawing | As built (mean) | Range | Limits |
|---|---|---:|---:|---:|---|---|
| `covers` | `access_L.laps`, step height | 12 for 6 covers | 0.5 mm | 0.5308 mm | 0.44 to 0.63 mm | 0.4 to 0.6 mm: 2 outside; 1 nonconforming, 2 indeterminate |
| `heads` | `wing_L.fasteners`, head height | 20 for 200 heads | 1.0 mm | 1.0445 mm | 0.97 to 1.12 mm | None in the plan |
| `paint` | `wing_L.finish`, texture | 6 for 1 patch | $k_s$ 8 µm | $k_s$ 9.245 µm | 5.78 to 13.96 µm | None in the plan |
| `flap_gap` | `controls_L.flap_hinge`, stowed gap width | 5 for 1 hinge line | 5 mm | 5.604 mm, not priced | 4.8 to 6.3 mm | 4 to 6 mm: 2 outside; 1 nonconforming, 1 indeterminate |

The cover readings are checked against the plan's `covers` tolerance, whose drawing revision and inspection station they match. The plan has no tolerance for the heads or the paint, so their drawing revision, `DEMO-WING-A`, is recorded but checked against nothing. The texture readings are RMS height and skewness, converted to $k_s$ by Flack–Schultz. The flap gap is checked against the plan's `flap_gaps` limit and [not priced](../guide/studies.md#as-built-studies): the hinge gap is unmodeled, and no gap method takes a measured width. Allowing for the gap gauge's ±0.05 mm bias, the 6.02 mm reading is indeterminate and the 6.3 mm reading nonconforming. The row keeps its drawing value, so the gap moves none of the counts below.

## Results

| Phase | Drawing | As built | Change |
|---|---:|---:|---:|
| Climb | 0.757815 | 0.772397 | +0.014582 |
| Cruise | 0.756008 | 0.770543 | +0.014535 |
| Descent | 0.759831 | 0.774465 | +0.014635 |

![Cruise drag counts of the three measured rows at the drawing value and as built.](../figures/as_built.svg)

Cruise, counts:

| Effect | Drawing | As built | Change | Mean of readings | Residual |
|---|---:|---:|---:|---:|---:|
| `access_L.laps` | 0.022323 | 0.024177 | +0.001854 | 0.024237 | +0.000060 |
| `wing_L.fasteners` | 0.020018 | 0.020269 | +0.000251 | 0.020266 | −0.000003 |
| `wing_L.finish` | 0.088535 | 0.100965 | +0.012430 | 0.100250 | −0.000716 |

- **The paint drives the change.** Its mean $k_s$ is 16% above the drawing value and gives 86% of the cruise increase. Two of the twelve cover readings are outside the tolerance, but the covers add only +0.001854. Allowing for the step gauge's ±0.02 mm bias and its repeatability, an SD of 0.004 mm at $k$ = 2, only 0.63 mm is certainly outside. 0.61 mm could be 0.582 mm, and 0.58 mm, inside the limits, could be 0.608 mm, so both are [indeterminate](../guide/studies.md#as-built-studies).
- **The reduction matters most for the paint.** Priced reading by reading, the paint is 0.000716 counts lower than at its mean $k_s$, because the rough-wall force rises more slowly than $k_s$. The covers go the other way: the Fig. 10c force is convex in height.
- **Every other row keeps its drawing value.** `effects.csv` marks the three measured rows; the other 67 effects are unchanged.

## How firmly the readings fix it

An [uncertainty study](../guide/studies.md#uncertainty-studies) with [`atr42_as_built_uncertainty.yaml`](../../cases/atr42_as_built_uncertainty.yaml) resamples each record's readings with replacement, 400 times, and reduces each resample by the record's mean. It also draws each instrument's remaining bias, once per sample for all of that instrument's readings: the step gauge and dial gauge within ±0.02 and ±0.01 mm, the profilometer's rms scale within ±5%. The six paint patches all lie on the outer upper surface, so a synthetic judgement adds that the rest of the wing finish is within ±15% of their $k_s$: one uniform factor from 0.85 to 1.15 on the paint's value, a `representativeness` source. The nominal is the article as built. Every instrument states a zero known bias, so the as-built values above are the readings as taken.

```sh
python -m examples.atr42_as_built_uncertainty                                     # 4,400 samples: 11 sets × 400
python -m examples.atr42_as_built_uncertainty --verify results/atr42_as_built_uncertainty
```

Cruise, counts, about the as-built 0.770543. Every sample is in scope.

| Set | Draws | Mean shift | SD | 5% | 95% |
|---|---|---:|---:|---:|---:|
| `covers` | 12 readings resampled | −0.000005 | 0.000946 | 0.769086 | 0.772178 |
| `heads` | 20 readings resampled | +0.000002 | 0.000054 | 0.770454 | 0.770628 |
| `paint` | 6 patches resampled | +0.000504 | 0.010973 | 0.753480 | 0.789999 |
| `paint_surface` | $k_s$ factor 0.85 to 1.15 on `paint` | −0.000392 | 0.007808 | 0.757878 | 0.781979 |
| `step_gauge` | Offset ±0.02 mm on `covers` | −0.000012 | 0.000698 | 0.769439 | 0.771590 |
| `dial_gauge` | Offset ±0.01 mm on `heads` | +0.000001 | 0.000033 | 0.770492 | 0.770594 |
| `profilometer` | rms factor 0.95 to 1.05 on `paint` | +0.000044 | 0.002614 | 0.766636 | 0.774855 |
| All | | +0.000150 | 0.013936 | 0.749910 | 0.793518 |

- **Six patches do not fix the paint.** Its SD of 0.010973 counts is three quarters of the +0.014535 the article adds over the drawing, and the drawing's 0.756008 lies inside the 5% to 95% band. Resampling six readings understates the spread by about 9%, so the band is if anything wider. These readings cannot tell this wing from its drawing at that level. The spread of a resampled mean falls as $1/\sqrt{n}$, so halving it takes about four times as many patches.
- **If the rest of the wing is within ±15%, where the patches are matters nearly as much as how many.** That synthetic statement adds an SD of 0.007808 counts, against 0.010973 from resampling the six patches, and raises the SD of all sources together from 0.011292 to 0.013936. Unlike the scatter, it does not fall as patches are added on the same outer upper surface. Only patches elsewhere on the wing can justify a narrower statement.
- **The gauges matter where the readings agree.** The profilometer's ±5% adds an SD of 0.002614 counts, a quarter of the paint's reading scatter. The step gauge's ±0.02 mm gives 0.000698, three quarters of the covers' 0.000946. A gauge term is one draw for every reading, so more readings do not shrink it: after many more cover readings, the gauge would dominate the covers.
- **The covers and heads are well fixed.** Twelve and twenty readings leave SDs of 0.000946 and 0.000054 counts.
- **The mean shifts are not resolved.** Each is within about one standard error of zero; the largest relative to its error is the surface factor's −0.000392 against 0.000390. The rough-wall force is curved in $k_s$, so the paint's expected shift is about its aggregation residual over $n$, $-0.000716/6 \approx -0.00012$ counts; 400 samples cannot tell that from zero.

The resampled spread is that of a finite sample of readings. It includes gauge noise as far as the readings show it, but not gauge bias, which the gauge sources add, nor how well six patches represent the whole surface, which only a stated `representativeness` source can add.

Replace the synthetic readings with a controlled inspection record before using any of these numbers.
