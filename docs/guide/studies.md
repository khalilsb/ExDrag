# Studies

[Docs](../README.md) · [Case format](cases.md) · [Worked example](../examples/atr42-inventory.md)

A study compiles one plan into many ordinary cases, evaluates them, and saves a verifiable batch. Use studies to compare phases, manufacturing limits and local-flow assumptions at matched conditions.

```mermaid
flowchart LR
    P["Inventory plan<br/>assemblies · points<br/>tolerances · scenarios"] --> B["build(phase, scenario)"]
    F["Flow study<br/>(optional)"] --> B
    B --> C["Ordinary cases<br/>schema 0.2"]
    C --> E["evaluate"]
    E --> D["Matched differences<br/>by physical effect"]
    D --> R["Rankings and<br/>reconciliation"]
    E --> S["Saved batch<br/>nested manifests"]
```

## Commands

| Study | Command | Cases |
|---|---|---|
| Inventory | `exdrag-study inventory plan.yaml -o out` | phases × scenarios |
| Sensitivity | `exdrag-study sensitivity plan.yaml -o out` | phases × (scenarios + 2 per tolerance group) |
| Local flow | `exdrag-study flow plan.yaml flow.yaml -o out` | 3 flow variants × the sensitivity cases |

`exdrag-study <study> --verify out`, with no plan or `-o`, checks every hash, recompiles the saved plan, replays each case and reproduces the tables. `python -m exdrag.studies` is the same command. The `examples.atr42_*` runners call these with the ATR-scale inputs.

## Inventory plans

A plan describes the aircraft once and compiles each phase and scenario to a case. See [`atr42_inventory.yaml`](../../cases/atr42_inventory.yaml).

| Field | Meaning |
|---|---|
| `version` | `"2"` |
| `id`, `configuration`, `applicability`, `geometry_revision`, `scope_reference`, `flow_reference` | Identity and evidence references copied into each case |
| `expected_effects` | The independent list of physical keys, as for a case |
| `baseline` | As for a case |
| `stations` | Station proxies: `plate_x_m` (turbulent plate from an effective origin) or `historical_edge_m` (fixed thickness), plus `speed_ratio` and `drag_projection` |
| `points` | Named [operating points](cases.md#operating-point). Every field must be declared. |
| `assemblies` | Reusable feature templates with `zone`, `instances` and `features` |
| `tolerances` | Named groups of `effects` with one `dimension`, absolute `low`, `nominal`, `high`, `drawing_revision` and `inspection_station` |
| `scenarios` | Named selections of tolerance limits. `nominal: {}` is required. |

**Assemblies.** Each instance qualifies every feature: instance `door_L` with feature `edge` and effect `leading_edge` gives row `door_L.edge` and key `door_L.leading_edge`. Explicit instance names keep keys stable when rows are reordered. Counts are per instance. Cooling circuits and stations keep global names.

**Station proxies.** For each phase a proxy becomes an attached turbulent station at local speed $`U_e = r\,V_\infty`$:

```math
q_e = \tfrac12 \rho_\infty (r V_\infty)^2 .
```

A `plate_x_m` station recomputes the turbulent plate at that speed, density and viscosity. A `historical_edge_m` station keeps its thickness fixed.

**Tolerances.** Supported dimensions are `signed_height_mm`, `height_mm`, `length_mm` and `ks_um`. The nominal must equal the plan geometry. Each key and dimension may have one tolerance. A scenario such as `low: {rings: low, doors: low}` moves the named groups. Unlisted groups stay nominal. Limits are deterministic and carry no probability.

## Sensitivity ranking

The sensitivity study keeps the plan's scenarios and adds `only_<group>_low` and `only_<group>_high` for each group. Within each phase, every group's sampled range is

```math
R_g = \max(0,\ \Delta_{low},\ \Delta_{high}) - \min(0,\ \Delta_{low},\ \Delta_{high}),
```

with $\Delta$ the change in evaluated counts from nominal. Groups are ranked by $R_g$. Equal ranges share a rank. Each side also gets a slope, $\Delta/(x_{limit}-x_{nominal})$, in counts per unit.

Every combined scenario is checked against the sum of its isolated moves. If the groups touch disjoint keys, the residual must vanish to a relative 10⁻¹⁰, or publication stops. If they share a key, a nonzero residual is reported as an interaction.

## Local-flow studies

A flow study replaces station proxies by phase and repeats the sensitivity ranking under three variants.

| Variant | Stations |
|---|---|
| `reference` | The plan's own proxies |
| `surface` | `surface` entries: prescribed surface speeds or supplied profiles |
| `powered` | `surface` entries with `powered` slipstream entries replacing named stations |

Each entry is either `kind: prescribed`, a proxy with `surface`, `region` and `source`, or `kind: profile`, a supplied velocity profile. `assignments` moves effect keys onto flow-study stations. Geometry, baseline, scope and operating point must not change across variants. The local flow alone differs.

### Supplying a velocity profile

A profile is a wall-normal set of samples at one surface and operating point, with `kind: profile`, `state: attached_turbulent`, `surface` and `source`. Give at least four positions `y_m` and speeds `u_m_s` in SI, starting at the no-slip point $(0, 0)$, with edge `Ue_m_s`, `rho_kg_m3` and `mu_Pa_s`. Bind it to its condition with `operating_point_sha256`:

```python
from exdrag.studies.local_flow import operating_point_digest
operating_point_digest(plan.points["cruise"], plan.baseline.S_ref_m2)
```

Speeds must not decrease and must end exactly at $U_e$. The second sample must lie below $`0.99\,U_e`$ and the second-to-last at or above it, so the 99% point is bracketed inside the profile. The reduction is described in [flow and atmosphere](../theory/flow.md#supplied-velocity-profiles). Optional `smooth_tau_wall_Pa` supplies the smooth-wall shear for the rough-wall method. Optional `dp_ds_Pa_m` records the streamwise pressure gradient, positive when pressure rises downstream. It is reported as a diagnostic and not applied to any correlation. A shear or a nonzero gradient requires an `applicability` statement.

## Outputs

| Study | Files |
|---|---|
| Inventory | `index.html`, `matrix.csv` (conditions, subtotals, coverage), `effects.csv` (matched differences by key), `inventory.snapshot.json`, one case folder per case, `study.manifest.json` |
| Sensitivity | `index.html`, `rankings.csv`, `reconciliation.csv`, `sensitivity.json`, `plan.snapshot.json`, a nested inventory batch in `runs/`, `sensitivity.manifest.json` |
| Local flow | `index.html`, `rankings.csv`, `nominal.csv`, `effects.csv`, `stations.csv`, `comparison.json`, both snapshots, one inventory batch per variant, `flow.manifest.json` |

A study refuses to publish if any comparison has missing scope, undeclared keys, inconsistent baseline ownership, changed eligibility, an unpriced tolerance target, or an unmatched condition. Repair the plan before rerunning. Use a fresh destination for each controlled review.
