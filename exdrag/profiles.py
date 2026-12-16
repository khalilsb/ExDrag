"""Reduce an extracted wall-normal profile to boundary-layer edge, thickness and quality values.

The edge follows Griffin, Fu and Moin (2021), Phys. Rev. Fluids 6, 024608: the measured velocity is
compared with an inviscid velocity reconstructed from the static pressure (Eq. 11). The outer-velocity
edge is computed alongside it, and their disagreement is a quality signal, as is the change of the
edge when the profile is cut shorter (edge_shift). Inputs are SI arrays from
the wall outward, in the local wall frame: u tangential, v wall-normal.

ExDrag choices, not prescribed by the paper:
- Compressible data use an isentropic expansion from the sample of maximum total pressure. The
  paper's Appendix D form, read with the profile's own static enthalpy, is raised by viscous heating
  inside the layer, and on an adiabatic wall with recovery factor 0.89 places the edge at 0.59 delta99.
- Total pressure is assumed uniform outside the layer, which a slipstream or shock violates.
- The edge speed and density are the reconstructed inviscid values at the edge, so u = 0.99 Ue there.
- Displacement and momentum thickness are density weighted and truncated at delta99.
"""
from dataclasses import dataclass
from math import isfinite, sqrt

THRESHOLD = 0.99
MIN_SAMPLES = 10        # samples strictly inside the layer
MIN_EXTENT = 1.2        # profile top over delta99
REBOUND = 0.01          # fall below THRESHOLD - REBOUND after the edge makes it ambiguous
STABILITY_CUT = 0.75    # edge stability: the profile reduced again up to this fraction of its height


@dataclass(frozen=True)
class Reduction:
    edge_method: str
    delta99_m: float | None = None
    Ue_m_s: float | None = None
    rho_e_kg_m3: float | None = None
    q_e_Pa: float | None = None
    delta_star_m: float | None = None
    theta_m: float | None = None
    shape_factor: float | None = None
    cf: float | None = None
    outer_delta99_m: float | None = None
    edge_disagreement: float | None = None
    interpolation_error: float | None = None
    samples_in_layer: int = 0
    rejection: str | None = None


def inviscid_velocity(u, p, v, rho, gamma=None):
    """Reconstructed inviscid tangential velocity U_I at each sample. See inviscid_state."""
    return inviscid_state(u, p, v, rho, gamma)[0]


def inviscid_state(u, p, v, rho, gamma=None):
    """Reconstructed inviscid tangential velocity U_I and density at each sample, from P and V only.

    Incompressible (gamma None, constant rho), Griffin et al. Eq. 11 with P_o,ref = max P_o:
        U_I^2 = (2/rho)(P_o,ref - P) - V^2,  P_o = P + rho (u^2 + v^2)/2.
    Compressible perfect gas, reference sample r of maximum total pressure, isentropic from r:
        U_I^2 = 2 (h_o,r - h_r (P/P_r)^((gamma-1)/gamma)) - V^2,  h = gamma/(gamma-1) P/rho.
    The inviscid density is constant, or rho_r (P/P_r)^(1/gamma). A negative radicand gives zero.
    """
    if gamma is None:
        total = [pi + .5*rho[0]*(ui*ui + vi*vi) for ui, vi, pi in zip(u, v, p)]
        ref = max(total)
        return [sqrt(max(0.0, 2/rho[0]*(ref - pi) - vi*vi)) for vi, pi in zip(v, p)], [rho[0]]
    k = gamma/(gamma - 1)
    total = [pi*(1 + (ui*ui + vi*vi)/(2*k*pi/ri))**k for ui, vi, pi, ri in zip(u, v, p, rho)]
    r = total.index(max(total))
    h_ref = k*p[r]/rho[r]
    h0_ref = h_ref + .5*(u[r]**2 + v[r]**2)
    return ([sqrt(max(0.0, 2*(h0_ref - h_ref*(pi/p[r])**(1/k)) - vi*vi)) for vi, pi in zip(v, p)],
            [rho[r]*(pi/p[r])**(1/gamma) for pi in p])


def _edge(y, ratio):
    """First crossing of THRESHOLD searching from the wall, linear in y. Returns (delta, i) or None."""
    for i in range(len(y) - 1):
        a, b = ratio[i], ratio[i + 1]
        if a < THRESHOLD <= b:
            return y[i] + (y[i + 1] - y[i])*(THRESHOLD - a)/(b - a), i
    return None


