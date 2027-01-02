"""Sharp-edged strips, by hand and against independent tests: an airfoil with strips, and a yawed cylinder."""
import unittest
from math import cos, radians, sin
from statistics import median

from test_engine import evaluate, one, row
from exdrag.empirical import model
from exdrag.methods.bodies import effective_pressure_ratio

Q, DELTA = 5000.0, .02
STRIP = {"type": "sharp_strip", "height_m": .004, "length_m": .5, "edge_to_flow_deg": 90, "section": "plate"}
# NACA TR 446 (Jacobs), p. 117: thin sheet strips across the span of a NACA 0012 at Re_c 3.1e6 and C_L 0.2.
# Added profile drag on strip frontal area and freestream q. One row per surface and station (fraction of chord).
HEIGHTS = (.0004, .001, .002, .005, .0125)   # over chord
TR446 = {
    ("upper", .05): (1.0, 1.1, 1.8, 1.9, 2.4), ("upper", .15): (None, .8, 2.3, 2.0, 2.9),
    ("upper", .30): (None, .7, 1.2, 1.5, 2.2), ("upper", .65): (None, None, .9, .9, 1.4),
    ("lower", .05): (1.0, .6, .7, .7, .8), ("lower", .15): (None, .8, 1.2, 1.3, 1.5),
    ("lower", .30): (None, .7, 1.1, 1.1, 1.5), ("lower", .65): (None, None, 1.0, .8, 1.2),
}
# TR 446 Table I, (V/V_inf)^2 at C_L 0 and 0.5.
V2_CL0 = {.05: 1.38, .15: 1.41, .30: 1.36, .65: 1.14}
V2_CL05 = {"upper": {.05: 2.29, .15: 1.89, .30: 1.61, .65: 1.24},
           "lower": {.05: .68, .15: .98, .30: 1.06, .65: 1.03}}
# Arie et al. (1978), Fig. 11: pressure drag / cos^2(yaw) of a cylinder, by clearance from the wall in diameters and
# yaw in degrees. Force normal to the axis, on freestream q and diameter.
ARIE = {.015: {0: .770, 60: .745}, .05: {30: .810, 45: .825}, .22: {0: .930, 30: .930, 45: .915, 60: .885},
        .33: {0: 1.050, 30: 1.005, 45: .975, 60: .940}, .53: {0: 1.185, 30: 1.120, 45: 1.050, 60: 1.060}}


def strip(geometry=STRIP, delta=DELTA, q=Q, **flow):
    m = one("cowling_joint")
    m["case"]["local_flow"]["fuselage_side"] = {"q_edge_Pa": q, "state": "attached_turbulent", "thickness_m": delta,
                                                "thickness_definition": "delta99", **flow}
    m["features"][0]["geometry"] = geometry
    return m


def tr446_points(delta_factor=1):
    """(station, local q ratio, h/c, delta/c, measured) for the points inside the layer.

    delta is not measured in TR 446: a flat-plate one-fifth-power delta99, turbulent from the leading edge,
    at the local speed. The local speed is interpolated linearly in C_L.
    """
    for (side, x), values in TR446.items():
        v2 = V2_CL0[x] + .4 * (V2_CL05[side][x] - V2_CL0[x])
        delta = delta_factor * .354 * x * (3.1e6 * x * v2 ** .5) ** -.2
        for h, measured in zip(HEIGHTS, values):
            if measured is not None and h <= delta:
                yield x, v2, h, delta, measured


