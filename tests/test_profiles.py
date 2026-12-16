"""Edge detection and thickness integrals against closed-form profiles."""
import unittest

from exdrag.profiles import MIN_SAMPLES, edge_shift, mesh_difference, reduce_profile

DELTA_E, UE, RHO, P0 = 0.01, 150.0, 0.6, 40000.0
EDGE99 = 0.99**7*DELTA_E


def grid(n, top=2.5):
    """Points clustered at the wall, from 0 to top * DELTA_E."""
    return [top*DELTA_E*(k/n)**2 for k in range(n + 1)]


def seventh(y):
    return min(1.0, y/DELTA_E)**(1/7)


def truncated(x):
    """delta* and theta of the one-seventh profile integrated to x = delta99/delta_e, over delta_e."""
    return x - 7/8*x**(8/7), 7/8*x**(8/7) - 7/9*x**(9/7)


class Incompressible(unittest.TestCase):
    def test_uniform_outer_flow_recovers_the_power_law_edge(self):
        y = grid(400)
        u = [UE*seventh(yi) for yi in y]
        r = reduce_profile(y, u, p=[P0]*len(y), rho=[RHO])
        self.assertIsNone(r.rejection)
        self.assertEqual(r.edge_method, "reconstructed")
        self.assertAlmostEqual(r.delta99_m/EDGE99, 1, places=4)
        self.assertAlmostEqual(r.Ue_m_s, UE, places=9)
        self.assertAlmostEqual(r.q_e_Pa, .5*RHO*UE**2, places=6)
        star, theta = truncated(EDGE99/DELTA_E)
        self.assertAlmostEqual(r.delta_star_m/(star*DELTA_E), 1, places=3)
        self.assertAlmostEqual(r.theta_m/(theta*DELTA_E), 1, places=3)
        self.assertLess(r.edge_disagreement, 1e-9)
        self.assertLess(r.interpolation_error, 1e-3)

    def test_wall_normal_pressure_gradient_is_followed(self):
        # Outer speed rises across the layer, as over a curved surface. Bernoulli holds outside.
        y = grid(400)
        outer = [UE*(1 + 20*yi) for yi in y]
        p = [P0 - .5*RHO*o*o for o in outer]
        u = [o*seventh(yi) for o, yi in zip(outer, y)]
        r = reduce_profile(y, u, p=p, rho=[RHO])
        self.assertIsNone(r.rejection)
        self.assertAlmostEqual(r.delta99_m/EDGE99, 1, places=4)
        self.assertAlmostEqual(r.Ue_m_s/(UE*(1 + 20*r.delta99_m)), 1, places=4)
        # The outer-velocity edge takes the top speed and lands far from the true edge.
        self.assertGreater(r.edge_disagreement, .1)

    def test_outer_only_without_pressure(self):
        y = grid(400)
        r = reduce_profile(y, [UE*seventh(yi) for yi in y], rho=[RHO])
        self.assertEqual(r.edge_method, "outer_only")
        self.assertIsNone(r.edge_disagreement)
        self.assertAlmostEqual(r.delta99_m/EDGE99, 1, places=4)

    def test_edge_shift_is_zero_in_uniform_outer_flow(self):
        y = grid(400, top=4)
        u = [UE*seventh(yi) for yi in y]
        r = reduce_profile(y, u, p=[P0]*len(y), rho=[RHO])
        shift, reason = edge_shift(r, y, u, p=[P0]*len(y), rho=[RHO])
        self.assertIsNone(reason)
        self.assertLess(shift, 1e-9)

    def test_edge_shift_flags_total_pressure_rising_outside_the_layer(self):
        # Constant static pressure with the speed still rising 1.5% above the layer, as in a
        # slipstream: the reference total pressure is the line top, so the edge follows the line end.
        y = grid(400, top=4)
        u = [UE*seventh(yi)*(1 + .005*max(0.0, yi/DELTA_E - 1)) for yi in y]
        r = reduce_profile(y, u, p=[P0]*len(y), rho=[RHO])
        self.assertIsNone(r.rejection)
        self.assertGreater(r.delta99_m/EDGE99, 1.5)
        shift, reason = edge_shift(r, y, u, p=[P0]*len(y), rho=[RHO])
        self.assertIsNone(reason)
        self.assertGreater(shift, .3)

    def test_edge_shift_refuses_a_line_too_short_to_cut(self):
        y = grid(400, top=1.4)
        u = [UE*seventh(yi) for yi in y]
        r = reduce_profile(y, u, p=[P0]*len(y), rho=[RHO])
        self.assertIsNone(r.rejection)
        shift, reason = edge_shift(r, y, u, p=[P0]*len(y), rho=[RHO])
        self.assertIsNone(shift)
        self.assertRegex(reason, r"too short to test the edge .* Extend it to 1\.6 delta99")

    def test_synthetic_lines_quoted_in_the_quality_checks(self):
        # The table under "Quality checks" in docs/theory/flow.md: each line ends at 2.5, 4 and 6
        # delta_e. Edge disagreement grows on a good line and is zero on a wrong one; the shift does
        # the opposite, except on the shortest wrong line.
        def line(top, shape):
            y = grid(400, top)
            if shape == "curved":
                outer = [UE*(1 + 20*yi) for yi in y]
                return y, [o*seventh(yi) for o, yi in zip(outer, y)], [P0 - .5*RHO*o*o for o in outer]
            rise = .005 if shape == "rising" else 0.0
            return y, [UE*seventh(yi)*(1 + rise*max(0.0, yi/DELTA_E - 1)) for yi in y], [P0]*len(y)

        expected = dict(uniform=[(1, 0, 0), (1, 0, 0), (1, 0, 0)],
                        curved=[(1, 1.60, 0), (1, 3.19, 0), (1, 5.32, 0)],
                        rising=[(1.05, 0, .022), (2.11, 0, .49), (4.24, 0, None)])
        for shape, rows in expected.items():
            for top, (size, disagreement, shift) in zip((2.5, 4, 6), rows):
                with self.subTest(shape=shape, top=top):
                    y, u, p = line(top, shape)
                    r = reduce_profile(y, u, p=p, rho=[RHO])
                    self.assertIsNone(r.rejection)
                    self.assertAlmostEqual(r.delta99_m/EDGE99, size, places=2)
                    self.assertAlmostEqual(r.edge_disagreement, disagreement, places=2)
                    moved, reason = edge_shift(r, y, u, p=p, rho=[RHO])
                    if shift is None:
                        self.assertIsNone(moved)
                        self.assertIn("too short to test the edge", reason)
                    else:
                        self.assertAlmostEqual(moved, shift, places=2)

    def test_interpolation_error_falls_with_resolution(self):
        def error(n):
            y = grid(n)
            return reduce_profile(y, [UE*seventh(yi) for yi in y], p=[P0]*len(y), rho=[RHO]).interpolation_error
        self.assertGreater(error(60), 3*error(240))


