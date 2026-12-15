"""Profile reduction, condition matching and flow-study replay."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import compare_saved, evaluate, load_case, verify_results
from exdrag.studies.plan import load_inventory
from exdrag.studies.local_flow import ProfileStation, load_flow_study, operating_point_digest
from exdrag.roughness import rough_wall
from exdrag.schema import Station
from exdrag.studies.flow import run, verify

INPUT = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"
FLOW = INPUT.with_name("atr42_flow.yaml")


class LocalFlowTests(unittest.TestCase):
    def setUp(self):
        self.inventory = load_inventory(INPUT)
        self.study = load_flow_study(FLOW)

    def test_piecewise_linear_integrals_and_wall_state(self):
        source = dict(kind="profile", state="attached_turbulent", surface="Test plate",
                      source="Synthetic linear profile", operating_point_sha256="a"*64,
                      Ue_m_s=100, rho_kg_m3=1, mu_Pa_s=.00002, smooth_tau_wall_Pa=15,
                      y_m=[0, .005, .00985, .01, .011], u_m_s=[0, 50, 98.5, 100, 100],
                      dp_ds_Pa_m=300, applicability="Synthetic attached equilibrium test")
        profile = ProfileStation.model_validate(source)
        station, stats = profile.resolve()
        self.assertAlmostEqual(station.thickness_m, .0099)
        self.assertAlmostEqual(stats["delta_star_m"], .005)
        self.assertAlmostEqual(stats["theta_m"], .01/6)
        self.assertAlmostEqual(stats["shape_factor"], 3)
        self.assertAlmostEqual(stats["Re_theta"], 100*(.01/6)/.00002)
        self.assertEqual(stats["cf"], .003)
        self.assertEqual(station.q_edge_Pa, 5000)
        self.assertEqual(station.velocity_profile, "unspecified")
        self.assertEqual(Station.model_validate(station.model_dump()), station)
        for patch in ({"state":"separated"}, {"u_m_s":[0, 50, 40, 100, 100]},
                      {"u_m_s":[0, 50, 98.5, 99, 99]}, {"y_m":[0, .005, .005, .01, .011]},
                      {"u_m_s":[0, 50, 98.5, 100]}, {"applicability":None}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                ProfileStation.model_validate({**source, **patch})
        with self.assertRaisesRegex(ValueError, "dynamic pressure"):
            Station.model_validate({**station.model_dump(), "q_edge_Pa": 4900})

    def test_compilation_preserves_reference_and_uses_native_pressure(self):
        baseline = self.inventory.build("cruise", "nominal")
        original = self.inventory.model_dump()
        surface, sheet = self.study.compile(self.inventory, "surface")
        powered, _ = self.study.compile(self.inventory, "powered")
        case = powered.build("cruise", "nominal")
        self.assertEqual(self.inventory.model_dump(), original)
        self.assertEqual(case.study.operating_point, baseline.study.operating_point)
        self.assertNotEqual(case.study.flow_reference, baseline.study.flow_reference)
        self.assertEqual(case.case.q_inf_Pa, baseline.case.q_inf_Pa)
        self.assertAlmostEqual(case.case.local_flow["wing_inboard"].q_edge_Pa, case.case.q_inf_Pa*1.16**2)
        self.assertEqual(surface.build("cruise", "nominal").case.local_flow["wing_outboard"],
                         case.case.local_flow["wing_outboard"])
        self.assertIn("synthetic", next(r["source"] for r in sheet if r["model"] == "supplied_profile").lower())
        result = evaluate(case)
        self.assertEqual(len(result["unresolved"]), 50)
        self.assertFalse(result["missing_effects"])
        tail = case.case.local_flow["tail"]
        wall = tail.smooth_wall
        finish = next(r for r in result["rows"] if r["effect"] == "tail_L.finish")
        actual = rough_wall(wall.tau_wall_Pa/tail.q_edge_Pa, wall.Ue_m_s, wall.mu_Pa_s/wall.rho_kg_m3,
                            6e-6, tail.thickness_m)
        self.assertAlmostEqual(finish["force_N"], tail.q_edge_Pa*(actual.cf-wall.tau_wall_Pa/tail.q_edge_Pa))
        self.assertNotIn("smooth_wall", baseline.case.local_flow["wing"].model_dump())

    def test_profile_binding_ignores_the_source_note(self):
        point, area = self.inventory.points["cruise"], self.inventory.baseline.S_ref_m2
        before = operating_point_digest(point, area)
        self.assertEqual(operating_point_digest(point.model_copy(update={"source": "Renamed table"}), area),
                         before)
        self.assertNotEqual(operating_point_digest(point.model_copy(update={"ktas": 290}), area), before)
        self.assertNotEqual(operating_point_digest(point, area + 1), before)

    def test_wrong_condition_and_unknown_stations_rejected(self):
        self.inventory.points["cruise"].power_per_prop_W += 1
        with self.assertRaisesRegex(ValueError, "different operating point"):
            self.study.compile(self.inventory, "surface")
        self.study.surface["cruise"]["tail"].operating_point_sha256 = operating_point_digest(
            self.inventory.points["cruise"], self.inventory.baseline.S_ref_m2)
        self.study.assignments["wing_L.finish"] = "absent"
        compiled, _ = self.study.compile(self.inventory, "surface")
        with self.assertRaisesRegex(ValueError, "unknown station"):
            compiled.build("cruise", "nominal")

    def test_saved_replay_coverage_and_design_comparison_guard(self):
        # Keep the full scope and one operating point and tolerance group to exercise I/O.
        self.inventory.points = {"cruise": self.inventory.points["cruise"]}
        self.inventory.tolerances = {"rings": self.inventory.tolerances["rings"]}
        self.inventory.scenarios = {"nominal": {}}
        self.study.surface = {"cruise": self.study.surface["cruise"]}
        self.study.powered = {"cruise": self.study.powered["cruise"]}
        with TemporaryDirectory() as d:
            directory = Path(d)
            inventory, flow, out = [directory/p for p in ("inventory.json", "flow.json", "results")]
            inventory.write_text(self.inventory.model_dump_json(), encoding="utf-8")
            flow.write_text(self.study.model_dump_json(), encoding="utf-8")
            result = run(out, inventory, flow)
            self.assertEqual(verify(out), 9)
            self.assertEqual(json.loads((out/"comparison.json").read_bytes()), result)
            self.assertEqual(len(result["effects"]), 210)
            self.assertTrue(all(r["same_coverage"] for r in result["nominal"]))
            self.assertAlmostEqual(result["nominal"][-1]["counts"], .9421831905084058)
            before, after = [out/r["variant"]/r["case_id"] for r in result["nominal"][::2]]
            self.assertEqual(verify_results(after), evaluate(load_case(after/"case.snapshot.json")))
            with self.assertRaisesRegex(ValueError, "Different freestream or local flow"):
                compare_saved(before, after)
            stale = out/"stations.csv"
            stale.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stations.csv"):
                verify(out)
