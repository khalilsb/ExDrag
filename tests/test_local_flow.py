"""Profile reduction, condition matching and flow-study replay."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import compare_saved, evaluate, load_case, verify_results
from exdrag.studies.plan import load_inventory
from exdrag.studies.local_flow import ExtractedStation, FlowStudy, ProfileStation, load_flow_study, operating_point_digest
from exdrag.roughness import rough_wall
from exdrag.schema import Station
from exdrag.studies.flow import _onset_cell, _onset_note, _results, render, run, verify
from exdrag.studies.inventory import summarize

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
            self.assertEqual(self.study.variants(), ("reference", "surface", "powered"))
            self.assertNotIn("max_mesh_force_change_counts", self.study.model_dump())
            self.assertNotIn("meshes", result)
            self.assertFalse((out/"meshes.csv").exists())
            self.assertEqual(json.loads((out/"comparison.json").read_bytes()), result)
            self.assertEqual(len(result["effects"]), 210)
            page = (out/"index.html").read_text(encoding="utf-8")
            self.assertIn("Ranges under critical onset", page)
            self.assertIn("Regime-dependent: none.", page)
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


class OnsetComparison(unittest.TestCase):
    def test_cells_and_note_name_dependent_and_unavailable_groups(self):
        def row(variant, phase, group, value, rank, dependent):
            return dict(variant=variant, phase=phase, group=group, critical_onset_range_counts=value,
                        critical_onset_rank=rank, regime_dependent=dependent)
        rows = [row("reference", "climb", "cowl_finish", 0.0, 2, True),
                row("reference", "climb", "rings", .15, 1, False),
                row("powered", "climb", "cowl_finish", None, None, None),
                row("powered", "climb", "rings", .165, None, False)]
        self.assertEqual([_onset_cell(r) for r in rows],
                         ["0.000000 (2)", "0.150000 (1)", "not available", "0.165000"])
        note = _onset_note(rows)
        self.assertIn("below ks+ 5.", note)
        self.assertIn("Regime-dependent: cowl finish.", note)
        self.assertIn("no onset rank: climb, with slipstream (cowl finish).", note)
        self.assertNotIn("Above onset", _onset_note(rows[:2]))
        self.assertIn("Regime-dependent: none.", _onset_note(rows[1:2]))


class ExtractedLine(unittest.TestCase):
    """Shared setup: a nondimensional CFD line on the cruise tail. Holds no tests."""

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


class ExtractedProfileTests(ExtractedLine):
    """One line through compilation to the ledger."""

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

    def test_edge_shift_against_the_users_limit(self):
        fine = dict(self.source["fine"])
        V = self.flow["speed"]
        # Speed still rising 1.5% above the layer at constant pressure: the edge follows the line end.
        fine["u"] = [self.Ue/V*min(1, y/1000/self.delta_e)**(1/7)*(1 + .005*max(0.0, y/1000/self.delta_e - 1))
                     for y in fine["y"]]
        _, tail, sheet = self.compile(fine=fine, max_edge_disagreement=None, max_edge_shift=.15)
        self.assertRegex(sheet["rejection"], r"^Unstable edge: delta99 changes by 0\.\d+ when the line is cut to 0\.75")
        self.assertGreater(sheet["edge_shift"], .15)
        self.assertTrue(all(r["status"] == "unresolved" for r in tail))
        _, _, sheet = self.compile(max_edge_disagreement=None, max_edge_shift=.15)
        self.assertIsNone(sheet["rejection"])
        self.assertLess(sheet["edge_shift"], 1e-9)
        # Without the limit the shift is not computed.
        self.assertIsNone(self.compile()[2]["edge_shift"])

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
                      dict(coarse=self.source["fine"], max_mesh_difference=.1), dict(applicability=None),
                      dict(max_edge_disagreement=None)):
            with self.subTest(patch=list(patch)), self.assertRaises(ValueError):
                ExtractedStation.model_validate({**self.source, **patch})


class MeshForceTests(ExtractedLine):
    """A second mesh carried through the ledger: variants, tables, limit and replay."""

    def restricted(self, scale=1.02, limit=None, mesh_limit=.2, **patch):
        self.source.update(coarse=dict(self.bent(scale=scale), mesh_id="coarse"), max_mesh_difference=mesh_limit)
        self.source.update(patch)
        self.study.surface = {"cruise": {**self.study.surface["cruise"],
                                         "tail": ExtractedStation.model_validate(self.source)}}
        self.study.powered = {"cruise": self.study.powered["cruise"]}
        self.study.max_mesh_force_change_counts = limit
        self.inventory.points = {"cruise": self.inventory.points["cruise"]}
        self.inventory.tolerances = {"rings": self.inventory.tolerances["rings"]}
        self.inventory.scenarios = {"nominal": {}}

    def results(self):
        return _results(self.inventory, self.study, lambda _, plan: list(summarize(plan)))

    def test_a_second_mesh_adds_a_variant_that_prices_from_it(self):
        self.restricted()
        self.assertEqual(self.study.variants(), ("reference", "surface", "powered", "coarse"))
        surface, fine = self.study.compile(self.inventory, "surface")
        coarse, rough = self.study.compile(self.inventory, "coarse")
        a, b = surface.phase_stations["cruise"]["tail"], coarse.phase_stations["cruise"]["tail"]
        self.assertAlmostEqual(b.thickness_m/a.thickness_m, 1.02, places=6)
        sheets = {d["variant"]: d for d in (*fine, *rough) if d["station"] == "tail"}
        self.assertEqual((sheets["surface"]["mesh_id"], sheets["coarse"]["mesh_id"]), ("fine", "coarse"))
        # Stations without a second mesh are the same in both variants.
        self.assertEqual(surface.phase_stations["cruise"]["wing_inboard"], coarse.phase_stations["cruise"]["wing_inboard"])

    def test_force_change_reconciles_with_the_effect_rows(self):
        self.restricted()
        result, _ = self.results()
        self.assertEqual({r["station"] for r in result["meshes"]}, {"tail"})
        self.assertTrue(all(r["coarse_status"] == r["fine_status"] == "screening" for r in result["meshes"]))
        total, = result["mesh_totals"]
        self.assertAlmostEqual(total["change_counts"], sum(r["change_counts"] for r in result["meshes"]), places=12)
        self.assertNotEqual(total["change_counts"], 0)
        self.assertIsNone(total["limit_counts"])
        self.assertEqual(self.results()[0], result)
        # The page charts the same per-effect changes its table is summed from.
        page = render(result, self.inventory, self.study)
        self.assertIn("Coarse minus fine mesh, by effect", page)
        for row in result["meshes"]:
            self.assertIn(f'{row["change_counts"]:+.6f}', page)

    def test_the_users_force_limit_stops_the_study(self):
        self.restricted()
        change = abs(self.results()[0]["mesh_totals"][0]["change_counts"])
        self.study.max_mesh_force_change_counts = change*2
        self.results()
        self.study.max_mesh_force_change_counts = change/2
        with self.assertRaisesRegex(ValueError, "Mesh dependent: cruise changes by .* counts on the coarse mesh, limit"):
            self.results()
        with self.assertRaisesRegex(ValueError, "needs an extracted station with a coarse line"):
            FlowStudy.model_validate({**load_flow_study(FLOW).model_dump(), "max_mesh_force_change_counts": 1.0})

    def test_mesh_dependent_line_is_rejected_on_both_meshes(self):
        self.restricted(scale=1.1, mesh_limit=.05, fallback=dict(plate_x_m=.75, speed_ratio=.95))
        _, fine = self.study.compile(self.inventory, "surface")
        _, coarse = self.study.compile(self.inventory, "coarse")
        for sheet in (*[d for d in fine if d["station"] == "tail"], *[d for d in coarse if d["station"] == "tail"]):
            self.assertEqual(sheet["model"], "fallback_plate")
            self.assertRegex(sheet["rejection"], "^Mesh dependent")
        self.assertEqual(self.results()[0]["mesh_totals"][0]["change_counts"], 0)

    def test_a_line_bad_on_either_mesh_is_rejected_on_both(self):
        self.restricted(coarse=dict(self.bent(reverse=True), mesh_id="coarse"))
        for variant, pattern in (("surface", "^Coarse mesh coarse: Separated"), ("coarse", "^Separated")):
            _, sheets = self.study.compile(self.inventory, variant)
            self.assertRegex([d for d in sheets if d["station"] == "tail"][0]["rejection"], pattern)
        result, _ = self.results()
        self.assertEqual(result["mesh_totals"][0]["change_counts"], 0)
        self.assertTrue(all(r["fine_status"] == r["coarse_status"] == "unresolved" for r in result["meshes"]))
        # A fine-mesh failure is reported the other way round.
        self.restricted(fine=self.bent(reverse=True))
        _, sheets = self.study.compile(self.inventory, "coarse")
        self.assertRegex([d for d in sheets if d["station"] == "tail"][0]["rejection"], "^Fine mesh fine: Separated")

    def test_a_method_refusing_one_mesh_is_not_a_drag_change(self):
        # Both lines are accepted, but the thin coarse layer is outside the tail methods' domain.
        self.restricted(scale=.05, mesh_limit=1.0)
        with self.assertRaisesRegex(ValueError, "cruise changes coverage on the coarse mesh for .*tail_L.inspection_lap"):
            self.results()

    def test_saved_study_replays_and_reports_the_meshes(self):
        self.restricted(limit=1.0)
        with TemporaryDirectory() as d:
            inventory, flow, out = [Path(d)/p for p in ("inventory.json", "flow.json", "results")]
            inventory.write_text(self.inventory.model_dump_json(), encoding="utf-8")
            flow.write_text(self.study.model_dump_json(), encoding="utf-8")
            result = run(out, inventory, flow)
            self.assertEqual(verify(out), 12)
            self.assertTrue((out/"coarse/study.manifest.json").exists() and (out/"mesh_totals.csv").exists())
            self.assertIn("Mesh dependence", (out/"index.html").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((out/"comparison.json").read_bytes()), result)
            (out/"meshes.csv").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "meshes.csv"):
                verify(out)