class SharpStrip(unittest.TestCase):
    def refused(self, geometry, reason, **flow):
        r = row(strip(geometry, **flow))
        self.assertIsNone(r["counts"])
        self.assertIn(reason, r["note"])

    def test_by_hand(self):
        r = row(strip())
        self.assertAlmostEqual(r["force_N"], Q * .75 * .2 ** (1 / 3) * .004 * .5 * 1.25)
        self.assertEqual((r["method"], r["basis"]), ("hoerner_sharp_strip_v1", "effective/frontal"))
        self.assertAlmostEqual(r["area_basis_m2"], .002)
        for text in ("h/delta 0.2.", "NACA TR 446", "0.68 to 1.9 times", "median 1.1,", "Incompressible"):
            self.assertIn(text, r["note"])
        self.assertNotIn("thin plate only", r["note"])

    def test_each_section_takes_its_figure_9_coefficient(self):
        printed = {"plate": 1.25, "square": 1.2, "triangle": 1.0, "vertical_front": 1.28, "vertical_back": 1.03}
        self.assertEqual(model("hoerner_sharp_strip")["cd"], printed)
        for section, cd in printed.items():
            r = row(strip({**STRIP, "section": section}))
            with self.subTest(section=section):
                self.assertEqual(r["coefficient"], cd)
                self.assertEqual("thin plate only" in r["note"], section != "plate")
        with self.assertRaises(ValueError):
            evaluate(strip({**STRIP, "section": "half_round"}))

    def test_projection_and_count(self):
        single = row(strip())["counts"]
        m = strip(drag_projection=.8)
        m["features"][0]["count"] = 3
        self.assertAlmostEqual(row(m)["counts"], 3 * .8 * single)

    def test_domain(self):
        for ratio in (.075, 1.0):
            self.assertIsNotNone(row(strip({**STRIP, "height_m": ratio * DELTA}))["counts"])
        self.refused({**STRIP, "height_m": .074 * DELTA}, "h/delta")
        self.refused({**STRIP, "height_m": 1.01 * DELTA}, "h/delta")
        for angle in (0, 30, 44.9, 135.1, 180):
            self.refused({**STRIP, "edge_to_flow_deg": angle}, "Edge angle to the flow")
        self.refused(STRIP, "attached turbulent", state="laminar")

    def test_oblique_by_hand(self):
        across = row(strip())
        for angle in (45, 60, 89, 120, 135):
            r, s = row(strip({**STRIP, "edge_to_flow_deg": angle})), sin(radians(angle))
            with self.subTest(angle=angle):
                self.assertAlmostEqual(r["force_N"], Q * .75 * .2 ** (1 / 3) * .004 * .5 * 1.25 * s ** 3)
                self.assertAlmostEqual(r["area_basis_m2"], .002 * s)
                self.assertAlmostEqual(r["coefficient"], 1.25 * s ** 2)
                self.assertLess(r["force_N"], across["force_N"])
                self.assertIn("0.89 to 1.05 times sin^2", r["note"])
        self.assertNotIn("Oblique", across["note"])

    def test_oblique_law_against_a_yawed_cylinder(self):
        """Held back: another laboratory, a round section near a wall. The catalog card quotes these statistics."""
        card, ratios, beyond = model("hoerner_sharp_strip"), [], []
        across = row(strip())["coefficient"]
        for clearance, readings in ARIE.items():
            normal = readings.get(0, .75 * (1 + clearance))    # no 0 degree point at 0.05: the authors' fitted line
            for yaw, cd_over_cos2 in readings.items():
                if yaw == 60:       # 30 degrees to the flow, outside the domain: against the law itself
                    beyond.append(cd_over_cos2 / normal)
                elif yaw:
                    r = row(strip({**STRIP, "edge_to_flow_deg": 90 - yaw}))
                    measured = cd_over_cos2 * cos(radians(yaw)) ** 2 / normal
                    ratios.append(measured / (r["coefficient"] / across))
        self.assertEqual((len(ratios), len(beyond)), (8, 4))
        self.assertAlmostEqual(min(beyond), .89, delta=.005)
        self.assertAlmostEqual(max(beyond), .97, delta=.005)
        self.assertAlmostEqual(median(ratios), card["oblique_median"], delta=.005)
        for found, quoted in zip((min(ratios), max(ratios)), card["oblique_range"]):
            self.assertAlmostEqual(found, quoted, delta=.005)

    def test_against_naca_tr_446(self):
        """Held back: another laboratory, on an airfoil. The catalog card quotes these statistics."""
        card, q_inf, ratios = model("hoerner_sharp_strip"), 1000.0, []
        for _, v2, h, delta, measured in tr446_points():
            r = row(strip({**STRIP, "height_m": h, "length_m": 1.0}, delta=delta, q=q_inf * v2))
            ratios.append(measured / (r["force_N"] / (q_inf * h)))     # chord 1 m
        self.assertEqual(len(ratios), 19)
        self.assertAlmostEqual(median(ratios), card["check_median"], delta=.005)
        for found, quoted in zip((min(ratios), max(ratios)), card["check_range"]):
            self.assertAlmostEqual(found, quoted, delta=.005)

    def measured_over_law(self, delta_factor=1, station=None):
        return [measured / (1.25 * effective_pressure_ratio(h / delta) * v2)
                for x, v2, h, delta, measured in tr446_points(delta_factor) if station in (None, x)]

    def test_tr_446_agreement_depends_on_the_estimated_delta(self):
        """The statistics that docs/theory/methods.md tabulates."""
        for factor, count, middle, low, high in ((1, 19, 1.13, .68, 1.88), (.5, 12, .89, .66, 1.42),
                                                 (2, 26, 1.41, .79, 2.37)):
            ratios = self.measured_over_law(factor)
            with self.subTest(delta_factor=factor):
                self.assertEqual(len(ratios), count)
                for found, quoted in ((median(ratios), middle), (min(ratios), low), (max(ratios), high)):
                    self.assertAlmostEqual(found, quoted, delta=.005)

    def test_tr_446_aft_station_reads_above_the_estimate(self):
        ratios = self.measured_over_law(station=.65)
        self.assertEqual(len(ratios), 5)
        self.assertAlmostEqual(min(ratios), 1.06, delta=.005)
        self.assertAlmostEqual(max(ratios), 1.79, delta=.005)


if __name__ == "__main__":
    unittest.main()