GAMMA, R_AIR = 1.4, 287.05287
CP = GAMMA*R_AIR/(GAMMA - 1)


def thermal(y, outer, T_outer, *, recovery, wall_excess=0.0):
    """Walz-type temperature: viscous heating with recovery factor, plus a hot-wall term."""
    u = [o*seventh(yi) for o, yi in zip(outer, y)]
    T = [t + recovery*(o*o - ui*ui)/(2*CP) + wall_excess*(1 - ui/o) for t, o, ui in zip(T_outer, outer, u)]
    return u, T


class Compressible(unittest.TestCase):
    def reduce(self, y, u, T, p):
        return reduce_profile(y, u, p=p, rho=[pi/(R_AIR*t) for pi, t in zip(p, T)], gamma=GAMMA)

    def test_adiabatic_and_unit_recovery_walls(self):
        y = grid(400)
        for recovery in (.89, 1.0):
            with self.subTest(recovery=recovery):
                u, T = thermal(y, [UE]*len(y), [240.0]*len(y), recovery=recovery)
                r = self.reduce(y, u, T, [30000.0]*len(y))
                self.assertIsNone(r.rejection)
                self.assertEqual(r.edge_method, "reconstructed_compressible")
                self.assertAlmostEqual(r.delta99_m/EDGE99, 1, places=4)
                self.assertAlmostEqual(r.Ue_m_s, UE, places=6)
                # The edge density is the inviscid outer value, not the slightly heated one at delta99.
                self.assertAlmostEqual(r.rho_e_kg_m3/(30000/(R_AIR*240)), 1, places=9)

    def test_local_static_enthalpy_would_misplace_the_edge(self):
        # Appendix D read literally: U_I^2 = 2 (max h_o - h(y)) - V^2 with the profile's own h.
        # On this profile that is U_I^2 = (1 - r) Ue^2 + r u^2, which closes at x = u/Ue below.
        from exdrag.profiles import _edge
        rec = .89
        y = grid(400)
        u, T = thermal(y, [UE]*len(y), [240.0]*len(y), recovery=rec)
        h0 = max(CP*t + .5*ui*ui for t, ui in zip(T, u))
        literal = [(2*(h0 - CP*t))**.5 for t in T]
        delta, _ = _edge(y, [a/b for a, b in zip(u, literal)])
        x = ((.99**2*(1 - rec))/(1 - .99**2*rec))**.5
        self.assertAlmostEqual(delta/EDGE99, x**7/.99**7, places=4)
        self.assertAlmostEqual(delta/EDGE99, .593, places=3)

    def test_hot_wall(self):
        y = grid(400)
        u, T = thermal(y, [UE]*len(y), [240.0]*len(y), recovery=.89, wall_excess=60.0)
        r = self.reduce(y, u, T, [30000.0]*len(y))
        self.assertAlmostEqual(r.delta99_m/EDGE99, 1, places=4)
        # A hot wall leaves the edge state inviscid: q_e is the outer dynamic pressure.
        self.assertAlmostEqual(r.q_e_Pa/(.5*30000/(R_AIR*240)*UE*UE), 1, places=9)
        plain = reduce_profile(y, u, p=[30000.0]*len(y), rho=[r.rho_e_kg_m3])
        # Lower density near the wall thickens the displacement layer.
        self.assertGreater(r.delta_star_m, plain.delta_star_m)

    def test_low_mach_limit_matches_bernoulli(self):
        y = grid(400)
        slow = 1.0  # M^2 ~ 1e-5, so the O(M^2) difference from Bernoulli is negligible
        outer = [slow*(1 + 20*yi) for yi in y]
        T0, P0c = 288.15, 101325.0
        T_out = [T0 - o*o/(2*CP) for o in outer]
        p = [P0c*(t/T0)**(GAMMA/(GAMMA - 1)) for t in T_out]
        u, T = thermal(y, outer, T_out, recovery=.89)
        compressible = self.reduce(y, u, T, p)
        # Bernoulli on the static density at the edge. Stagnation density would offset U_I by O(M^2),
        # which the one-seventh profile amplifies about sevenfold in delta99.
        k = min(range(len(y)), key=lambda i: abs(y[i] - EDGE99))
        incompressible = reduce_profile(y, u, p=p, rho=[p[k]/(R_AIR*T_out[k])])
        self.assertAlmostEqual(compressible.delta99_m/incompressible.delta99_m, 1, places=4)
        self.assertAlmostEqual(compressible.Ue_m_s/incompressible.Ue_m_s, 1, places=4)

    def test_wall_normal_pressure_gradient(self):
        y = grid(400)
        outer = [UE*(1 + 20*yi) for yi in y]
        T0, P0c = 288.15, 60000.0
        T_out = [T0 - o*o/(2*CP) for o in outer]
        p = [P0c*(t/T0)**(GAMMA/(GAMMA - 1)) for t in T_out]
        u, T = thermal(y, outer, T_out, recovery=.89)
        r = self.reduce(y, u, T, p)
        self.assertIsNone(r.rejection)
        self.assertAlmostEqual(r.delta99_m/EDGE99, 1, places=4)
        self.assertAlmostEqual(r.Ue_m_s/(UE*(1 + 20*r.delta99_m)), 1, places=4)


