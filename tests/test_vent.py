"""Open pipe ends, by hand, over their domain and against points the coefficients were not taken from."""
import unittest

from test_engine import one, row
from exdrag.empirical import model

Q, DELTA = 5000.0, .02
SOURCE = 1 - .25 / 8          # q_eff/q_e where Fig. 31 was measured, h/delta 8
PIPE = {"type": "vent_pipe", "diameter_m": .02, "height_m": .06, "section": "round", "end": "square",
        "axis_to_flow_deg": 90}
FLOW = {"Ue_m_s": 100.0, "rho_kg_m3": 1.0, "mu_Pa_s": 1.8e-5, "tau_wall_Pa": 15.0, "source": "synthetic"}
PRINTED = {("round", "square", 90): .83, ("round", "chamfer", 90): .76, ("round", "square", 30): .47,
           ("elliptical", "square", 90): .56, ("elliptical", "square", 30): .26}
# Held back, none of which set a coefficient: (section, end, angle, h/delta, coefficient on outer q).
# Okamoto and Yagita (1973) Fig. 13: closed-end cylinders on a flat plate at h/d 2, 3 and 4 in a 3.1 mm layer.
# A separate laboratory.
OKAMOTO = (("round", "square", 90, 40 / 3.1, .73), ("round", "square", 90, 60 / 3.1, .74),
           ("round", "square", 90, 80 / 3.1, .75))
# The rest is the source's own laboratory. Hoerner IX Fig. 30 is on the cross-section, not width x height.
# NACA TN 3359, no flow, first point of each curve (M 0.53), read by eye: Figs. 10a, 10j, 10k, 11e and 11f.
# The two elliptical ones have the end cut across the stream and along the wall, not square to the axis.
TN_3359 = (("round", "square", 90, 4, .80), ("round", "square", 30, 6, .49), ("round", "square", 30, 4, .52),
           ("elliptical", "square", 30, 7.44, .32), ("elliptical", "square", 30, 5.04, .29))


def pipe(geometry=PIPE, delta=DELTA, **local):
    m = one("cowling_joint")
    m["case"]["local_flow"]["fuselage_side"] = {"q_edge_Pa": Q, "state": "attached_turbulent", "thickness_m": delta,
                                                "thickness_definition": "delta99", "smooth_wall": dict(FLOW), **local}
    m["features"][0]["geometry"] = geometry
    return m


class VentPipe(unittest.TestCase):
    def refused(self, geometry, reason, **local):
        r = row(pipe(geometry, **local))
        self.assertIsNone(r["counts"])
        self.assertIn(reason, r["note"])

    def test_by_hand(self):
        r = row(pipe())                      # h/delta 3, so q_eff/q_e = 1 - 0.25/3
        self.assertAlmostEqual(r["force_N"], Q * (1 - .25 / 3) * .02 * .06 * .83 / SOURCE)
        self.assertEqual((r["method"], r["basis"]), ("hoerner_vent_pipe_v1", "effective/frontal"))
        self.assertAlmostEqual(r["area_basis_m2"], .0012)
        for text in ("height/width 3,", "Mach 0.5", "Upright pipes", "Below the tests", "No flow"):
            self.assertIn(text, r["note"])
        swept = row(pipe({**PIPE, "height_m": .08, "axis_to_flow_deg": 30}))     # h/delta 4, inside the tests
        self.assertNotIn("Below the tests", swept["note"])
        self.assertNotIn("Upright pipes", swept["note"])

    def test_each_shape_takes_its_figure_31_coefficient(self):
        card = model("hoerner_vent_pipe")
        self.assertEqual(card["cd_outer_q"], {f"{s}_{e}_{a}": cd for (s, e, a), cd in PRINTED.items()})
        for (section, end, angle), cd in PRINTED.items():
            r = row(pipe({**PIPE, "section": section, "end": end, "axis_to_flow_deg": angle}))
            with self.subTest(section=section, end=end, angle=angle):
                self.assertAlmostEqual(r["coefficient"], cd / SOURCE)

    def test_returns_the_source_drag_where_the_source_was_measured(self):
        r = row(pipe(delta=.06 / 8))         # Fig. 31 is on outer q at h/delta 8
        self.assertAlmostEqual(r["force_N"], Q * .02 * .06 * .83)
        self.assertIn("Fig. 31's 0.83 on outer q", r["note"])

    def test_untested_shapes_are_refused(self):
        for change in ({"axis_to_flow_deg": 60}, {"axis_to_flow_deg": 45}, {"end": "chamfer", "axis_to_flow_deg": 30},
                       {"end": "chamfer", "section": "elliptical"}):
            with self.subTest(**change):
                self.refused({**PIPE, **change}, "No test of")

    def test_projection_and_count(self):
        single = row(pipe())["counts"]
        m = pipe(drag_projection=.8)
        m["features"][0]["count"] = 3
        self.assertAlmostEqual(row(m)["counts"], 3 * .8 * single)

    def test_domain(self):
        for shape in (2, 4):
            self.assertIsNotNone(row(pipe({**PIPE, "height_m": shape * .02}))["counts"])
        self.refused({**PIPE, "height_m": 1.9 * .02}, "Height/width")
        self.refused({**PIPE, "height_m": 4.1 * .02}, "Height/width")
        self.refused(PIPE, "h/delta", delta=.06 / .13)
        self.refused({**PIPE, "diameter_m": .001, "height_m": .003}, "Reynolds number")
        self.refused({**PIPE, "diameter_m": .1, "height_m": .3}, "Reynolds number")
        self.refused(PIPE, "attached turbulent", state="laminar", smooth_wall=None)
        self.refused(PIPE, "edge speed", smooth_wall=None)

    def test_against_points_that_did_not_set_the_coefficient(self):
        """The ratios the catalog card and docs/theory/methods.md quote."""
        def ratios(points):
            """Measured over the method's drag on outer q, at each point's own h/delta."""
            out = []
            for section, end, angle, ratio, measured in points:
                geometry = {**PIPE, "section": section, "end": end, "axis_to_flow_deg": angle}
                force = row(pipe(geometry, delta=PIPE["height_m"] / ratio))["force_N"]
                out.append(measured / (force / (Q * PIPE["diameter_m"] * PIPE["height_m"])))
            return out

        separate = ratios(OKAMOTO)
        self.assertAlmostEqual(min(separate), .87, delta=.005)
        self.assertAlmostEqual(max(separate), .88, delta=.005)
        held = ratios(TN_3359)
        self.assertAlmostEqual(min(held), 1.00, delta=.005)
        self.assertAlmostEqual(max(held), 1.23, delta=.005)


if __name__ == "__main__":
    unittest.main()
