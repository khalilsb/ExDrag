"""Rod, dome, blister and strut against the published points they come from, and against independent tests."""
import unittest
from math import log10, pi, radians, sin, sqrt
from statistics import median

from test_engine import evaluate, one, row
from exdrag.empirical import hoerner_points, model

RHO, MU = 1.0, 1.8e-5
# Hoerner III Fig. 18, drag of inclined wires, cables and cylinders: mean of two independent readings.
FIG18 = [(20.1, .083), (30, .156), (30.1, .191), (44.9, .38), (45, .419), (50, .55), (54.8, .554),
         (54.8, .615), (59.9, .688), (59.9, .717), (59.9, .773), (70, .967), (74.8, .963), (74.9, .999),
         (75, 1.038), (79.8, 1.09), (84.8, 1.064), (84.9, 1.087), (89.8, 1.061), (89.8, 1.097), (89.9, 1.132),
         (89.9, 1.171)]
# Hoerner VIII Fig. 10, drag on outer pressure and frontal area: (l/h, C_D, h/delta), mean of two readings.
FIG10 = [(6.126, .0441, 1.3), (7.778, .0420, 1.3), (8.831, .0338, 1.3), (11.9, .0340, 1.3),
         (3.991, .0590, 7.4), (8.036, .0442, 7.4)]
ROD = {"type": "rod", "diameter_m": .006, "length_m": .4, "axis_to_flow_deg": 90}
DOME = {"type": "dome", "diameter_m": .02, "height_m": .01}
BLISTER = {"type": "blister", "length_m": .16, "width_m": .06, "height_m": .02}
STRUT = {"type": "strut", "chord_m": .2, "thickness_m": .024, "height_m": .25}
# Hoerner XV Fig. 9, sheet-metal antenna rods 6, 8 and 9 (t/c 0.2) up to M 0.5: (Mach, C_D on chord x height),
# mean of two readings. Re_c on the 60 mm mean chord is 5e5 * 0.6 * M / 0.7.
FIG9_RODS = [(.328, .0197), (.426, .0209), (.503, .0226), (.413, .029), (.478, .0302),
             (.3, .0244), (.4, .0249), (.454, .0273), (.501, .0301)]
# NACA TN 480, Fig. 3, the thin strut-type wire: (R, C_D), both on the square root of the section area,
# which is 0.742 chord x thickness (Table I), with c/t 3.66. Two readings.
TN480 = [(47200, .070), (50900, .074)]


def fitting(geometry, speed=100.0, delta=.02):
    m = one("cowling_joint")
    m["case"]["local_flow"]["fuselage_side"] = {
        "q_edge_Pa": .5 * RHO * speed ** 2, "state": "attached_turbulent", "thickness_m": delta,
        "thickness_definition": "delta99",
        "smooth_wall": {"Ue_m_s": speed, "rho_kg_m3": RHO, "mu_Pa_s": MU, "tau_wall_Pa": 8.0, "source": "test"}}
    m["features"][0]["geometry"] = geometry
    return m


