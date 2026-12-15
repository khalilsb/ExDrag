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

Replace the synthetic readings with a controlled inspection record before using any of these numbers.
