"""Probe heads along the flow: the build-up by hand, its limits, and free-flight bodies it was not set from."""
import unittest
from math import log10, pi
from statistics import median

from test_engine import evaluate, row
from test_fittings import MU, RHO, fitting
from exdrag.empirical import model

HEAD = {"type": "axial_body", "diameter_m": .025, "length_m": .25, "nose_length_m": .05, "base_diameter_m": .025}
# NACA TN 4201, total drag in free flight at Mach 0.8 (0.83 for the last), on frontal area, mean of two readings where
# there are two: (l/d, nose l/d, Re_l in millions, base/frontal area, fin area/frontal area, fin chord/l, C_D).
FLIGHT = [(15.60, 3.60, 5.6, 1.00, 6.36, .0801, .3065), (8.91, 7.13, 8.0, 1.00, 11, .1, .2453),
          (10.63, 7.13, 7.8, 1.00, 11, .1, .2790), (12.13, 7.13, 7.8, 1.00, 11, .0989, .2812),
          (8.91, 7.13, 7.7, .49, 11, .1, .1500), (8.91, 7.13, 7.8, .49, 11, .1, .1705),
          (12.13, 7.13, 7.8, .49, 11, .0989, .2010), (12.13, 7.13, 7.8, .49, 11, .0989, .2108),
          (12.13, 7.13, 7.8, .19, 11, .0989, .1500), (12.13, 7.13, 7.8, .19, 11, .0989, .1638),
          (10.63, 7.13, 7.7, 0, 11, .1128, .1409), (12.13, 7.13, 8.1, 0, 11, .0989, .1420)]


def friction(re):
    return (3.46 * log10(re) - 5.6) ** -2


class AxialBody(unittest.TestCase):
    def refused(self, change, reason, **flow):
        r = row(fitting({**HEAD, **change}, **flow))
        self.assertIsNone(r["counts"])
        self.assertIn(reason, r["note"])

    def test_by_hand(self):
        r = row(fitting(HEAD))
        skin = friction(RHO * 100 * .25 / MU) * pi * .025 * (.25 - .05 / 3)
        self.assertAlmostEqual(r["force_N"], 5000 * (skin + .135 * pi / 4 * .025 ** 2))
        self.assertEqual((r["method"], r["basis"]), ("stoney_axial_body_v1", "edge/frontal"))
        self.assertAlmostEqual(r["area_basis_m2"], pi / 4 * .025 ** 2)
        for text in ("No clearance given", "Outside the checks", "Mach 0.8", "interference with the parent body"):
            self.assertIn(text, r["note"])
        self.assertIn("Mach 0.6", row(fitting({**HEAD, "nose_length_m": .0125}))["note"])

    def test_base_drag_falls_with_the_cube_of_the_base_diameter(self):
        full, half, none = (row(fitting({**HEAD, "base_diameter_m": d}))["coefficient"] for d in (.025, .0125, 0))
        self.assertAlmostEqual(full - none, .135)
        self.assertAlmostEqual(half - none, .135 / 8)

    def test_against_free_flight_bodies(self):
        """Held back: total drag by deceleration. The fins' friction is taken off with the same law."""
        ratios = []
        for fineness, nose, millions, base, fins, chord, measured in FLIGHT:
            re = millions * 1e6
            g = {"type": "axial_body", "diameter_m": 1.0, "length_m": fineness, "nose_length_m": nose,
                 "base_diameter_m": base ** .5}
            r = row(fitting(g, speed=re * MU / (RHO * fineness)))
            ratios.append((measured - fins * friction(re * chord)) / r["coefficient"])
        card = model("stoney_axial_body")
        self.assertEqual([round(min(ratios), 2), round(max(ratios), 2)], card["check_range"])
        self.assertAlmostEqual(median(ratios), card["check_median"], delta=.005)

    def test_domain(self):
        self.refused({"length_m": .14}, "Length/diameter")
        self.refused({"length_m": .395}, "Length/diameter")
        self.refused({"nose_length_m": .012}, "Nose length/diameter")
        self.refused({"nose_length_m": .21}, "Nose length/length")
        self.refused({}, "Length Reynolds number", speed=70)
        self.refused({}, "Length Reynolds number", speed=4000)
        self.refused({"clearance_m": .019}, "clear of the boundary layer")
        self.assertNotIn("No clearance", row(fitting({**HEAD, "clearance_m": .02}))["note"])
        for bad in ({"base_diameter_m": .026}, {"nose_length_m": .3}, {"diameter_m": 0}, {"clearance_m": 0}):
            with self.assertRaises(ValueError):
                evaluate(fitting({**HEAD, **bad}))

    def test_needs_attached_turbulent_flow_and_viscosity(self):
        m = fitting(HEAD)
        station = m["case"]["local_flow"]["fuselage_side"]
        del station["smooth_wall"]
        self.assertIn("viscosity", row(m)["note"])
        station["state"] = "separated"
        self.assertIn("attached turbulent", row(m)["note"])


if __name__ == "__main__":
    unittest.main()
