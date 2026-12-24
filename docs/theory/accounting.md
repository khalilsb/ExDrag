# Force accounting

[Docs](../README.md) · [Methods](methods.md) · [Flow and atmosphere](flow.md)

This page defines how ExDrag turns a list of features into forces, counts, coverage and comparisons. The code is in `exdrag/accounting.py` and `exdrag/comparison.py`.

## From feature to ledger row

Every feature in a case, including each expanded component feature, becomes exactly one ledger row. Its `action` decides what the solver does with it.

```mermaid
flowchart TD
    F["Feature<br/>action · effect · covers · count"] --> A{action}
    A -->|included| I["included<br/>no force · held by the baseline"]
    A -->|unresolved| U["unresolved<br/>no force · reason kept"]
    A -->|add| M["calculate(method)"]
    A -->|comparison| C["calculate(method)"]
    M -->|in domain| S["screening or supplied<br/>counts toward the subtotal"]
    M -->|Unsupported| U
    C -->|in domain| K["comparison<br/>audit only, never summed"]
    C -->|Unsupported| U2["unresolved<br/>audit only"]
```

A valid feature outside the method's physics raises `Unsupported`. The row becomes unresolved with the reason as its note. Malformed input fails validation before any calculation.

## Force of one row

A method returns the streamwise force on **one item**. The ledger applies the count once:

```math
D_i = N_i\, D_{1,i}.
```

For a coefficient method the single-item force is

```math
D_{1,i} = q_i\, A_i\, C_i\, p_i ,
```

where $q_i$ is the method's reference pressure, $A_i$ its reference area, $C_i$ the coefficient on that basis and $p_i$ the station's `drag_projection`. Each method's $q$ and $A$ are listed in [methods](methods.md). Two methods are not coefficient methods:

| Method | Single-item force |
|---|---|
| `installed_area` | $`D_1 = q_\infty\, \Delta f`$, with $\Delta f$ the supplied drag-area increment |
| `cooling_stream` | $`D_1 = \dot m\,(V_\infty - V_{exit,x}) - (p_{exit}-p_\infty)\,A_{exit}\,n_x`$ |

The ledger keeps $q_i$, $A_i$, $C_i$ and $p_i$ beside the force, so every row can be checked by hand.

## Normalization

Forces are added first and normalized once, on the case's freestream pressure and reference area:

```math
f = \frac{D}{q_\infty}, \qquad
\Delta C_D = \frac{D}{q_\infty S_{ref}}, \qquad
\text{counts} = 10^4\,\Delta C_D .
```

At $q_\infty = 0$ (a ground state) the force is kept and $f$, $\Delta C_D$ and counts are null. A non-finite force or count stops the run.

### Worked example

[`example_case.yaml`](../../cases/example_case.yaml) has one plain aft lap, $h = 0.6$ mm and $L = 10$ m, at a station with $q_e = 6000$ Pa and power-law edge $\delta_e = 10$ mm. The freestream is $q_\infty = 5000$ Pa and $S_{ref} = 60$ m².

```math
\begin{aligned}
q(h) &= 6000 \times (0.0006/0.010)^{2/7} = 2685.66\ \text{Pa} \\
D &= 2685.66 \times (0.0006 \times 10) \times 0.20 \times 1 = 3.22280\ \text{N} \\
\text{counts} &= 10^4 \times \frac{3.22280}{5000 \times 60} = 0.107427
\end{aligned}
```

The ledger reports the same $q$, area, coefficient, force and counts.

## Subtotals

Only rows with `action: add` and a computed force are summed. All sums use compensated summation (`math.fsum`).

```math
D_{eval} = \sum_{i\,\in\,\text{add, priced}} D_i
```

| Report field | Rows summed |
|---|---|
| `evaluated_subtotal` | All priced additions |
| `screening` | Priced additions from correlations |
| `supplied` | Priced additions supplied as installed drag area |
| `zones[z]` | Priced additions in zone $z$ |

An empty group gives null, not zero. Included, unresolved and comparison rows never enter a subtotal. Their reasons stay in the ledger.

`critical_onset_subtotal` repeats `evaluated_subtotal` with each `rough_wall` row's [critical-onset](flow.md#rough-wall) force in place of its priced force. It is null if any priced rough wall has no alternative. It is a comparison only and never feeds another subtotal, a coverage check or a saved-run comparison.

## Coverage

