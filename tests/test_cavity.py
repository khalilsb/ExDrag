"""Grooves over a range of widths and circular blind holes, by hand, over their domain and against held-back tests."""
from math import log, pi
from statistics import median
import unittest

from test_engine import one, row
from exdrag.empirical import model

Q, DELTA = 5000.0, .02
SLOT = {"type": "groove_range", "width_m": .01, "depth_m": .005, "length_m": .5, "edge_to_flow_deg": 90,
        "blind": True, "flush": True, "section": "rectangular"}
HOLE = {"type": "cavity", "diameter_m": .0298, "depth_m": .0298 * .3}        # D/delta 1.49, a Fig. 14 curve
# NACA TM 1299 Fig. 17, outer q x planform, mean of two readings: width/delta, then (depth/width, coefficient).
# The markers at 0.120 and 0.123 are entered at 0.125, the start of the method's table.
TM1299 = {32/14: ((.125, .0159), (.245, .015025), (.501, .0126), (.749, .0119), (1.0, .0125)),
          32/78: ((.25, .0100), (.49, .00885), (1.0, .0081)),
          32/67: ((.125, .0106), (.25, .011325), (.50, .0081), (1.0, .0063))}
# Net of smooth-wall friction, edge q x pi D^2/4: depth/diameter, diameter/delta, coefficient.
HIWADA = ((.37, 2.5/.37, .0260), (.37, 2.5/.37, .0251), (.5, 5, .0463), (.5, 5, .0445), (1, 2.5, .0117),
          (.2, 5, .0183), (.5, 2, .0394))
DYBENKO = ((.2, 76/55, .0184), (.47, 76/55, .0389), (.7, 76/55, .0052))


def item(geometry, delta=DELTA, **local):
    m = one("cowling_joint")
    m["case"]["local_flow"]["fuselage_side"] = {"q_edge_Pa": Q, "state": "attached_turbulent", "thickness_m": delta,
                                                "thickness_definition": "delta99", **local}
    m["features"][0]["geometry"] = geometry
    return m


class Base(unittest.TestCase):
    def refused(self, geometry, reason, **local):
        r = row(item(geometry, **local))
        self.assertIsNone(r["counts"])
        self.assertIn(reason, r["note"])

    def projection_and_count(self, geometry):
        m = item(geometry, drag_projection=.8)
        m["features"][0]["count"] = 3
        self.assertAlmostEqual(row(m)["counts"], 3 * .8 * row(item(geometry))["counts"])


class GrooveRange(Base):
    def test_by_hand(self):
        r = row(item(SLOT))                               # e/delta 0.5, d/e 0.5
        self.assertAlmostEqual(r["force_N"], Q * .75 * .5 ** (1/3) * .01 * .5 * .0168)
        self.assertEqual((r["method"], r["basis"]), ("hoerner_groove_range_v1", "effective_width/planform"))
        wide = row(item(SLOT, delta=.005))                # e/delta 2, above the layer
        self.assertAlmostEqual(wide["force_N"], Q * (1 - .25/2) * .01 * .5 * .0168)

    def test_equals_the_deep_groove_where_both_apply(self):
        deep = {**SLOT, "depth_m": .009}
        self.assertAlmostEqual(row(item(deep, delta=.01/.06))["force_N"],
                               row(item({**deep, "type": "groove"}, delta=.01/.06))["force_N"])

    def test_plain_groove_still_refuses_other_widths(self):
        self.refused({**SLOT, "type": "groove", "depth_m": .009}, "reference size/delta is 0.06")
        self.refused({**SLOT, "type": "groove"}, "Between groove limits")

    def test_domain(self):
        for depth in (.00125, .01):
            self.assertIsNotNone(row(item({**SLOT, "depth_m": depth}))["counts"])
        for ratio in (.06, 2.3):
            self.assertIsNotNone(row(item(SLOT, delta=.01/ratio))["counts"])
        self.refused({**SLOT, "depth_m": .0012}, "Depth/width")
        self.refused({**SLOT, "depth_m": .0101}, "Depth/width")
        self.refused(SLOT, "Width/delta", delta=.01/.059)
        self.refused(SLOT, "Width/delta", delta=.01/2.31)
        self.refused({**SLOT, "length_m": .08}, "L/e > 8")
        self.refused({**SLOT, "edge_to_flow_deg": 60}, "transverse")
        self.refused({**SLOT, "blind": False}, "blind")
        self.refused(SLOT, "attached turbulent", state="laminar")

    def test_projection_and_count(self):
        self.projection_and_count(SLOT)

    def test_against_held_back_slots(self):
        """NACA TM 1299: same laboratory as Fig. 20, but none of these points set a coefficient."""
        ratios = []
        for width, points in TM1299.items():
            for depth, measured in points:
                force = row(item({**SLOT, "depth_m": .01 * depth}, delta=.01/width))["force_N"]
                ratios.append(measured / (force / (Q * .01 * .5)))
        self.assertEqual(len(ratios), 12)
        low, high = model("hoerner_groove_range")["check_range"]
        self.assertAlmostEqual(min(ratios), low, delta=.005)
        self.assertAlmostEqual(max(ratios), high, delta=.005)
        self.assertAlmostEqual(median(ratios), .91, delta=.005)


class CircularHole(Base):
    def test_by_hand_on_a_curve_and_between_two(self):
        r = row(item(HOLE))
        self.assertAlmostEqual(r["force_N"], Q * pi * .0298 ** 2 / 4 * .0177)
        self.assertEqual((r["method"], r["basis"]), ("tm1299_cavity_v1", "edge/circular_opening"))
        between = row(item({"type": "cavity", "diameter_m": .04, "depth_m": .012}))        # D/delta 2
        weight = log(2/1.49) / log(2.86/1.49)
        self.assertAlmostEqual(between["coefficient"], .0177 + weight * (.01985 - .0177))

    def test_domain(self):
        def hole(shape, ratio):
            return {"type": "cavity", "diameter_m": DELTA * ratio, "depth_m": DELTA * ratio * shape}
        for shape, ratio in ((.1, .6), (.1, 7.15), (.6, .6), (.6, 7.15), (1.4, .6), (1.4, 2.86)):
            with self.subTest(shape=shape, ratio=ratio):
                self.assertIsNotNone(row(item(hole(shape, ratio)))["counts"])
        for shape, ratio, reason in ((.09, 1, "Depth/diameter"), (1.41, 1, "Depth/diameter"), (.3, .59, "diameter/delta"),
                                     (.3, 7.2, "diameter/delta"), (.61, 2.9, "diameter/delta")):
            with self.subTest(shape=shape, ratio=ratio):
                self.refused(hole(shape, ratio), reason)
        self.refused(HOLE, "attached turbulent", state="laminar")

    def test_projection_and_count(self):
        self.projection_and_count(HOLE)

    def test_against_two_other_laboratories(self):
        ratios = []
        for shape, width, measured in HIWADA + DYBENKO:
            diameter = DELTA * width
            force = row(item({"type": "cavity", "diameter_m": diameter, "depth_m": shape * diameter}))["force_N"]
            ratios.append(measured / (force / (Q * pi * diameter ** 2 / 4)))
        card = model("tm1299_cavity")
        self.assertEqual(len(ratios), 10)
        self.assertAlmostEqual(min(ratios), card["check_range"][0], delta=.005)
        self.assertAlmostEqual(max(ratios), card["check_range"][1], delta=.005)
        self.assertAlmostEqual(median(ratios), card["check_median"], delta=.005)


if __name__ == "__main__":
    unittest.main()