class Rejections(unittest.TestCase):
    def setUp(self):
        self.y = grid(200)
        self.u = [UE*seventh(yi) for yi in self.y]
        self.p = [P0]*len(self.y)

    def reject(self, y=None, u=None, **kw):
        y, u = y or self.y, u or self.u
        return reduce_profile(y, u, p=kw.pop("p", [P0]*len(y)), rho=[RHO], **kw).rejection

    def test_separation(self):
        self.assertRegex(self.reject(tau_wall=-1.0), "^Separated")
        u = list(self.u)
        u[3] = -1.0
        self.assertRegex(self.reject(u=u), "^Separated")

    def test_under_resolved_and_short_profiles(self):
        y = grid(12)
        self.assertRegex(self.reject(y, [UE*seventh(yi) for yi in y]), "^Under-resolved")
        y = grid(200, top=1.0)
        self.assertRegex(self.reject(y, [UE*seventh(yi) for yi in y]), "^Profile ends")

    def test_wake_deficit_above_the_edge_is_ambiguous(self):
        u = [ui*(0.95 if 1.4*DELTA_E < yi < 1.8*DELTA_E else 1) for ui, yi in zip(self.u, self.y)]
        self.assertRegex(self.reject(u=u), "^Ambiguous")

    def test_malformed_input(self):
        for kw in (dict(y=self.y[1:]), dict(u=[1.0, *self.u[1:]]), dict(gamma=1.4)):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                reduce_profile(kw.get("y", self.y), kw.get("u", self.u), p=self.p, rho=[RHO],
                               gamma=kw.get("gamma"))
        with self.assertRaisesRegex(ValueError, "variable-density"):
            reduce_profile(self.y, self.u, p=self.p, rho=[RHO]*len(self.y))

    def test_guard_constant(self):
        self.assertEqual(MIN_SAMPLES, 10)


class Meshes(unittest.TestCase):
    def test_relative_change_from_fine_to_coarse(self):
        def run(n):
            y = grid(n)
            return reduce_profile(y, [UE*seventh(yi) for yi in y], p=[P0]*len(y), rho=[RHO], tau_wall=20.0)
        diff = mesh_difference(run(400), run(100))
        self.assertEqual(set(diff), {"delta99_m", "theta_m", "cf"})
        self.assertLess(max(diff.values()), .01)
        self.assertEqual(mesh_difference(run(400), run(400)), dict(delta99_m=0, theta_m=0, cf=0))


if __name__ == "__main__":
    unittest.main()
