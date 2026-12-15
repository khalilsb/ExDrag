"""Compact bodies on a plane wall, below and above the boundary-layer edge."""
from math import isclose

from .base import coefficient, require
from ..empirical import model
from ..schema import WallBody

# Hoerner (1965), VIII, p. 8-3, Fig. 7: the square-plate markers span h/delta 0.14 to 4.40 (read from the
# scan, +-0.02). The drawn Eq. 1 curve continues to the axis end at 8, but no test confirms it there.
PLATE_DATA = (0.14, 4.4)


def effective_pressure_ratio(ratio):
    """q_eff/q_e: Hoerner V Eq. 9 inside the layer, VIII Eq. 1 above it. Both give 0.75 at h = delta."""
    return 0.75 * ratio ** (1 / 3) if ratio <= 1 else 1 - 0.25 / ratio


def wall_body(g: WallBody, s):
    require(s.state == "attached_turbulent", "Requires attached turbulent flow")
    require(s.thickness_m and s.thickness_definition, "Missing upstream thickness or thickness definition")
    ratio = g.height_m / s.thickness_m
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
