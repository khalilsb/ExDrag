"""Direct drag for specific transverse joints, sharp strips and isolated brazier heads."""
from math import isclose, radians, sin

from .base import interpolate, coefficient, immersed, require, transverse
from .bodies import on_wall, within
from ..empirical import model
from ..schema import SheetJoint, Joint, Lap, Rivet, SharpStrip, TabulatedStep

TN = "NACA TN 695, pp. 15–16"
HOERNER = "Hoerner (1965), V, eqs. 9–10"


def effective_pressure(q_edge, ratio):
    return q_edge * 0.75 * ratio ** (1 / 3)


def tn695(g: Lap | Rivet, s):
    if isinstance(g, Lap):
        transverse(g.edge_to_flow_deg)
        require(g.signed_height_m < 0 and g.profile == "inside_intended_contour",
                "TN 695 requires a plain aft lap within the intended contour")
        h = -g.signed_height_m
        area, card, method = h * g.length_m, model("tn695_aft_lap"), "tn695_plain_aft_lap_v1"
    else:
        h = g.height_m
        area, card, method = g.frontal_area_m2, model("tn695_brazier"), "tn695_brazier_v1"
    ratio = immersed(s, h)
    require(s.velocity_profile == "one_seventh_power", "Declare one_seventh_power profile")
    q_top = s.q_edge_Pa * ratio ** (2/7)
    return coefficient(method, card["source"], "Historical turbulent estimate. No transition or interaction.",
                       "height_top/frontal", q_top, area, card["cd"], s, ratio)


def forward_joint(g: Joint, s):
    transverse(g.edge_to_flow_deg)
    require(g.signed_height_m > 0 and g.shape in ("fig10c", "fig10g"),
            "Requires a matching forward-facing Fig. 10 c or g joint")
    ratio = immersed(s, g.signed_height_m)
    card = model("hoerner_joint")
    return coefficient("hoerner_forward_joint_v1", card["source"],
                       "Approximate sharp sheet joint only. Verify the source sketch.",
                       "effective/frontal", effective_pressure(s.q_edge_Pa, ratio),
                       g.length_m*g.signed_height_m, card["cd"], s, ratio)


def sheet_joint(g: SheetJoint, s):
    transverse(g.edge_to_flow_deg)
    require(g.matched_profile and g.signed_height_m > 0,
            "Confirm a forward-facing Fig. 10 profile with positive sheet thickness")
    ratio = immersed(s, g.signed_height_m)
    card = model("hoerner_10" + g.sketch)
    return coefficient("hoerner_fig10_" + g.sketch + "_v1", card["source"],
                       "Printed coefficient. Use sheet thickness h and the illustrated orientation.",
                       "effective/sheet_frontal", effective_pressure(s.q_edge_Pa, ratio),
                       g.length_m*g.signed_height_m, card["cd"], s, ratio)


def sharp_strip(g: SharpStrip, s):
    card = model("hoerner_sharp_strip")
    angle = min(g.edge_to_flow_deg, 180 - g.edge_to_flow_deg)
    within(angle, *card["edge_to_flow_deg"], "Edge angle to the flow")
    ratio = on_wall(g.height_m, s)
    within(ratio, *card["h_over_delta"], "h/delta")
    low, high = card["check_range"]
    untested = "" if g.section == "plate" else " That check covers the thin plate only, not this section."
    # The force normal to the strip follows the normal flow component, sin^2. Its streamwise part is on the
    # projected frontal area, height x length x sin.
    slope = 1.0 if isclose(angle, 90) else sin(radians(angle))
    oblique = ""
    if slope < 1:
        least, most = card["oblique_range"]
        oblique = (f" Oblique at {angle:.4g} degrees: {card['cd'][g.section]:g} x sin^2, on the frontal area. Yawed cylinders near "
                   f"a wall measured {least:.3g} to {most:.3g} times sin^2; no oblique sharp strip was measured. "
                   "Leaves out friction along the strip.")
    return coefficient("hoerner_sharp_strip_v1", card["source"],
                       f"h/delta {ratio:.4g}. Thin strips on a NACA 0012 (NACA TR 446) measured {low:.2g} to {high:.2g} "
                       f"times this estimate, median {card['check_median']:.2g}, with delta estimated.{untested}{oblique} "
                       "Excludes shelter between strips in line and pressure-gradient effects. Incompressible.",
                       "effective/frontal", effective_pressure(s.q_edge_Pa, ratio), g.height_m * g.length_m * slope,
                       card["cd"][g.section] * slope ** 2, s, ratio)


def curve(g: TabulatedStep, s):
    transverse(g.edge_to_flow_deg)
    require(g.matched_conditions, "Step curve conditions not confirmed")
    require(g.signed_height_m != 0 and (g.signed_height_m > 0) == (g.facing == "forward"),
            "Step direction does not match the curve")
    h = abs(g.signed_height_m)
    ratio = immersed(s, h)
    cd = interpolate(ratio, g.h_over_delta, g.cd_edge, "h/delta")
    return coefficient("step_curve_v1", g.source, "User-supplied edge-pressure curve.",
                       "edge/frontal", s.q_edge_Pa, h*g.length_m, cd, s, ratio)