def _at(y, values, i, delta):
    return values[i] + (values[i + 1] - values[i])*(delta - y[i])/(y[i + 1] - y[i])


def _integrals(y, u, rho, i, delta, Ue, rho_e):
    """Exact integrals of piecewise-linear u and rho from the wall to delta.

    delta* = int (1 - f) dy and theta = int f (1 - u/Ue) dy, with f = rho u / (rho_e Ue).
    """
    ys = [*y[:i + 1], delta]
    us = [*u[:i + 1], _at(y, u, i, delta)]
    rs = [*rho[:i + 1], _at(y, rho, i, delta)] if len(rho) > 1 else [rho[0]]*len(ys)
    displacement = momentum = 0.0
    for k in range(len(ys) - 1):
        w = ys[k + 1] - ys[k]
        a0, a1 = us[k]/Ue, us[k + 1]/Ue
        r0, r1 = rs[k]/rho_e, rs[k + 1]/rho_e
        # int of products of linear functions on one interval
        f = (2*r0*a0 + r0*a1 + r1*a0 + 2*r1*a1)/6
        ffa = (3*r0*a0*a0 + r0*a0*a1*2 + r1*a0*a0 + r0*a1*a1 + r1*a0*a1*2 + 3*r1*a1*a1)/12
        displacement += w*(1 - f)
        momentum += w*(f - ffa)
    return displacement, momentum


def _reduce(y, u, v, p, rho, gamma, tau_wall):
    if p is None:
        top = u[-1]
        ratio = [ui/top for ui in u] if top > 0 else None
        found = _edge(y, ratio) if ratio else None
        if found is None:
            return Reduction("outer_only", rejection="No edge: u never reaches 0.99 of the outer speed")
        delta, i = found
        if max(ratio) > 1 + REBOUND or any(r < THRESHOLD - REBOUND for r in ratio[i + 1:]):
            return Reduction("outer_only", delta99_m=delta,
                             rejection="Ambiguous edge: no outer plateau. Supply static pressure.")
        Ue, method = top, "outer_only"
        rho_e = _at(y, rho, i, delta) if len(rho) > 1 else rho[0]
    else:
        ui, rho_i = inviscid_state(u, p, v, rho, gamma)
        ratio = [a/b if b > 0 else 0.0 for a, b in zip(u, ui)]
        found = _edge(y, ratio)
        method = "reconstructed" if gamma is None else "reconstructed_compressible"
        if found is None:
            return Reduction(method, rejection="No edge: u/U_I never reaches 0.99")
        delta, i = found
        if any(r < THRESHOLD - REBOUND for r in ratio[i + 1:]):
            return Reduction(method, delta99_m=delta, rejection="Ambiguous edge: u/U_I falls back below 0.98")
        Ue = _at(y, ui, i, delta)
        # The edge state is inviscid: velocity and density both come from the reconstruction.
        rho_e = _at(y, rho_i, i, delta) if len(rho_i) > 1 else rho_i[0]
    displacement, momentum = _integrals(y, u, rho, i, delta, Ue, rho_e)
    q = .5*rho_e*Ue*Ue
    return Reduction(method, delta, Ue, rho_e, q, displacement, momentum, displacement/momentum,
                     None if tau_wall is None else tau_wall/q, samples_in_layer=i)


