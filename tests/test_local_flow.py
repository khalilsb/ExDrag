"""Profile reduction, condition matching and flow-study replay."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import compare_saved, evaluate, load_case, verify_results
from exdrag.studies.plan import load_inventory
from exdrag.studies.local_flow import ExtractedStation, ProfileStation, load_flow_study, operating_point_digest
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
        self.inventory.points["cruise"].propellers["right"].power_W += 1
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


class ExtractedProfileTests(unittest.TestCase):
    """A nondimensional CFD line on the cruise tail, through compilation to the ledger."""

    def setUp(self):
        self.inventory = load_inventory(INPUT)
        self.study = load_flow_study(FLOW)
        point = self.inventory.points["cruise"]
        self.flow = point.flow()
        V, rho = self.flow["speed"], self.flow["rho"]
        self.Ue, self.delta_e = .95*V, .004
        # Solver units: y in mm, velocity over V, pressure over rho V^2.
        y = [4*self.delta_e*(k/200)**2 for k in range(201)]
        self.source = dict(
            kind="extracted", state="attached_turbulent", surface="Horizontal stabilizer",
            source="Synthetic line for interface tests", mesh_id="fine",
            operating_point_sha256=operating_point_digest(point, self.inventory.baseline.S_ref_m2),
            length_scale_m=.001, velocity_scale_m_s=V, pressure_scale_Pa=rho*V*V, rho_kg_m3=rho,
            mu_Pa_s=self.flow["mu"], max_edge_disagreement=.02,
            applicability="Synthetic attached line for interface tests",
            fine=dict(mesh_id="fine", y=[yi*1000 for yi in y],
                      u=[self.Ue/V*min(1, yi/self.delta_e)**(1/7) for yi in y],
                      p=[.4]*len(y), tau_wall=15/(rho*V*V)))
        self.source.pop("mesh_id")

    def compile(self, **patch):
        self.study.surface["cruise"]["tail"] = ExtractedStation.model_validate({**self.source, **patch})
        inventory, diagnostics = self.study.compile(self.inventory, "surface")
        rows = evaluate(inventory.build("cruise", "nominal"))["rows"]
        tail = [r for r in rows if r["station"] == "tail"]
        sheet = [d for d in diagnostics if d["phase"] == "cruise" and d["station"] == "tail"][0]
        return inventory.phase_stations["cruise"]["tail"], tail, sheet

    def bent(self, scale=1.0, reverse=False):
        fine = dict(self.source["fine"])
        fine["y"] = [y*scale for y in fine["y"]]
        if reverse:
            fine["u"] = [*fine["u"][:3], -.01, *fine["u"][4:]]
        return fine

    def test_accepted_line_prices_the_tail(self):
        station, tail, sheet = self.compile()
        self.assertEqual(station.thickness_definition, "delta99")
        self.assertAlmostEqual(station.thickness_m/(.99**7*self.delta_e), 1, places=3)
        self.assertAlmostEqual(station.q_edge_Pa/(.5*self.flow["rho"]*self.Ue**2), 1, places=9)
        self.assertAlmostEqual(station.smooth_wall.tau_wall_Pa, 15, places=9)
        self.assertTrue(all(r["status"] == "screening" for r in tail))
        self.assertEqual((sheet["model"], sheet["edge_method"], sheet["rejection"]),
                         ("extracted_profile", "reconstructed", None))
        self.assertLess(sheet["edge_disagreement"], 1e-9)
        self.assertAlmostEqual(sheet["speed_ratio"], .95, places=9)

    def test_rejection_reaches_every_ledger_row(self):
        station, tail, sheet = self.compile(fine=self.bent(reverse=True))
        self.assertEqual(station.state, "unknown")
        self.assertEqual(sheet["model"], "rejected")
        # The station's placeholder pressure is never reported as a flow state.
        self.assertEqual((sheet["q_edge_Pa"], sheet["q_edge_over_q_inf"], sheet["speed_ratio"]), (None, None, None))
        self.assertRegex(sheet["rejection"], "^Separated")
        self.assertTrue(tail and all(r["status"] == "unresolved" for r in tail))
        self.assertTrue(all("Extracted profile rejected. Separated" in r["note"] for r in tail))

    def test_named_fallback_replaces_a_rejected_line(self):
        fallback = dict(plate_x_m=.75, speed_ratio=.95)
        station, tail, sheet = self.compile(fine=self.bent(reverse=True), fallback=fallback)
        self.assertEqual(sheet["model"], "fallback_plate")
        self.assertRegex(sheet["rejection"], "^Separated")
        self.assertIsNotNone(station.flat_plate)
        self.assertTrue(all(r["status"] == "screening" for r in tail))

    def test_mesh_dependence_against_the_users_limit(self):
        coarse = dict(self.bent(scale=1.1), mesh_id="coarse")
        _, tail, sheet = self.compile(coarse=coarse, max_mesh_difference=.05)
        self.assertRegex(sheet["rejection"], r"^Mesh dependent: (delta99_m|theta_m) changes by 0\.1 ")
        self.assertTrue(all(r["status"] == "unresolved" for r in tail))
        _, tail, sheet = self.compile(coarse=coarse, max_mesh_difference=.2)
        self.assertIsNone(sheet["rejection"])
        self.assertAlmostEqual(sheet["mesh_difference"], .1, places=6)

    def test_edge_disagreement_against_the_users_limit(self):
        fine = dict(self.source["fine"])
        V, rho = self.flow["speed"], self.flow["rho"]
        # Outer speed rising 20% per mm of height: the outer-velocity edge is badly off.
        outer = [self.Ue*(1 + .2*y) for y in fine["y"]]
        fine["p"] = [(40000 - .5*rho*o*o)/(rho*V*V) for o in outer]
        fine["u"] = [o/V*min(1, y/1000/self.delta_e)**(1/7) for o, y in zip(outer, fine["y"])]
        _, _, sheet = self.compile(fine=fine)
        self.assertRegex(sheet["rejection"], "^Edge methods disagree")

    def test_rejected_station_blocks_ranking_its_tolerance_group(self):
        from exdrag.studies.inventory import summarize
        from exdrag.studies.ranking import analyze, expand_plan
        self.study.surface["cruise"]["tail"] = ExtractedStation.model_validate(
            {**self.source, "fine": self.bent(reverse=True)})
        inventory, _ = self.study.compile(self.inventory, "surface")
        inventory.points = {"cruise": inventory.points["cruise"]}
        inventory.phase_stations = {"cruise": inventory.phase_stations["cruise"]}
        with self.assertRaisesRegex(ValueError, "unpriced tolerance target tail_L.*Extracted profile rejected. Separated"):
            analyze(inventory, list(summarize(expand_plan(inventory))))

    def test_record_requires_scales_and_paired_limits(self):
        for patch in (dict(pressure_scale_Pa=None), dict(density_scale_kg_m3=1.0, fine={**self.source["fine"], "rho": [1.0]*201}),
                      dict(coarse={**self.source["fine"], "mesh_id": "coarse"}),
                      dict(coarse=self.source["fine"], max_mesh_difference=.1), dict(applicability=None)):
            with self.subTest(patch=list(patch)), self.assertRaises(ValueError):
                ExtractedStation.model_validate({**self.source, **patch})
