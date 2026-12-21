# ATR 42-scale increment table

[Docs](../README.md) · [Grid](../../cases/atr42_increments.yaml) · [Inventory example](atr42-inventory.md) · [Studies guide](../guide/studies.md#increment-tables)

The [inventory](atr42-inventory.md) plan's nominal increment over altitude and Mach, for each phase, as a performance model would read it. The inventory and phase settings are synthetic.

```sh
python -m examples.atr42_increments                                     # 126 points: 3 phases × 6 altitudes × 7 Mach
python -m examples.atr42_increments --verify results/atr42_increments
```

Use `exdrag-study increments plan.yaml grid.yaml -o <fresh folder>` for other inputs.

## Cruise, drag counts

ISA. A dash is a blank point.

| Altitude ft \ Mach | 0.20 | 0.25 | 0.30 | 0.35 | 0.40 | 0.45 | 0.50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0.7241 | 0.7699 | 0.8102 | 0.8461 | — | — | — |
| 5,000 | 0.6974 | 0.7409 | 0.7793 | 0.8136 | 0.8448 | — | — |
| 10,000 | 0.6713 | 0.7124 | 0.7488 | 0.7815 | 0.8113 | 0.8386 | — |
| 15,000 | 0.6460 | 0.6846 | 0.7189 | 0.7498 | 0.7781 | 0.8042 | 0.8284 |
| 20,000 | 0.6214 | 0.6575 | 0.6896 | 0.7188 | 0.7455 | 0.7702 | 0.7932 |
| 25,000 | 0.5976 | 0.6312 | 0.6612 | 0.6885 | 0.7136 | 0.7369 | 0.7586 |

![Cruise drag counts against Mach, one line per altitude; lines stop where points are blank.](../figures/increments.svg)

- **The increment follows the Reynolds number, mostly through the rough walls.** It rises with Mach and falls with altitude. At 15,000 ft, Mach 0.2 to 0.5 adds 0.182380 counts. The paint patches carry 97% of it (wing +0.079321, cowl +0.072014, tail +0.025210), because a higher Reynolds number puts the same $k_s$ further into the rough regime. The steps and heads on the plate stations add 0.005835 as their layers thin. The fuselage rows, on the fixed 45 mm barrel station, stay at 0.256522 counts. No method has a compressibility term.
- **18 points are blank, six per phase.** At low altitude and high Mach the wing plate, 1.2 m from its origin, passes $Re_x = 10^7$, the limit of the turbulent one-fifth-power plate. The model refuses the point and the table names the station.
- **The three phases give the same table.** Away from altitude and speed, climb, cruise and descent differ only in angle of attack, elevator, trim, power and cooling schedule, which enter no method. $C_L$ still differs, from 3.02 at Mach 0.2 and 25,000 ft to 0.48 at Mach 0.5 in cruise, but the increment does not depend on it.

This plan has no supplied curves, friction coefficients, cooling streams or installed drag areas, so `held_counts` is zero everywhere. A plan with a powered flow study would be refused: its slipstream stations are fixed to one condition each.
