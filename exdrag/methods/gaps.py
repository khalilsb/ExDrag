"""Blind transverse rectangular grooves and circular blind holes."""
from math import isclose, log, pi
from .base import Unsupported, interpolate, coefficient, immersed, require, transverse
from .bodies import effective_pressure_ratio, on_wall, within
from .joints import effective_pressure
from ..empirical import model
from ..schema import Cavity, Groove, GrooveCurve, GrooveRange


def long_slot(g: Groove):
    transverse(g.edge_to_flow_deg)
    require(g.blind and g.flush and g.section == "rectangular",
            "Only blind rectangular grooves with flush lips are supported")
    # A conservative geometry screen for a long slot, not a Hoerner threshold.
    require(g.length_m / g.width_m > 8, "Finite cavity. Long-slot screen requires L/e > 8")


def groove(g: Groove, s):
    long_slot(g)
    d, e = g.depth_m, g.width_m
    if isinstance(g, GrooveCurve):
        require(g.matched_conditions, "Groove curve conditions not confirmed")
        require(s.state == "attached_turbulent" and s.thickness_m and s.thickness_definition,
                "Requires attached turbulent flow and documented thickness")
        ratio = e/s.thickness_m
        require(isclose(ratio, g.width_over_delta, rel_tol=1e-6),
                "Width/delta does not match source curve")
        cd = interpolate(d/e, g.depth_over_width, g.cd_edge, "depth/width")
        return coefficient("groove_curve_v1", g.source, "User-supplied groove data.",
                           "edge/planform", s.q_edge_Pa, e*g.length_m, cd, s, ratio)
    if d/e > 0.7 and not isclose(d/e, 0.7):
        size, fig, basis = e, 20, "effective_width/planform"
    elif e/d > 7 and not isclose(e/d, 7):
        size, fig, basis = d, 21, "effective_depth/frontal"
    else:
        raise Unsupported("Between groove limits. Supply a matched groove_curve")
    ratio = immersed(s, size)
    require(isclose(ratio, 0.06, rel_tol=1e-6),
            f"Fig. {fig} reference size/delta is 0.06. Got {ratio:.6g}. Supply matched data")
    card = model(f"hoerner_groove_{fig}")
    return coefficient(f"hoerner_groove_{fig}_v1", card["source"],
                       "Asymptotic chart reading only. Confirm geometry and flow before use.",
                       basis, effective_pressure(s.q_edge_Pa, ratio), size*g.length_m, card["cd"], s, ratio)


def groove_range(g: GrooveRange, s):
    long_slot(g)
    card = model("hoerner_groove_range")
    depths, (low, high) = card["depth_over_width"], card["check_range"]
    ratio = on_wall(g.width_m, s)
    within(ratio, *card["width_over_delta"], "Width/delta")
    shape = g.depth_m / g.width_m
    within(shape, depths[0], depths[-1], "Depth/width")
    k = effective_pressure_ratio(ratio)
    return coefficient("hoerner_groove_range_v1", card["source"],
                       f"q_eff/q_e {k:.5g} at width/delta {ratio:.4g}, depth/width {shape:.3g}. Slots at width/delta 0.41 to "
                       f"2.29 (NACA TM 1299, same laboratory) measured {low:.2f} to {high:.2f} times this estimate. At "
                       "width/delta 4.5 a separate laboratory measured 2.4 times it. Incompressible.",
                       "effective_width/planform", s.q_edge_Pa * k, g.width_m * g.length_m,
                       interpolate(shape, depths, card["cd"], "depth/width"), s, ratio)


def published_cavity(g: Cavity, s):
    """TM 1299 Fig. 14, linear in h/D along each curve and in log(D/delta) between curves."""
    card = model("tm1299_cavity")
    ratio, shape = on_wall(g.diameter_m, s), g.depth_m / g.diameter_m
    within(shape, 0.1, 1.4, "Depth/diameter")
    curves = [c for c in card["curves"] if shape <= c["h_over_d"][-1] * (1 + 1e-9)]
    widths = [c["d_over_delta"] for c in curves]
    within(ratio, widths[0], widths[-1], f"At depth/diameter {shape:.3g}, diameter/delta")
    cds = [interpolate(shape, c["h_over_d"], c["cd"], "depth/diameter") for c in curves]
    cd = interpolate(log(min(max(ratio, widths[0]), widths[-1])), [log(w) for w in widths], cds, "diameter/delta")
    low, high = card["check_range"]
    return coefficient("tm1299_cavity_v1", card["source"],
                       f"Depth/diameter {shape:.3g}, diameter/delta {ratio:.4g}. Two other laboratories measured {low:.2f} to "
                       f"{high:.2f} times this estimate, median {card['check_median']:.2f}. Tests ended at a diameter Reynolds "
                       "number of 1.6e5; above it the estimate may be high. Incompressible.",
                       "edge/circular_opening", s.q_edge_Pa, pi * g.diameter_m ** 2 / 4, cd, s, ratio)


def cavity(g, s):
    """Sharp circular blind cavity with vertical walls and flat bottom."""
    require(g.matched_conditions, "Circular cavity curve conditions not confirmed")
    require(s.state == "attached_turbulent" and s.thickness_m and s.thickness_definition,
            "Requires attached turbulent flow and documented thickness")
    ratio = g.diameter_m/s.thickness_m
    require(isclose(ratio, g.diameter_over_delta, rel_tol=1e-6),
            "Diameter/delta does not match source curve")
    cd = interpolate(g.depth_m/g.diameter_m, g.depth_over_diameter, g.cd_edge, "depth/diameter")
    return coefficient("cavity_curve_v1", g.source, "User-supplied circular blind cavity data.",
                       "edge/circular_opening", s.q_edge_Pa, pi*g.diameter_m**2/4, cd, s, ratio)