def reduce_profile(y, u, *, v=None, p=None, rho, gamma=None, tau_wall=None):
    """Edge, thickness and quality of one profile.

    rho is a one-element list for constant density, or one value per sample. Give gamma, p and a
    density per sample for the compressible reconstruction. Without p only the outer-velocity edge
    is available, and the result says so in edge_method.
    """
    n = len(y)
    v = list(v) if v is not None else [0.0]*n
    if any(len(a) != n for a in (u, v) + ((p,) if p is not None else ())) or len(rho) not in (1, n):
        raise ValueError("Profile arrays must have equal length")
    if gamma is not None and (p is None or len(rho) != n):
        raise ValueError("The compressible reconstruction needs pressure and density at every sample")
    if gamma is None and p is not None and len(rho) != 1:
        raise ValueError("Give gamma for a variable-density profile. Bernoulli needs constant density.")
    values = [*y, *u, *v, *rho, *(p or ()), *([] if tau_wall is None else [tau_wall])]
    if not all(isfinite(x) for x in values) or any(r <= 0 for r in rho):
        raise ValueError("Profile values must be finite with positive density")
    if y[0] != 0 or u[0] != 0 or any(a >= b for a, b in zip(y, y[1:])):
        raise ValueError("Start at the wall with no slip, and increase y")

    if tau_wall is not None and tau_wall <= 0:
        return Reduction("none", rejection=f"Separated: wall shear {tau_wall:g} Pa")
    if any(ui < 0 for ui in u):
        return Reduction("none", rejection="Separated: reversed tangential velocity in the profile")
    result = _reduce(y, u, v, p, rho, gamma, tau_wall)
    if result.rejection:
        return result
    delta = result.delta99_m
    inside = sum(1 for yi in y if 0 < yi < delta)
    outer = _reduce(y, u, v, None, rho, None, None)
    disagreement = (None if p is None or outer.rejection
                    else abs(outer.delta99_m - delta)/delta)
    error = _richardson(y, u, v, p, rho, gamma, result)
    checked = dict(samples_in_layer=inside, outer_delta99_m=outer.delta99_m,
                   edge_disagreement=disagreement, interpolation_error=error)
    if inside < MIN_SAMPLES:
        return _replace(result, **checked, rejection=f"Under-resolved: {inside} samples inside the layer, "
                                                     f"{MIN_SAMPLES} required")
    if y[-1] < MIN_EXTENT*delta:
        return _replace(result, **checked, rejection=f"Profile ends at {y[-1]/delta:.3g} delta99. "
                                                     f"Extend it to {MIN_EXTENT} delta99")
    return _replace(result, **checked)


def edge_shift(full, y, u, *, v=None, p=None, rho, gamma=None, cut=STABILITY_CUT):
    """Edge stability of an accepted profile: (shift, None) or (None, reason).

    The profile is reduced again on the samples up to *cut* of its height, and shift is the
    relative change of delta99. A line whose edge is set by where it ends (it stops inside a wake,
    another body's layer or a slipstream, where total pressure is not uniform) moves; a line that
    reaches uniform outer flow does not. reason is given when the cut line cannot be tested: it
    would end below MIN_EXTENT delta99, or its reduction is rejected.
    """
    top = cut*y[-1]
    if top < MIN_EXTENT*full.delta99_m:
        return None, (f"Profile ends at {y[-1]/full.delta99_m:.3g} delta99, too short to test the edge "
                      f"at {cut:g} of its height. Extend it to {MIN_EXTENT/cut:.3g} delta99")
    n = sum(1 for yi in y if yi <= top)
    pick = lambda a: None if a is None else list(a[:n])
    short = reduce_profile(pick(y), pick(u), v=pick(v), p=pick(p),
                           rho=rho if len(rho) == 1 else pick(rho), gamma=gamma)
    if short.rejection:
        return None, f"Unstable edge: cut to {cut:g} of its height, the line is rejected ({short.rejection})"
    return abs(short.delta99_m/full.delta99_m - 1), None


def _replace(result, **changes):
    return Reduction(**{**result.__dict__, **changes})


def _richardson(y, u, v, p, rho, gamma, full):
    """Largest relative change in delta99, delta* or theta at half resolution, divided by 3.

    Linear interpolation and the trapezoidal integrals are second order, so the half-resolution
    difference over 2^2 - 1 estimates the error of the full-resolution value.
    """
    keep = list(range(0, len(y), 2))
    if keep[-1] != len(y) - 1:
        keep.append(len(y) - 1)
    pick = lambda a: None if a is None else [a[k] for k in keep]
    half = _reduce(pick(y), pick(u), pick(v), pick(p), pick(rho) if len(rho) > 1 else rho, gamma, None)
    if half.rejection:
        return None
    pairs = ((full.delta99_m, half.delta99_m), (full.delta_star_m, half.delta_star_m),
             (full.theta_m, half.theta_m))
    return max(abs(a - b)/a for a, b in pairs)/3


def mesh_difference(fine: Reduction, coarse: Reduction):
    """Relative change from the fine to the coarse mesh in delta99, theta and, when both have it, Cf."""
    fields = ["delta99_m", "theta_m"] + (["cf"] if fine.cf is not None and coarse.cf is not None else [])
    return {name: abs(getattr(coarse, name) - getattr(fine, name))/abs(getattr(fine, name)) for name in fields}
