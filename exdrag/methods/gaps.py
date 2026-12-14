"""Two historical limits for blind transverse rectangular grooves."""
from math import isclose, pi
from .base import Unsupported, interpolate, coefficient, immersed, require, transverse
from .joints import effective_pressure
from ..empirical import model
from ..schema import Groove, GrooveCurve


def groove(g: Groove, s):
    transverse(g.edge_to_flow_deg)
    require(g.blind and g.flush and g.section == "rectangular",
            "Only blind rectangular grooves with flush lips are supported")
    d, e = g.depth_m, g.width_m
    # A conservative geometry screen for a long slot, not a Hoerner threshold.
    require(g.length_m / e > 8, "Finite cavity. Long-slot screen requires L/e > 8")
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
