# Study equations

[Docs](../README.md) · [Force accounting](accounting.md) · [Methods](methods.md) · [Flow and atmosphere](flow.md)

The arithmetic the [studies](../guide/studies.md) add on top of the ledger. Every case in a study is an ordinary case, priced as in [force accounting](accounting.md).

## Station proxies

A plan station proxy becomes an attached turbulent station at a stated ratio $r$ of the local speed to true airspeed:

```math
U_e = r\,V_\infty, \qquad q_e = \tfrac12 \rho_\infty (r V_\infty)^2 .
```

A `plate_x_m` station recomputes the turbulent plate at $U_e$ and the freestream density and viscosity. A `historical_edge_m` station keeps its thickness.

## Sensitivity ranking

With $\Delta$ the change in evaluated counts from nominal when one tolerance group $g$ sits at a limit, the group's sampled range within a phase is

```math
R_g = \max(0,\ \Delta_{low},\ \Delta_{high}) - \min(0,\ \Delta_{low},\ \Delta_{high}).
```

Groups are ranked by $R_g$, and equal ranges share a rank. Each side also gets a slope in counts per unit,

```math
\frac{\Delta}{x_{limit} - x_{nominal}} .
```

A scenario that moves several groups is checked against their isolated moves through the residual

```math
\Delta_{combined} - \sum_g \Delta_g .
```

If the groups touch disjoint keys it must vanish to a relative $10^{-10}$. If they share a key, a nonzero residual is an interaction.

## Uncertainty

### Separation

Sample $i$ of every set uses the same draws. With $C_0$ the nominal counts, $C_{k,i}$ those with only part $k$ drawn (a source kind, or a single source) and $C_{\mathrm{all},i}$ those with every source drawn, the additive prediction and the interaction are

```math
A_i = C_0 + \sum_k \left( C_{k,i} - C_0 \right), \qquad
\sigma^2_{\mathrm{int}} = \operatorname{var}(C_{\mathrm{all}}) - \operatorname{var}(A), \qquad
\Delta_{\mathrm{int}} = \overline{C_{\mathrm{all}}} - \overline{A} .
```

Using $\operatorname{var}(A)$ rather than $\sum_k \sigma^2_k$ cancels the chance covariance between independent parts, which at a few hundred samples can be as large as the interaction.

### Variance share

The page charts each source's variance alone against the variance of all together:

```math
\text{share}_k = \frac{\operatorname{var}(C_k)}{\operatorname{var}(C_{\mathrm{all}})} .
```

The interaction is shown on the same scale. The shares and the interaction need not add to 1: the rest is chance covariance between sources.

### Convergence

With $s$ the sample standard deviation of $n$ in-scope samples, the standard error of the mean is $`s/\sqrt{n}`$. `split_half` is the mean of the second half of the samples minus the mean of the first.

### Resampled readings

A `measured` source resamples $n$ readings with replacement. For a mean, the spread of the resampled value is their population standard deviation over $`\sqrt{n}`$, a factor $`\sqrt{(n-1)/n}`$ below the usual standard error: 9% low at six readings.

## As built

### Guard band

A reading $x$ is true value plus a bias $a$ (`form: offset`) or times $a$ (`form: factor`), with $a$ known to lie in $[a_0 - l,\ a_0 + l]$ from the calibration. It is first widened by $k$ standard deviations of repeatability $s$,

```math
x_w \in \{x - k s,\ x + k s\} \ \text{(absolute)}, \qquad
x_w \in \{x (1 - k s),\ x (1 + k s)\} \ \text{(relative)},
```

then corrected at both ends of the bias:

```math
x_{true} = x_w - a \ \text{(offset)}, \qquad x_{true} = x_w / a \ \text{(factor)}, \qquad a \in \{a_0 - l,\ a_0 + l\}.
```

`true_low` and `true_high` are the smallest and largest of these. How they decide conformance is in the [guide](../guide/as-built.md#guard-band).

### Pooled repeat spread

For points $i$ read $m_i$ times, the spread of the readings within points, pooled over every record of one instrument, is

```math
s = \sqrt{\frac{\sum_i \sum_j (x_{ij} - \bar x_i)^2}{\sum_i (m_i - 1)}}
```

with $\sum_i (m_i - 1)$ degrees of freedom.

### Area weights

With $a_i$ the relative area reading $x_i$ stands for, the reduced value and the number of equally weighted readings that would fix the mean as firmly are

```math
\bar x_a = \frac{\sum a_i x_i}{\sum a_i}, \qquad
n_{eff} = \frac{\left(\sum a_i\right)^2}{\sum a_i^2} .
```

### Pricing by reading

With $F$ the force of the row as a function of its dimension, the residual between pricing each reading and pricing the reduced value $\bar x$ is, in counts on the reference area,

```math
\text{residual} = \text{counts}\!\left(\overline{F(x_i)}\right) - \text{counts}\!\left(F(\bar x)\right).
```

The mean over readings takes the same area weights as the reduction. The as-built total uses $F(\bar x)$.
