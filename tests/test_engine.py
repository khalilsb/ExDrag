import contextlib
import csv
import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from exdrag import Case, load_case, evaluate
from exdrag.cli import main
from exdrag.study import sweep

CASES = Path(__file__).resolve().parents[1] / "cases"


def load(name="regional_cruise"):
    return load_case(CASES / (name + ".yaml")).model_dump()


def one(feature):
    m = load()
    m["features"] = [next(r for r in m["features"] if r["id"] == feature)]
    return m


def row(model):
    return evaluate(model)["rows"][0]


class ModelChecks(unittest.TestCase):
    def test_original_fixture(self):
        m = load("example_case")
        r, expected = row(m), m["expected"]
        for field in ("force_N", "drag_area_m2", "counts"):
            self.assertAlmostEqual(r[field], expected[field])
        self.assertAlmostEqual(r["q_basis_Pa"], expected["q_top_Pa"])
        self.assertAlmostEqual(r["area_basis_m2"], expected["frontal_area_m2"])

    def test_reference_area(self):
        m = one("access_panel_aft")
        original = row(m)
        m["baseline"]["S_ref_m2"] *= 2
        self.assertEqual(row(m)["force_N"], original["force_N"])
        self.assertEqual(row(m)["counts"], original["counts"]/2)

    def test_forward(self):
        m = one("cowling_joint")
        r = row(m)
        self.assertAlmostEqual(r["force_N"], 5200*.75*.04**(1/3)*.4*2*.0008)
        m["features"][0]["geometry"]["shape"] = "other"
        self.assertIsNone(row(m)["counts"])

    def test_rivets_and_projection(self):
        m = one("head_group")
        m["case"]["local_flow"]["fuselage_side"]["drag_projection"] = .7
        self.assertAlmostEqual(row(m)["force_N"], .7*80*.32*.000005*5200*.05**(2/7))

    def test_lap_rejection(self):
        for key, value in (("signed_height_m", .001), ("signed_height_m", -.01),
                           ("profile", "outside"), ("edge_to_flow_deg", 85)):
            m = one("access_panel_aft")
            m["features"][0]["geometry"][key] = value
            self.assertEqual(row(m)["status"], "unresolved")
            self.assertIsNone(evaluate(m)["evaluated_subtotal"])

    def test_bad_boundary_layer(self):
        for key, value in (("state", "laminar"), ("state", "separated"), ("thickness_m", None),
                           ("velocity_profile", "unspecified")):
            m = one("access_panel_aft")
            m["case"]["local_flow"]["wing_upper"][key] = value
            self.assertEqual(row(m)["status"], "unresolved")

    def test_deep_and_shallow(self):
        m = one("blind_slot")
        self.assertEqual(row(m)["method"], "hoerner_groove_20_v1")
        self.assertAlmostEqual(row(m)["force_N"], .014*.0012*1.5*5200*.75*.06**(1/3))
        m["features"][0]["geometry"].update(width_m=.012, depth_m=.0012)
        self.assertEqual(row(m)["method"], "hoerner_groove_21_v1")
        self.assertAlmostEqual(row(m)["force_N"], .29*.0012*1.5*5200*.75*.06**(1/3))

    def test_gap_bounds(self):
        for key, value in (("blind",False), ("flush",False), ("section","other"),
                           ("length_m", .005), ("edge_to_flow_deg", 0), ("width_m",.001),
                           ("depth_m", .7*.0012), ("depth_m", .0012/7)):
            m = one("blind_slot")
            m["features"][0]["geometry"][key] = value
            self.assertEqual(row(m)["status"], "unresolved", key)

    def test_measured_gap_adapter(self):
        m = one("wing_seal_recess")
        g = m["features"][0]["geometry"]
        g.update(type="groove_curve", source="test", matched_conditions=True,
                 width_over_delta=.3, depth_over_width=[.2,.4], cd_edge=[.01,.04])
        self.assertAlmostEqual(row(m)["force_N"], 6000*.003*2*.03)
        g["depth_m"] = .002
        self.assertIsNone(row(m)["counts"])
        g["depth_m"], g["width_over_delta"] = .001, .4
        self.assertIsNone(row(m)["counts"])

    def test_interpolation(self):
        m = load("step_curve")
        for h, cd in ((.0002,.08),(.0004,.10),(.0006,.12),(.0008,.14),(.001,None),(-.0006,None)):
            m["features"][0]["geometry"]["signed_height_m"] = h
            if cd is None:
                self.assertIsNone(row(m)["counts"])
            else:
                self.assertAlmostEqual(row(m)["coefficient"], cd)
        m["features"][0]["geometry"]["h_over_delta"] = [.01,.08,.05]
        with self.assertRaises(ValueError):
            evaluate(m)

    def test_transition_union(self):
        m = one("laminar_strip")
        self.assertAlmostEqual(row(m)["force_N"], 48)
        self.assertEqual(row(m)["method"], "transition_strip_v2")
        m["baseline"]["transition"] = "fully_turbulent"
        self.assertIsNone(row(m)["counts"])
        m["features"][0]["geometry"]["clean_xc"] = 0
        self.assertEqual(row(m)["counts"],0)

    def test_footprint_union_conserves_area(self):
        m = one("laminar_strip")
        g = m["features"][0]["geometry"]
        full = 6000 * .002 * 10           # q_e dCf A: the force if the whole strip were lost

        def lost(*trips):
            g["trips"] = [{"xc": x, "span": [a, b]} for x, a, b in trips]
            return row(m)["force_N"] / full

        self.assertEqual(lost(), 0)
        self.assertAlmostEqual(lost((.2, 0, .5), (.3, .4, 1)), .35)              # overlap counted once
        self.assertAlmostEqual(lost((.2, 0, .3), (.2, .3, 1)), lost((.2, 0, 1)))  # split = whole
        self.assertAlmostEqual(lost((.2, 0, .4), (.2, .6, 1)), 2 * lost((.2, 0, .4)))  # disjoint add
        self.assertEqual(lost((.2, .1, .5), (.2, .1, .5)), lost((.2, .1, .5)))    # duplicate adds nothing
        self.assertEqual(lost((.2, 0, 1), (.4, .2, .7)), lost((.2, 0, 1)))       # behind a footprint
        self.assertEqual(lost((.7, 0, 1)), 0)                                     # aft of clean transition
        self.assertEqual(lost((.3, .2, .7), (.1, .5, .9)), lost((.1, .5, .9), (.3, .2, .7)))
        self.assertAlmostEqual(lost((0, 0, 1)), .6)                               # all laminar credit

    def test_footprint_union_matches_inclusion_exclusion(self):
        from random import Random
        from test_original_checks import strip_loss_N
        rng = Random(8)
        m = one("laminar_strip")
        g = m["features"][0]["geometry"]
        for _ in range(200):
            trips = []
            for _ in range(rng.randint(1, 6)):
                a, b = sorted(rng.sample([round(rng.random(), 2) for _ in range(4)], 2))
                if a < b:
                    trips.append((round(rng.random(), 2), a, b))
            g["clean_xc"] = round(rng.random(), 2)
            g["trips"] = [{"xc": x, "span": [a, b]} for x, a, b in trips]
            previous = row(m)["force_N"]
            self.assertAlmostEqual(previous, strip_loss_N(6000, .002, 10, g["clean_xc"], trips), 9)
            if trips:
                g["trips"].append({"xc": rng.random(), "span": [0, max(.01, rng.random())]})
                self.assertGreaterEqual(row(m)["force_N"], previous - 1e-12)  # monotone
                self.assertLessEqual(row(m)["force_N"], 6000*.002*10*g["clean_xc"] + 1e-12)

    def test_trip_span_validation(self):
        m = one("laminar_strip")
        g = m["features"][0]["geometry"]
        for span in ([.5, .5], [.6, .4], [0, 1.2], [0], [0, .5, 1]):
            g["trips"] = [{"xc": .2, "span": span}]
            with self.assertRaises(ValueError):
                evaluate(m)
        g["trips"] = [{"xc": .2}]
        with self.assertRaises(ValueError):
            evaluate(m)

    def test_wall_body(self):
        from test_original_checks import wall_plate_N
        m = one("cowling_joint")                     # fuselage_side: q_e 5200 Pa, delta 0.020 m
        f = m["features"][0]
        f["geometry"] = {"type": "wall_body", "shape": "square_plate", "height_m": .04}
        r = row(m)
        self.assertEqual((r["method"], r["basis"]), ("hoerner_wall_body_v1", "effective/frontal"))
        self.assertIn("Fig. 7", r["source"])
        self.assertAlmostEqual(r["area_basis_m2"], .04 ** 2)   # a square plate's area is h squared
        self.assertAlmostEqual(r["q_basis_Pa"], 5200 * .875)
        self.assertAlmostEqual(r["force_N"], wall_plate_N(5200, 1.16, .0016, .04, .02))
        self.assertIn("excludes interference", r["note"])
        g = f["geometry"]
        for h in (.02 * (1 - 1e-9), .02, .02 * (1 + 1e-9)):  # Eq. 9 and Eq. 1 meet at h = delta
            g["height_m"] = h
            self.assertAlmostEqual(row(m)["q_basis_Pa"] / 5200, .75)
        for h, inside in ((.0028, True), (.0027, False), (.088, True), (.0881, False)):
            g["height_m"] = h                        # the plate markers span h/delta 0.14 to 4.4
            if inside:
                self.assertAlmostEqual(row(m)["force_N"], wall_plate_N(5200, 1.16, h * h, h, .02))
            else:
                self.assertIsNone(row(m)["counts"])
                self.assertIn("Fig. 7", row(m)["note"])
        g.update(height_m=.002, shape="supplied", frontal_area_m2=.0016, cd_independent=.5,
                 source="Vendor wind-tunnel data")   # inside the layer, Eq. 9, below the plate data
        self.assertAlmostEqual(row(m)["force_N"], 5200 * .75 * .1 ** (1 / 3) * .0016 * .5)
        self.assertEqual(row(m)["source"], "Vendor wind-tunnel data")
        g["height_m"] = .0881
        self.assertIn("above the Fig. 7 data", row(m)["note"])
        g["height_m"] = .04
        f["count"] = 3
        m["case"]["local_flow"]["fuselage_side"]["drag_projection"] = .5
        self.assertAlmostEqual(row(m)["force_N"], 3 * .5 * 5200 * .875 * .0016 * .5)
        m["case"]["local_flow"]["fuselage_side"]["state"] = "laminar"
        self.assertIn("attached turbulent", row(m)["note"])

    def test_wall_body_fields_follow_the_shape(self):
        m = one("cowling_joint")
        supplied = {"frontal_area_m2": .0016, "cd_independent": .5, "source": "x"}
        for shape, fields in (("supplied", {}), ("supplied", {"frontal_area_m2": .0016, "cd_independent": .5}),
                              ("supplied", {"cd_independent": .5, "source": "x"}),
                              ("square_plate", {"frontal_area_m2": .0016}), ("square_plate", {"source": "x"}),
                              ("square_plate", supplied), ("cylinder", supplied)):
            m["features"][0]["geometry"] = {"type": "wall_body", "height_m": .04, "shape": shape, **fields}
            with self.subTest(shape=shape, fields=fields), self.assertRaises(ValueError):
                evaluate(m)

    def test_patch_difference(self):
        self.assertAlmostEqual(row(one("paint_zone"))["force_N"], 7.8)

    def test_stream_balance(self):
        m = one("cooling_air")
        g = m["features"][0]["geometry"]
        g.update(exit_area_m2=.025, p_exit_minus_ambient_Pa=500)
        self.assertAlmostEqual(row(m)["force_N"],27.5)
        g.update(V_exit_x_m_s=110, p_exit_minus_ambient_Pa=0)
        self.assertEqual(row(m)["force_N"], 0)
        g.update(V_exit_x_m_s=120)
        self.assertEqual(row(m)["force_N"],-20)
        g.update(uniform_capture=False)
        self.assertIsNone(row(m)["counts"])

    def test_static(self):
        m = one("cooling_air")
        m["case"].update(q_inf_Pa=0,V_inf_m_s=0)
        self.assertEqual(row(m)["force_N"], -180)
        self.assertIsNone(row(m)["counts"])

    def test_baseline_embedded(self):
        m = one("cooling_lip")
        self.assertEqual(row(m)["status"],"included")
        m["features"][0].update(action="add", owner="exdrag")
        with self.assertRaisesRegex(ValueError,"baseline effect"):
            evaluate(m)

    def test_duplicate_coverage_and_circuit(self):
        for feature, effect in [("blade_antenna","antenna_mount"), ("cooling_air","other")]:
            m = one(feature)
            copy = deepcopy(m["features"][0])
            copy.update(id="other", effect=effect, covers=[])
            m["features"].append(copy)
            with self.assertRaises(ValueError):
                evaluate(m)

    def test_comparison_excluded(self):
        m = one("blade_antenna")
        copy = deepcopy(m["features"][0])
        copy.update(id="comparison",action="comparison")
        m["features"].append(copy)
        self.assertEqual(evaluate(m)["evaluated_subtotal"]["force_N"],15)

    def test_scope(self):
        r = evaluate(load())
        self.assertEqual(r["unresolved"], ["wing_seal_recess"])
        self.assertEqual(r["coverage"], "incomplete")
        self.assertAlmostEqual(r["evaluated_subtotal"]["counts"],3.750759,places=6)
        self.assertAlmostEqual(sum(v["force_N"] for v in r["zones"].values()),
                               r["evaluated_subtotal"]["force_N"])

    def test_schema(self):
        for key, value in (("length_mm",2),("length_m",float("nan")),("length_m",-1)):
            m = one("access_panel_aft")
            m["features"][0]["geometry"][key] = value
            with self.assertRaises(ValueError):
                evaluate(m)

    def test_sweep_is_pure(self):
        m = Case.model_validate(load("example_case"))
        before = m.model_dump()
        result = sweep(m,"panel_01_aft","signed_height_m",[-.0003, -.0006, .001])
        self.assertEqual(m.model_dump(), before)
        self.assertAlmostEqual(result[0]["feature_counts"],.044062896)
        self.assertIsNone(result[2]["feature_counts"])

    def test_files_and_strict(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            code = main([str(CASES/"regional_cruise.yaml"),"-o",d,"--strict"])
            self.assertEqual(code, 2)
            p = Path(d)
            self.assertIn("Incomplete scope", (p/"summary.html").read_text(encoding="utf-8"))
            snap = load_case(p/"case.snapshot.json")
            r = json.loads((p/"report.json").read_text())
            self.assertEqual(evaluate(snap)["rows"], r["rows"])
            with (p/"ledger.csv").open(encoding="utf-8-sig") as f:
                data = list(csv.DictReader(f))
            self.assertEqual(len(data),10)
            self.assertEqual(data[3]["counts"],"")
            self.assertEqual(main([str(CASES/"example_case.yaml"),"-o",d,"--strict"]), 0)

    def test_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bad.yaml"
            p.write_text("name: one\nname: two\n")
            with self.assertRaisesRegex(ValueError,"duplicate key"):
                load_case(p)
