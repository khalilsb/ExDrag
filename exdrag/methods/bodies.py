"""Bodies on a plane wall, below and above the boundary-layer edge."""
from math import acos, inf, isclose, log10, pi, radians, sin, sqrt

from .base import coefficient, interpolate, require
from ..empirical import model
from ..schema import AxialBody, Blister, Dome, Rod, Strut, VentPipe, WallBody

# Hoerner (1965), VIII, p. 8-3, Fig. 7: the square-plate markers span h/delta 0.14 to 4.40 (read from the
# scan, +-0.02). The drawn Eq. 1 curve continues to the axis end at 8, but no test confirms it there.
PLATE_DATA = (0.14, 4.4)
PARENT = "Plane-wall drag only: excludes interference with the parent body. Incompressible."


def effective_pressure_ratio(ratio):
    """q_eff/q_e: Hoerner V Eq. 9 inside the layer, VIII Eq. 1 above it. Both give 0.75 at h = delta."""
    return 0.75 * ratio ** (1 / 3) if ratio <= 1 else 1 - 0.25 / ratio


def on_wall(height, s):
    """h/delta of a body standing on the wall."""
    require(s.state == "attached_turbulent", "Requires attached turbulent flow")
    require(s.thickness_m and s.thickness_definition, "Missing upstream thickness or thickness definition")
    return height / s.thickness_m


def within(value, low, high, name):
    require(low <= value <= high or isclose(value, low) or isclose(value, high),
            f"{name} {value:.3g} is outside {low:g} to {high:g}")


def wall_body(g: WallBody, s):
    ratio = on_wall(g.height_m, s)
    low, high = PLATE_DATA
    require(ratio <= high or isclose(ratio, high),
            f"h/delta {ratio:.3g} is above the Fig. 7 data, which end at {high:g}")
    if g.shape == "supplied":
        cd, source, area = g.cd_independent, g.source, g.frontal_area_m2
    else:
        require(ratio >= low or isclose(ratio, low),
                f"h/delta {ratio:.3g} is below the Fig. 7 plate data, which start at {low:g}")
        card = model("hoerner_fig8_7_square_plate")
        cd, source, area = card["cd"], card["source"], g.height_m ** 2
    k = effective_pressure_ratio(ratio)
    return coefficient("hoerner_wall_body_v1", source,
                       f"q_eff/q_e {k:.5g} at h/delta {ratio:.4g}. Plane-wall drag only: excludes interference "
                       "with the parent body, which Hoerner VIII Figs. 20-22 show can change it several times over.",
                       "effective/frontal", s.q_edge_Pa * k, area, cd, s, ratio)


def reynolds(diameter, pressure_ratio, s):
    """Diameter Reynolds number at the effective speed, from the station's own fluid state."""
    fluid = s.flat_plate or s.smooth_wall
    require(fluid is not None, "Needs the station's edge speed, density and viscosity: flat_plate or smooth_wall")
    return fluid.rho_kg_m3 * fluid.Ue_m_s * sqrt(pressure_ratio) * diameter / fluid.mu_Pa_s


def rod(g: Rod, s):
    card = model("hoerner_inclined_rod")
    slope = sin(radians(g.axis_to_flow_deg))
    within(g.axis_to_flow_deg, 20, 90, "Axis angle to the flow")   # Fig. 18 markers merge below 20 degrees
    within(g.length_m / g.diameter_m, 10, inf, "Length/diameter")
    # No upper h/delta limit: a uniform rod loses a fixed sheet of slow air, which fades as the rod grows.
    ratio = on_wall(g.length_m * slope, s)
    k = effective_pressure_ratio(ratio)
    re = reynolds(g.diameter_m, k, s)
    within(re, 1e3, 2e5, "Diameter Reynolds number")
    cd = card["cd_normal"] * slope ** 3 + card["cd_friction"]
    return coefficient("hoerner_rod_v1", card["source"],
                       f"q_eff/q_e {k:.5g} at h/delta {ratio:.4g}, Re_d {re:.3g}. The Fig. 18 readings lie within "
                       f"{card['scatter']:g} of the coefficient. {PARENT}",
                       "effective/diameter_length", s.q_edge_Pa * k, g.diameter_m * g.length_m, cd, s, ratio)


def segment_area(diameter, height):
    """Frontal area of a spherical cap: a circular segment of chord d and height h."""
    radius = (diameter ** 2 / 4 + height ** 2) / (2 * height)
    return radius ** 2 * acos((radius - height) / radius) - (radius - height) * diameter / 2


