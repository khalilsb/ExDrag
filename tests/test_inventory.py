import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import Case, evaluate, load_case, verify_results
from exdrag.studies.plan import Inventory, load_inventory
from exdrag.studies.common import compare
from exdrag.studies.inventory import run, summarize, verify as verify_study

INPUT = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"


def keyed(result):
    return {r["effect"]: r for r in result["rows"] if r["action"] != "comparison"}


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = load_inventory(INPUT)

    def setUp(self):
        self.plan = self.original.model_copy(deep=True)

    def test_manual_doors_and_access_panels(self):
        case = self.plan.build("cruise", "nominal")
        actual = keyed(evaluate(case))
        manual = []
        for side in ("L", "R"):
            for prefix, zone, station, effect, count, h, length in (
                ("door", "fuselage", "barrel", "leading_edge", 1, .0006, 1.6),
                ("access", "wing", "wing", "laps", 6, .0005, .45),
            ):
                name = f"{prefix}_{side}"
                manual.append(dict(id=name+".edge", effect=name+"."+effect, zone=zone,
                                   action="add", owner="exdrag", station=station, count=count,
                                   geometry=dict(type="sheet_joint", sketch="c", matched_profile=True,
                                                 signed_height_m=h, length_m=length, edge_to_flow_deg=90)))
            manual.append(dict(id=f"door_{side}.seal", effect=f"door_{side}.seal_leakage",
                               zone="fuselage", action="unresolved", owner="systems",
                               geometry=dict(type="unmodeled", reason="Need seal pressure")))
        expected = evaluate(Case(schema_version="0.3", case=case.case, baseline=case.baseline,
                                 features=manual))
        for row in expected["rows"]:
            for field in ("id", "zone", "station", "status", "owner", "count", "basis",
                          "method", "q_basis_Pa", "area_basis_m2", "projection", "force_N", "counts"):
                self.assertEqual(actual[row["effect"]][field], row[field])
        q_eff = 6284.267860619388 * .75 * (.0006/.045)**(1/3)
        self.assertAlmostEqual(actual["door_L.leading_edge"]["force_N"], q_eff*.4*.0006*1.6)
        self.assertIsNone(actual["door_R.seal_leakage"]["counts"])

    def test_scope_bridge_to_original(self):
        old = keyed(evaluate(load_case(INPUT.with_name("atr42_600.yaml"))))
        new = keyed(evaluate(self.plan.build("cruise", "nominal")))
        for source, targets in {
            "fuselage_seams": ["body.rings"],
            "door_group.leading_edge": ["door_L.leading_edge", "door_R.leading_edge"],
            "access_panels.laps": ["access_L.laps", "access_R.laps"],
            "wing_fasteners": ["wing_L.fasteners", "wing_R.fasteners"],
            "cowls.finish": ["cowl_L.finish", "cowl_R.finish"],
        }.items():
            self.assertEqual(old[source]["count"], sum(new[k]["count"] for k in targets))
            for field in ("counts", "force_N"):
                self.assertAlmostEqual(old[source][field], sum(new[k][field] for k in targets), places=8)

    def test_independent_instances_local_covers_global_circuits(self):
        group = self.plan.assemblies["door"]
        group.features[0].covers = ["lip"]
        left, _, right, _ = group.expand()
        self.assertEqual(left.covers, ["door_L.lip"])
        self.assertEqual(right.covers, ["door_R.lip"])
        left.geometry.length_m = 2
        self.assertEqual(right.geometry.length_m, 1.6)
        self.assertEqual(group.features[0].geometry.length_m, 1.6)
        raw = self.original.model_dump()
        duct = raw["assemblies"]["cooling"]["features"][-1]
        duct.update(action="add", owner="exdrag",
                    geometry=dict(type="cooling_stream", circuit_id="shared", mdot_kg_s=1,
                                  V_exit_x_m_s=100, exit_area_m2=.2, exit_normal_x=1,
                                  p_exit_minus_ambient_Pa=0, uniform_capture=True, source="test"))
        with self.assertRaisesRegex(ValueError, "cooling circuit"):
            Inventory.model_validate(raw).build("cruise", "nominal")

    def test_missing_scope_comparison_and_baseline(self):
        self.plan.assemblies["door"].features[1].action = "comparison"
        case = self.plan.build("climb", "nominal")
        self.assertEqual(evaluate(case)["missing_effects"],
                         ["door_L.seal_leakage", "door_R.seal_leakage"])
        with self.assertRaisesRegex(ValueError, "missing effects"):
            list(summarize(self.plan))
        self.plan.baseline.embedded_effects.append("body.rings")
        with self.assertRaisesRegex(ValueError, "duplicate a baseline"):
            self.plan.build("cruise", "nominal")

    def test_condition_and_local_scaling(self):
        self.plan.stations["wing"].speed_ratio = .9
        self.plan.stations["wing"].drag_projection = .8
        case = self.plan.build("cruise", "nominal")
        state = case.study.operating_point.resolved(case.baseline.S_ref_m2)
        self.assertAlmostEqual(state["mach"], .478126115)
        self.assertAlmostEqual(state["lift_N"], 17670*9.80665)
        self.assertAlmostEqual(state["CL"], 17670*9.80665/(54.5*6284.26786062))
        # Independent cruise inputs from the original case, rounded at source.
        re_ref = .56860678165 * 148.6744444444 * 1.2 / .00001550228105
        # The archived viscosity is rounded to 1e-14 Pa s (~3.3e-10 relative half-step).
        self.assertAlmostEqual(state["Re_ref"], re_ref, delta=re_ref*5e-10)
        result = evaluate(case)
        self.assertAlmostEqual(result["boundary_layers"]["wing"]["re_x"], .9*state["Re_ref"])
        row = keyed(result)["access_L.laps"]
        self.assertAlmostEqual(case.case.local_flow["wing"].q_edge_Pa, .81*state["q_Pa"])
        self.assertAlmostEqual(row["force_N"], row["q_basis_Pa"]*.4*.0005*.45*6*.8)

    def test_unmatched_states_block_comparison(self):
        base = self.plan.build("cruise", "nominal")
        asymmetric = {"left": {"power_W": 1100000, "rpm": 950}, "right": {"power_W": 0, "rpm": 0}}
        for field, value in (("mass_kg", 16000), ("alpha_deg", 2), ("beta_deg", 2), ("cg_percent_mac", 30),
                             ("flap_deg", 15), ("elevator_deg", 1), ("propellers", asymmetric),
                             ("cooling_schedule", "different")):
            with self.subTest(field=field):
                raw = self.plan.model_dump()
                raw["points"]["cruise"][field] = value
                plan = Inventory.model_validate(raw)
                other = plan.build("cruise", "low")
                self.assertEqual(base.case.q_inf_Pa, other.case.q_inf_Pa)
                with self.assertRaisesRegex(ValueError, "operating_point"):
                    list(compare(base, other))

    def test_isolated_limits_and_no_mutation(self):
        self.plan.scenarios["doors_only"] = {"doors": "low"}
        before = self.plan.model_dump()
        base = self.plan.build("cruise", "nominal")
        changed = self.plan.build("cruise", "doors_only")
        changes = [r for r in compare(base, changed) if r["delta_counts"]]
        self.assertEqual({r["effect"] for r in changes}, {"door_L.leading_edge", "door_R.leading_edge"})
        for r in changes:
            self.assertAlmostEqual(r["after_counts"]/r["before_counts"], (.4/.6)**(4/3))
        high = keyed(evaluate(self.plan.build("cruise", "high")))
        self.assertIn("DEMO-COATING-A", high["cowl_R.finish"]["evidence"])
        self.assertIn("ks_um=20", high["cowl_R.finish"]["evidence"])
        self.assertEqual(self.plan.model_dump(), before)

    def test_reject_invalid_inputs(self):
        for field, sub, key, value in (
            ("points", "climb", "altitude_ft", 40000),
            ("points", "cruise", "propellers", {"left": {"power_W": -1, "rpm": 950}}),
            ("points", "cruise", "propellers", {}),
            ("points", "cruise", "alpha_deg", 95),
            ("points", "cruise", "angle_reference", None),
            ("points", "cruise", "ktas", float("inf")),
            ("points", "cruise", "version", "2"),
            ("stations", "wing", "historical_edge_m", .02),
            ("assemblies", "door", "instances", ["door_L", "door_L"]),
            ("scenarios", "nominal", "doors", "high"),
            ("scenarios", "low", "typo", "low"),
            ("tolerances", "doors", "low", .7),
            ("tolerances", "doors", "nominal", .55),
            ("tolerances", "doors", "dimension", "length_cm"),
            ("tolerances", "doors", "effects", ["door_L.seal_leakage"]),
            ("tolerances", "doors", "effects", ["door_L.leading_edge"]*2),
            ("tolerances", "cowl_finish", "low", -1),
        ):
            with self.subTest(field=field, sub=sub, key=key, value=value), self.assertRaises(ValueError):
                raw = self.plan.model_dump()
                raw[field][sub][key] = value
                Inventory.model_validate(raw).build("cruise", "nominal")

    def test_out_of_domain_limit_blocks_export(self):
        with TemporaryDirectory() as d:
            src, out = Path(d)/"input.json", Path(d)/"batch"
            self.plan.tolerances["rings"].high = 50
            src.write_text(self.plan.model_dump_json(), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "body.rings"):
                run(out, src)
            self.assertFalse(out.exists())

    def test_full_matrix_and_integrity(self):
        with TemporaryDirectory() as d:
            out = Path(d)
            rows = run(out, INPUT)
            self.assertEqual(len(rows), 9)
            self.assertEqual(verify_study(out), 9)
            html = (out/"index.html").read_text(encoding="utf-8")
            self.assertIn("DEMO-COATING-A", html)
            self.assertEqual(html.count("/summary.html"), 9)
            nominal = {r["phase"]: r for r in rows if r["scenario"] == "nominal"}
            self.assertAlmostEqual(nominal["cruise"]["subtotal_counts"], .756007942709286)
            for row in rows:
                result = verify_results(out/row["case_id"])
                self.assertEqual(result["input_sha256"], row["input_sha256"])
                self.assertEqual((row["evaluated"], row["included"], row["unresolved"], row["missing"]),
                                 (18, 2, 50, 0))
                self.assertEqual(set(keyed(result)), set(self.plan.expected_effects))
                for unit in ("N", "counts"):
                    delta = row["subtotal_"+unit] - nominal[row["phase"]]["subtotal_"+unit]
                    self.assertAlmostEqual(row["change_"+unit], delta)
                for effect in result["rows"]:
                    if effect["action"] != "add":
                        self.assertIsNone(effect["force_N"])
                        self.assertIsNone(effect["counts"])
            with (out/"effects.csv").open(encoding="utf-8-sig", newline="") as stream:
                changes = list(csv.DictReader(stream))
            self.assertEqual(len(changes), 630)
            self.assertEqual(sum(r["delta_counts"] == "" for r in changes), 52*9)
            (out/"effects.csv").write_text("stale", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "effects.csv"):
                verify_study(out)