class Fittings(unittest.TestCase):
    def refused(self, geometry, reason, **flow):
        r = row(fitting(geometry, **flow))
        self.assertIsNone(r["counts"])
        self.assertIn(reason, r["note"])

    def test_rod_by_hand(self):
        r = row(fitting({**ROD, "axis_to_flow_deg": 45}))
        height = .4 * sin(radians(45))
        self.assertAlmostEqual(r["force_N"], 5000 * (1 - .25 * .02 / height) * .006 * .4 * (1.1 * .5 ** 1.5 + .02))
        self.assertEqual((r["method"], r["basis"]), ("hoerner_rod_v1", "effective/diameter_length"))
        self.assertIn("interference", r["note"])

    def test_rod_matches_the_plotted_markers(self):
        for angle, measured in FIG18:
            r = row(fitting({**ROD, "axis_to_flow_deg": angle}))
            with self.subTest(angle=angle, measured=measured):
                self.assertLess(abs(r["coefficient"] - measured), .07)

    def test_upright_rod_against_naca_tn_3038(self):
        """Held back: circular cylinders at Re 1.3e4 to 2e5 gave 1.0 to 1.2 (TN 3038, Fig. 5)."""
        self.assertTrue(1.0 <= row(fitting(ROD))["coefficient"] <= 1.2)

    def test_rod_domain(self):
        self.assertIsNotNone(row(fitting({**ROD, "axis_to_flow_deg": 20}))["counts"])
        self.refused({**ROD, "axis_to_flow_deg": 19.9}, "Axis angle")
        self.refused({**ROD, "length_m": .059}, "Length/diameter")
        self.refused({**ROD, "diameter_m": .038}, "Reynolds number")      # just above 2e5
        for bad in ({"axis_to_flow_deg": 91}, {"axis_to_flow_deg": 0}, {"diameter_m": 0}):
            with self.assertRaises(ValueError):
                evaluate(fitting({**ROD, **bad}))

    def test_dome_returns_the_figure_17_force(self):
        """At the figure's own d/x 0.005 and delta/x 0.015 the force must be C_D q_e pi d^2/4."""
        d = .02
        for series, speed in (("round_low", 10.0), ("round_high", 400.0)):
            by_shape = {}
            for x, cd in hoerner_points(series):
                by_shape.setdefault(round(x, 1), []).append(cd)
            self.assertEqual(sorted(by_shape), [.2, .3, .5])
            for shape, values in by_shape.items():
                r = row(fitting({**DOME, "height_m": shape * d}, speed, delta=3 * d))
                printed = sum(values) / len(values) * .5 * RHO * speed ** 2 * pi * d ** 2 / 4
                with self.subTest(series=series, shape=shape):
                    self.assertAlmostEqual(r["force_N"] / printed, 1, delta=.01)

    def test_dome_regime_and_domain(self):
        LOW, HIGH = (model("hoerner_round_dome")[k][-1] for k in ("cd_low_re", "cd_high_re"))
        for speed, coefficient, text in ((10, LOW, "below the critical"), (60, LOW, "could fall to"),
                                         (200, HIGH, "could still rise toward")):
            r = row(fitting(DOME, speed))
            self.assertAlmostEqual(r["coefficient"], coefficient)
            self.assertIn(text, r["note"])
        self.assertAlmostEqual(r["area_basis_m2"], pi * .02 ** 2 / 8)     # a hemisphere's half disk
        self.assertIn("Above the dome tests", r["note"])
        self.assertNotIn("Above the dome tests", row(fitting(DOME, delta=.06))["note"])
        self.refused({**DOME, "height_m": .0039}, "h/d")
        self.refused({**DOME, "height_m": .0101}, "h/d")
        self.refused(DOME, "h/delta", delta=.002)
        self.refused(DOME, "h/delta", delta=.2)

    def test_dome_and_rod_need_the_fluid_state(self):
        for g in (DOME, ROD):
            m = fitting(g)
            stations = m["case"]["local_flow"]
            del stations["fuselage_side"]["smooth_wall"]
            self.assertIn("viscosity", row(m)["note"])
            stations["fuselage_side"] = {
                "q_edge_Pa": 5000.0, "state": "attached_turbulent",
                "flat_plate": {"x_m": 1.5, "Ue_m_s": 100, "rho_kg_m3": RHO, "mu_Pa_s": MU}}
            self.assertIsNotNone(row(m)["counts"])

    def test_blister_returns_the_figure_10_points(self):
        h = .02
        for fineness, cd, ratio in FIG10:
            r = row(fitting({**BLISTER, "length_m": fineness * h, "width_m": 3 * h}, delta=h / ratio))
            on_outer = r["force_N"] / (5000 * pi / 4 * 3 * h * h)
            with self.subTest(fineness=fineness):
                self.assertAlmostEqual(on_outer, cd, delta=.0035)         # the two series differ by 0.006 near l/h 8

    def test_blister_domain(self):
        r = row(fitting(BLISTER))
        self.assertEqual((r["method"], r["basis"]), ("hoerner_blister_v1", "effective/frontal"))
        self.assertIn("On fuselages Fig. 10 gives 0.0805", r["note"])
        self.assertIn("no fuselage point this short", row(fitting({**BLISTER, "length_m": .1}))["note"])
        self.refused({**BLISTER, "length_m": .079}, "Length/height")
        self.refused({**BLISTER, "length_m": .239}, "Length/height")
        self.refused({**BLISTER, "width_m": .039}, "Width/height")
        self.refused(BLISTER, "h/delta", delta=.11)
        self.refused(BLISTER, "h/delta", delta=.0026)

    def section(self, chord, thickness, chord_re):
        """The method's smooth section coefficient on a long strut clear of the wall layer, junction taken off."""
        g = {"type": "strut", "chord_m": chord, "thickness_m": thickness * chord, "height_m": 1.0, "build": "smooth"}
        r = row(fitting(g, speed=chord_re * MU / (RHO * chord), delta=1e-5))
        return r["coefficient"] - .75 * thickness * (thickness * chord) ** 2 / (chord * 1.0)

    def test_strut_by_hand(self):
        r = row(fitting(STRUT))
        k = 1 - .25 * .02 / .25
        friction = (3.46 * log10(RHO * 100 * sqrt(k) * .2 / MU) - 5.6) ** -2
        section = 2 * friction * (1 + 2 * .12 + 60 * .12 ** 4)
        self.assertAlmostEqual(r["force_N"], 5000 * (k * .2 * .25 * 1.3 * section + .75 * .12 * .024 ** 2))
        self.assertEqual((r["method"], r["basis"]), ("hoerner_strut_v1", "effective/chord_height"))
        self.assertAlmostEqual(r["area_basis_m2"], .05)
        for text in ("(fabricated)", "1.0 to 1.7 times", "delta/c 0.1 against", "interference with the parent body"):
            self.assertIn(text, r["note"])

    def test_strut_build_changes_the_section_only(self):
        rows = [row(fitting({**STRUT, "build": build})) for build in ("smooth", "fabricated")]
        corner = 5000 * .75 * .12 * .024 ** 2
        self.assertAlmostEqual((rows[1]["force_N"] - corner) / (rows[0]["force_N"] - corner), 1.3)
        self.assertNotIn("antenna rods", rows[0]["note"])
        with self.assertRaises(ValueError):
            evaluate(fitting({**STRUT, "build": "rough"}))

    def test_fabricated_factor_is_the_median_of_the_antenna_rods(self):
        """The factor's own calibration data, not an independent check."""
        ratios = [cd / self.section(.06, .2, 5e5 * .6 * mach / .7) for mach, cd in FIG9_RODS]
        card = model("hoerner_streamline_strut")
        self.assertAlmostEqual(median(ratios), card["build"]["fabricated"], delta=.02)
        low, high = card["fabricated_range"]
        self.assertTrue(low - .03 < min(ratios) and max(ratios) < high)

    def test_strut_section_against_naca_tn_480(self):
        """Held back: a smooth strut-type wire at Re_c near 1e5, converted to chord x height."""
        thickness = 1 / 3.66
        scale = sqrt(.742 * thickness)
        for re, cd in TN480:
            with self.subTest(re=re):
                ratio = cd * scale / self.section(.02, thickness, re / scale)
                self.assertTrue(1.0 < ratio < 1.3)

    def test_wall_layer_takes_off_what_equation_12_subtracts(self):
        """At Eq. 12's delta/c of 0.1 the pressure law removes about its 0.0003 c^2, so that term is not repeated."""
        chord, height = .2, 1.0
        for thickness in (.08, .12, .2, .3):
            g = {**STRUT, "thickness_m": thickness * chord, "height_m": height, "build": "smooth"}
            inside, clear = (row(fitting(g, delta=delta))["force_N"] for delta in (.1 * chord, 1e-5))
            with self.subTest(thickness=thickness):
                self.assertTrue(.00015 < (clear - inside) / 5000 / chord ** 2 < .0005)

    def test_strut_domain(self):
        for thickness in (.05, .4):
            self.assertIsNotNone(row(fitting({**STRUT, "thickness_m": thickness * .2}))["counts"])
        self.refused({**STRUT, "thickness_m": .0098}, "t/c")
        self.refused({**STRUT, "thickness_m": .082}, "t/c")
        self.refused(STRUT, "Chord Reynolds number", speed=8)            # Re_c 8.8e4
        self.refused(STRUT, "Chord Reynolds number", speed=1000)         # Re_c 1.1e7
        self.refused({**STRUT, "height_m": .0027}, "h/delta")
        self.assertIn("inside the boundary layer", row(fitting({**STRUT, "height_m": .01}))["note"])
        self.assertNotIn("inside the boundary layer", row(fitting(STRUT))["note"])
        m = fitting(STRUT)
        del m["case"]["local_flow"]["fuselage_side"]["smooth_wall"]
        self.assertIn("viscosity", row(m)["note"])

    def test_needs_attached_turbulent_flow(self):
        m = fitting(BLISTER)
        station = m["case"]["local_flow"]["fuselage_side"]
        del station["smooth_wall"]
        station["state"] = "laminar"
        self.assertIn("attached turbulent", row(m)["note"])


if __name__ == "__main__":
    unittest.main()