def dome(g: Dome, s):
    card = model("hoerner_round_dome")
    shape, xs = g.height_m / g.diameter_m, card["h_over_d"]
    within(shape, xs[0], xs[-1], "h/d")
    ratio = on_wall(g.height_m, s)
    # Fig. 17 covers h/delta 1/15 to 1/6 only. Above that the plate tests support the pressure law, not the dome.
    within(ratio, 0.066, PLATE_DATA[1], "h/delta")
    reach = " Above the dome tests, which end at h/delta 0.17: relies on the plate pressure law." if ratio > 0.17 else ""
    k = effective_pressure_ratio(ratio)
    re = reynolds(g.diameter_m, k, s)
    low, high = (interpolate(shape, xs, card[key], "h/d") for key in ("cd_low_re", "cd_high_re"))
    cd = low if re < 1e5 else high
    regime = ("below the critical range" if re < 1e4 else
              f"in the critical range: the higher coefficient is used and it could fall to {high:.3g}" if re < 1e5 else
              f"above the critical range: near its start the coefficient could still rise toward {low:.3g}")
    return coefficient("hoerner_dome_v1", card["source"],
                       f"q_eff/q_e {k:.5g} at h/delta {ratio:.4g}, h/d {shape:.3g}. Re_w {re:.3g} is {regime}.{reach} {PARENT}",
                       "effective/frontal", s.q_edge_Pa * k, segment_area(g.diameter_m, g.height_m), cd, s, ratio)


def blister(g: Blister, s):
    card = model("hoerner_blister")
    fineness = g.length_m / g.height_m
    xs, fs = card["length_over_height"], card["fuselage_length_over_height"]
    within(fineness, xs[0], xs[-1], "Length/height")
    within(g.width_m / g.height_m, 2, 4, "Width/height")
    ratio = on_wall(g.height_m, s)
    within(ratio, 0.2, 7.4, "h/delta")
    k = effective_pressure_ratio(ratio)
    cd = interpolate(fineness, xs, card["cd"], "length/height")
    fuselage = (f"On fuselages Fig. 10 gives {interpolate(fineness, fs, card['fuselage_cd'], 'length/height'):.3g} here"
                if fineness >= fs[0] else f"Fig. 10 has no fuselage point this short; its shortest gives {card['fuselage_cd'][0]:.3g}")
    return coefficient("hoerner_blister_v1", card["source"],
                       f"q_eff/q_e {k:.5g} at h/delta {ratio:.4g}, length/height {fineness:.3g}. {fuselage}. {PARENT}",
                       "effective/frontal", s.q_edge_Pa * k, pi / 4 * g.width_m * g.height_m, cd, s, ratio)


def strut(g: Strut, s):
    card = model("hoerner_streamline_strut")
    thickness = g.thickness_m / g.chord_m
    within(thickness, *card["thickness_over_chord"], "t/c")
    ratio = on_wall(g.height_m, s)
    within(ratio, PLATE_DATA[0], inf, "h/delta")
    k = effective_pressure_ratio(ratio)
    re = reynolds(g.chord_m, k, s)
    within(re, *card["chord_reynolds"], "Chord Reynolds number")
    friction = (card["cf_log"] * log10(re) - card["cf_offset"]) ** -2
    section = 2 * friction * (1 + card["thickness_linear"] * thickness + card["thickness_quartic"] * thickness ** 4)
    factor = card["build"][g.build]
    # The corner keeps only Eq. 12's positive part, on the edge pressure. Its negative part is the drag lost in the
    # slow air at the wall, which the pressure law above already takes off the section.
    corner = card["junction"] * thickness * g.thickness_m ** 2
    area = g.chord_m * g.height_m
    cd = factor * section + corner / (k * area)
    share = corner / (k * area * cd)
    inside = " The strut is inside the boundary layer, where the junction term is high." if ratio < 1 else ""
    spread = (f" Sheet-metal antenna rods measured {card['fabricated_range'][0]:.1f} to {card['fabricated_range'][1]:.1f} "
              "times the section value; poor ones over 3 times." if g.build == "fabricated" else "")
    return coefficient("hoerner_strut_v1", card["source"],
                       f"q_eff/q_e {k:.5g} at h/delta {ratio:.4g}, t/c {thickness:.3g}, Re_c {re:.3g}. Section "
                       f"{section:.4g} x {factor:g} ({g.build}); the wall junction is {share:.0%} of the force, at "
                       f"delta/c {s.thickness_m / g.chord_m:.2g} against about 0.1 in its tests.{inside}{spread} "
                       "Excludes the free tip and interference with the parent body. Incompressible; Mach 0.5 and below.",
                       "effective/chord_height", s.q_edge_Pa * k, area, cd, s, ratio)