A case with a `study` record declares `expected_effects`, the independent list of physical keys that the study must cover. A key is declared when a non-comparison row names it as its `effect` or in `covers`.

```math
\text{missing} = E_{expected} \setminus \bigcup_{\text{rows}} \left(\{\text{effect}\} \cup \text{covers}\right)
```

| Coverage | Condition |
|---|---|
| `declared_scope_only` | No missing keys and no unresolved rows. The subtotal is complete for the declared scope, and only for it. |
| `incomplete` | At least one missing key or unresolved row |

`--strict` returns exit code 2 on `incomplete` after writing the run. A complete subtotal is still not an aircraft drag total: it covers the declared scope against the stated baseline.

## Ownership and the baseline

Case validation enforces single ownership of every physical key:

```mermaid
flowchart LR
    K["One physical effect key"] --> Q{"Already in the baseline?"}
    Q -->|"yes: listed in embedded_effects"| INC["included row<br/>external owner + evidence<br/>no force added"]
    Q -->|no| O{"Who holds its drag?"}
    O -->|ExDrag| ADD["add row, owner exdrag<br/>priced, or unresolved with a reason"]
    O -->|"another group"| INC
    O -->|"one supplied increment for several keys"| COV["installed_area row<br/>lists the keys in covers"]
```

- A key appears in at most one non-comparison row, as its `effect` or in its `covers`.
- An `add` row is owned by `exdrag` and may not touch a key in `baseline.embedded_effects`.
- An `included` row names an external owner and its evidence.
- Each cooling circuit and each transition strip has exactly one row with count 1.

A combined installed delta lists the keys it represents in `covers`, so one number replaces several rows without double counting. Comparisons additionally require an `included` row for every embedded key, so the ledger shows where each is held.

## Comparing two saved runs

`python -m exdrag --compare BEFORE AFTER -o out` compares two verified run folders key by key and reports after minus before.

**Matching.** Both runs must agree on reference area, transition datum, freestream and local flow, configuration, flow reference and every physical operating-point field. The free-text `source` is ignored. They must also use one package version and catalog. The first difference is named and the comparison stops.

**Classification.** Each physical key gets one change class:

| Class | Meaning | Delta |
|---|---|---|
| `unchanged`, `changed` | Same row identity, both priced | $D_{after} - D_{before}$ |
| `included`, `unresolved`, `covered`, `baseline_transfer` | No individual force to difference | null, allowed |
| `added`, `removed`, `missing`, `regrouped`, `installation_changed`, `reclassified`, `owner_changed`, `newly_resolved`, `newly_unresolved` | Identity or scope changed | null, **blocks** a fixed-scope delta |

```mermaid
flowchart LR
    M{"Runs match?<br/>area, flow, point, version"} -->|no| STOP["Stop: first difference named"]
    M -->|yes| C["Classify each key"]
    C --> P["unchanged · changed<br/>priced delta"]
    C --> N["included · unresolved · covered · baseline_transfer<br/>no delta, allowed"]
    C --> B["added · removed · regrouped · owner_changed ...<br/>blocks a fixed-scope delta"]
    P --> D["Matched-effect delta"]
    D -->|"no blockers, no bridge"| FX["fixed_scope_delta"]
    D -->|"baseline changed: --bridge, no blockers"| RC["Reconstructed delta"]
```

**Results.** The matched-effect delta sums the priced individual deltas:

```math
\Delta D_{matched} = \sum_{k\,\in\,\text{changed, unchanged}} \left(D_k^{after} - D_k^{before}\right).
```

It is reported as `fixed_scope_delta` only when there are no blockers and no bridge. A change of scope or missing effects blocks it.

**Baseline changes.** If the baseline or its embedded effects differ, supply `--bridge` with the signed baseline counts on the common area, bound to both input hashes. With no blockers, ExDrag reconstructs the configuration delta from actual ledger terms:

```math
\Delta\text{counts}_{rec} = \left(B_{after} - B_{before}\right) + \sum_{\text{add}}\text{counts}^{after} - \sum_{\text{add}}\text{counts}^{before}.
```

No individual zero is ever assigned to an included or unresolved key.

## Studies use the same rules

Every study case is an ordinary case. Inventory, sensitivity, flow, uncertainty, as-built and increment studies call the same `evaluate`, the same matching rule (`exdrag/matching.py`) and the same per-effect differences. The ranking, reconciliation and statistics they add are in [study equations](studies.md).
