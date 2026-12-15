"""Run with python reference_checks.py. Illustrative SI checks, no aircraft data."""
from math import isclose
import unittest


def counts(force_N, q_inf_Pa, S_ref_m2):
    if S_ref_m2 <= 0 or q_inf_Pa < 0:
        raise ValueError("Invalid reference area or pressure")
    return 1e4 * force_N / (q_inf_Pa * S_ref_m2) if q_inf_Pa else None


def pressure_ratios(h_m, delta_m):
    """Three distinct historical conventions. See plan section 3."""
    if not 0 < h_m < delta_m:
        raise ValueError("Check dimensions and immersion")
    r = h_m / delta_m
    return {"hoerner_eff": 0.75 * r**(1/3),
            "mean_seventh": (7/9) * r**(2/7),
            "top_seventh": r**(2/7)}


def plain_aft_lap_N(h_m, length_m, delta_m, q_edge_Pa):
    """TN 695 plain lap inside the target profile, transverse, turbulent."""
    if length_m <= 0 or q_edge_Pa <= 0:
        raise ValueError("Positive length and edge pressure required")
    return 0.20 * q_edge_Pa * pressure_ratios(h_m, delta_m)["top_seventh"] * h_m * length_m


def cooling_N(mdot_kg_s, V_inf, V_out_x, delta_p_Pa, exit_area_m2, normal_x=1.0):
    """Uniform ambient capture to one exit. All velocities in m/s, positive aft."""
    if mdot_kg_s < 0 or exit_area_m2 <= 0 or abs(normal_x) > 1:
        raise ValueError("Invalid flow or geometry")
    return mdot_kg_s * (V_inf - V_out_x) - delta_p_Pa * exit_area_m2 * normal_x


def strip_loss_N(q_edge_Pa, delta_cf, strip_area_m2, clean_xc, trips):
    """One uniform rectangular strip. A fully turbulent datum has clean_xc=0.

    Each trip is (xc, span_start, span_end). Its footprint is the rectangle from xc to clean
    transition across its span band. The union area comes from inclusion-exclusion: the footprints
    in any subset overlap over their common span band, aft of their latest trip.
    """
    if not all(0 <= v <= 1 for t in trips for v in t) or not 0 <= clean_xc <= 1:
        raise ValueError("Transition locations and spans must be fractions")
    if any(a >= b for _, a, b in trips):
        raise ValueError("Empty span")
    union = 0.0
    for mask in range(1, 1 << len(trips)):
        chosen = [t for k, t in enumerate(trips) if mask >> k & 1]
        width = min(b for _, _, b in chosen) - max(a for _, a, _ in chosen)
        depth = clean_xc - max(x for x, _, _ in chosen)
        if width > 0 and depth > 0:
            union += (-1) ** (len(chosen) + 1) * width * depth
    return q_edge_Pa * delta_cf * strip_area_m2 * union


def wall_plate_N(q_local_Pa, cd_free, area_m2, h_m, delta_m):
    """Hoerner VIII Fig. 7 as printed: C_D on local q is cd 0.75 (h/delta)^(1/3) up to h = delta,
    then cd (1 - 0.25 delta/h). The plotted markers span h/delta 0.14 to 4.4."""
    if not 0.14 <= round(h_m / delta_m, 9) <= 4.4:
        raise ValueError("Outside the plotted plate data")
    on_local_q = cd_free * (0.75 * (h_m / delta_m) ** (1 / 3) if h_m <= delta_m else 1 - 0.25 * delta_m / h_m)
    return q_local_Pa * on_local_q * area_m2


class ReferenceChecks(unittest.TestCase):
    def test_count_definition(self):
        self.assertEqual(counts(30, 5000, 60), 1)
        self.assertEqual(counts(30, 5000, 120), 0.5)

    def test_static(self):
        self.assertIsNone(counts(20, 0, 60))

    def test_pressure_bases(self):
        ratios = pressure_ratios(.0006, .010)
        self.assertAlmostEqual(ratios["hoerner_eff"], .2936150731)
        self.assertAlmostEqual(ratios["mean_seventh"], .3481415735)
        self.assertAlmostEqual(ratios["top_seventh"], .4476105945)

    def test_immersed_only(self):
        with self.assertRaises(ValueError):
            pressure_ratios(.012, .010)

    def test_lap(self):
        for h, expected in [(.0006, .107426543), (.0003, .044062896)]:
            self.assertAlmostEqual(counts(plain_aft_lap_N(h, 10, .01, 6000),
                                          5000, 60), expected)

    def test_strip_overlap(self):
        self.assertAlmostEqual(strip_loss_N(6000, .002, 10, .6, [(.2, 0, 1), (.35, 0, 1)]), 48)
        self.assertEqual(strip_loss_N(6000, .002, 10, 0, [(.2, 0, 1)]), 0)
        # Two half-width wedges overlapping on [0.4, 0.5]: 0.5*0.4 + 0.6*0.3 - 0.1*0.3 = 0.35.
        self.assertAlmostEqual(strip_loss_N(1, 1, 1, .6, [(.2, 0, .5), (.3, .4, 1)]), .35)

    def test_wall_plate(self):
        # 0.1 m plate in a 0.05 m layer: q_eff/q = 1 - 0.25/2 = 0.875; 6000 x 0.875 x 0.01 x 1.16 = 60.9 N.
        self.assertAlmostEqual(wall_plate_N(6000, 1.16, .01, .1, .05), 60.9)
        # Both printed branches give 0.75 x 1.16 = 0.87 at h = delta.
        self.assertAlmostEqual(wall_plate_N(1, 1.16, 1, .05, .05), .87)
        self.assertAlmostEqual(wall_plate_N(1, 1.16, 1, .05*(1+1e-9), .05), .87)
        for h in (.0069, .221):
            with self.assertRaises(ValueError):
                wall_plate_N(1, 1.16, 1, h, .05)

    def test_ideal_duct(self):
        self.assertEqual(cooling_N(2, 100, 100, 0, .025), 0)

    def test_exit_pressure_and_sign(self):
        self.assertEqual(cooling_N(2, 100, 80, 0, .025), 40)
        self.assertEqual(cooling_N(2, 100, 80, 500, .025), 27.5)
        self.assertEqual(cooling_N(2, 100, 110, 0, .025), -20)

    def test_tillmann_worked_arithmetic(self):
        # TM 1299 p. 9, historical force per length (kgf/m), rounded in report.
        # Reproduces arithmetic only. The report uses extrapolated coefficients.
        self.assertTrue(isclose(.17 * 880 * .0015, .22, abs_tol=.005))


if __name__ == "__main__":
    unittest.main(verbosity=2)