def vent_pipe(g: VentPipe, s):
    card = model("hoerner_vent_pipe")
    angle = next((a for a in (30, 90) if isclose(g.axis_to_flow_deg, a)), None)
    printed = card["cd_outer_q"].get(f"{g.section}_{g.end}_{angle}")
    require(printed is not None, f"No test of a {g.section} pipe with a {g.end} end at {g.axis_to_flow_deg:g} "
                                 "degrees to the flow")
    shape = g.height_m / g.diameter_m
    within(shape, *card["height_over_width"], "Height/width")
    ratio = on_wall(g.height_m, s)
    within(ratio, PLATE_DATA[0], inf, "h/delta")
    k = effective_pressure_ratio(ratio)
    re = reynolds(g.diameter_m, k, s)
    within(re, *card["reynolds"], "Diameter Reynolds number")
    source_ratio = card["cd_h_over_delta"]
    cd = printed / effective_pressure_ratio(source_ratio)   # printed on outer q, at that h/delta
    low = card["tested_h_over_delta"]
    reach = f" Below the tests, which began at h/delta {low:g}: relies on the plate pressure law." if ratio < low else ""
    mach = " Upright pipes measured more above Mach 0.5, which is not priced." if angle == 90 else ""
    return coefficient("hoerner_vent_pipe_v1", card["source"],
                       f"q_eff/q_e {k:.5g} at h/delta {ratio:.4g}, height/width {shape:.3g}, Re_d {re:.3g}. C_D is "
                       f"Fig. 31's {printed:g} on outer q, converted at its h/delta {source_ratio:g}. Measured at "
                       f"Mach 0.5.{mach}{reach} No flow through the pipe. {PARENT}",
                       "effective/frontal", s.q_edge_Pa * k, g.diameter_m * g.height_m, cd, s, ratio)


def axial_body(g: AxialBody, s):
    """Friction on the wetted surface plus base pressure, on the edge pressure: the body stands clear of the layer."""
    card = model("stoney_axial_body")
    on_wall(g.diameter_m, s)                                    # attached turbulent flow and a stated thickness
    within(g.length_m / g.diameter_m, *card["length_over_diameter"], "Length/diameter")
    nose = g.nose_length_m / g.diameter_m
    within(nose, card["nose_over_diameter_min"], inf, "Nose length/diameter")
    within(g.nose_length_m / g.length_m, 0, card["nose_over_length_max"], "Nose length/length")
    require(g.clearance_m is None or g.clearance_m >= s.thickness_m,
            "The body must stand clear of the boundary layer: clearance_m is below the station thickness")
    re = reynolds(g.length_m, 1, s)
    within(re, *card["reynolds"], "Length Reynolds number")
    friction = (card["cf_log"] * log10(re) - card["cf_offset"]) ** -2
    area = pi / 4 * g.diameter_m ** 2
    skin = friction * pi * g.diameter_m * (g.length_m - g.nose_length_m / 3) / area   # parabolic nose, no tail taper
    base = card["cd_base"] * (g.base_diameter_m / g.diameter_m) ** 3
    low, high = card["tested_reynolds"]
    reach = f" Outside the checks, which ran at Re_l {low:.2g} to {high:.2g}." if not low <= re <= high else ""
    mach = " A nose this short holds to about Mach 0.6 only." if nose < 1 else " Mach 0.8 and below."
    placed = " No clearance given: taken as clear of the boundary layer." if g.clearance_m is None else ""
    return coefficient("stoney_axial_body_v1", card["source"],
                       f"Re_l {re:.3g}, length/diameter {g.length_m / g.diameter_m:.3g}. Base pressure is "
                       f"{base / (skin + base):.0%} of the force. Free-flight bodies measured {card['check_range'][0]:g} to "
                       f"{card['check_range'][1]:g} times this method.{reach}{mach}{placed} Excludes the stem, incidence, "
                       "flow through the probe and interference with the parent body.",
                       "edge/frontal", s.q_edge_Pa, area, skin + base, s)
