"""Increment tables: phase points reproduce the plan, labels change nothing, blanks for refusals and scope changes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import evaluate
from exdrag.conditions import G0
from exdrag.studies.increments import Grid, _results, load_grid, run, verify
from exdrag.studies.plan import load_inventory

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "cases" / "atr42_inventory.yaml"
EXAMPLE = ROOT / "cases" / "atr42_increments.yaml"


def grid(phases, altitude_ft, speeds, isa=(0.0,), axis="ktas"):
    return Grid.model_validate({"version": "1", "id": "test", "applicability": "Test only", "phases": list(phases),
                                "altitude_ft": list(altitude_ft), axis: list(speeds), "isa_offset_K": list(isa)})


def variant(plan, change):
    data = plan.model_dump()
    change(data)
    return type(plan).model_validate(data)


def feature(data, assembly, feature_id):
    return next(f for f in data["assemblies"][assembly]["features"] if f["id"] == feature_id)


class Increments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def test_each_phase_point_reproduces_its_nominal_case(self):
        expected = dict(climb=0.757815, cruise=0.756008, descent=0.759831)
        for phase, counts in expected.items():
            point = self.plan.points[phase]
            result = _results(self.plan, grid([phase], [point.altitude_ft], [point.ktas], [point.isa_offset_K]))
            nominal = evaluate(self.plan.build(phase, "nominal"))
            row = result["increments"][0]
            with self.subTest(phase=phase):
                self.assertEqual(row["counts"], nominal["evaluated_subtotal"]["counts"])
                self.assertEqual(round(row["counts"], 6), counts)
                ledger = {r["effect"]: r["counts"] for r in nominal["rows"] if r["action"] == "add"}
                self.assertEqual({r["effect"]: r["counts"] for r in result["effects"]}, ledger)

    def test_mach_axis_round_trips(self):
        result = _results(self.plan, grid(["cruise"], [15000, 24000], [0.3, 0.45], [-10.0, 15.0], axis="mach"))
        for row, mach in zip(result["increments"], [0.3, 0.3, 0.45, 0.45] * 2):
            self.assertAlmostEqual(row["mach"], mach, places=12)

    def test_declared_labels_change_no_increment(self):
        def relabel(data):
            point = data["points"]["cruise"]
            point.update(mass_kg=12000, flap_deg=15, alpha_deg=6, cooling_schedule="assumed_high")
            for state in point["propellers"].values():
                state.update(power_W=200000, rpm=1200)
        table = grid(["cruise"], [5000, 20000], [180, 260])
        base, changed = _results(self.plan, table), _results(variant(self.plan, relabel), table)
        for a, b in zip(base["increments"], changed["increments"]):
            self.assertEqual(a["counts"], b["counts"])
            self.assertNotEqual(a["CL"], b["CL"])
        example = _results(self.plan, load_grid(EXAMPLE))["increments"]
        by_phase = {p: [r["counts"] for r in example if r["phase"] == p] for p in ("climb", "cruise", "descent")}
        self.assertEqual(by_phase["climb"], by_phase["cruise"])
        self.assertEqual(by_phase["descent"], by_phase["cruise"])

    def test_lift_coefficient_by_hand(self):
        point = self.plan.points["cruise"]
        row = _results(self.plan, grid(["cruise"], [point.altitude_ft], [point.ktas]))["increments"][0]
        hand = point.mass_kg * G0 * point.lift_over_weight / (row["q_Pa"] * self.plan.baseline.S_ref_m2)
        self.assertAlmostEqual(row["CL"], hand, places=12)
        self.assertEqual(round(hand, 5), 0.50595)

    def test_a_point_the_model_refuses_is_blank(self):
        result = _results(self.plan, grid(["cruise"], [0, 24000], [0.2, 0.5], axis="mach"))
        refused = [r for r in result["increments"] if not r["in_scope"]]
        self.assertEqual([(r["altitude_ft"], round(r["mach"], 2)) for r in refused], [(0, 0.5)])
        self.assertIn("Refused: Station wing at cruise: Turbulent one-fifth-power screen", refused[0]["scope_note"])
        self.assertTrue(all(refused[0][k] is None for k in ("counts", "force_N", "delta_cd", "held_counts")))
        self.assertFalse(any((r["altitude_ft"], r["grid_speed"]) == (0, 0.5) for r in result["effects"]))
        self.assertEqual([r["grid_speed"] for r in result["increments"]], [0.2, 0.5, 0.2, 0.5])

    def test_a_point_above_the_atmosphere_model_is_blank_on_either_axis(self):
        for axis, speed in (("ktas", 230), ("mach", 0.4)):
            rows = _results(self.plan, grid(["cruise"], [24000, 40000], [speed], axis=axis))["increments"]
            with self.subTest(axis=axis):
                self.assertTrue(rows[0]["in_scope"])
                self.assertEqual((rows[1]["in_scope"], rows[1]["counts"], rows[1]["grid_speed"]), (False, None, speed))
                self.assertIn("Refused: altitude_ft: Input should be less than or equal to", rows[1]["scope_note"])

    def test_a_point_that_changes_scope_is_blank(self):
        """Heads just above the cruise boundary layer are unresolved there and priced at a slower, thicker point."""
        heads = next(r for r in evaluate(self.plan.build("cruise", "nominal"))["rows"]
                     if r["effect"] == "wing_L.fasteners")
        tall = 1.02 * 0.001 / heads["size_over_delta"]

        def raise_heads(data):
            feature(data, "wing", "heads")["geometry"]["height_m"] = tall
        plan = variant(self.plan, raise_heads)
        point = plan.points["cruise"]
        slow, own = _results(plan, grid(["cruise"], [point.altitude_ft], [200, point.ktas]))["increments"]
        self.assertTrue(own["in_scope"])
        self.assertFalse(slow["in_scope"])
        self.assertIsNone(slow["counts"])
        self.assertIn("wing_L.fasteners unresolved -> screening", slow["scope_note"])

    def test_held_rows_and_fixed_stations_are_named(self):
        def install(data):
            wicks = feature(data, "wing", "wicks")
            wicks.update(action="add", owner="exdrag", geometry=dict(
                type="installed_area", delta_drag_area_m2=1e-4, source="Test increment"))
        result = _results(variant(self.plan, install), grid(["cruise"], [5000, 20000], [180, 260]))
        meta = result["metadata"]
        self.assertEqual(meta["fixed_thickness_stations"], {"barrel": 0.045})
        self.assertEqual(meta["held_rows"], {"wing_L.wicks": "installed_area", "wing_R.wicks": "installed_area"})
        for row in result["increments"]:
            self.assertAlmostEqual(row["held_counts"], 2 * 1e-4 / 54.5 * 1e4, places=12)
        self.assertIn("mass_kg", meta["not_in_any_method"])
        self.assertNotIn("ktas", meta["not_in_any_method"])

    def test_statements_are_checked(self):
        def override(data):
            station = self.plan.build("cruise", "nominal").case.local_flow["wing"]
            data["phase_stations"] = {"cruise": {"wing": station.model_dump()}}
        for plan, table, message in (
            (self.plan, grid(["takeoff"], [0], [150]), "Unknown phase takeoff"),
            (variant(self.plan, override), grid(["cruise"], [0], [150]), "fixed station overrides"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(plan, table)
        base = {"version": "1", "id": "t", "applicability": "t", "phases": ["cruise"], "altitude_ft": [0],
                "isa_offset_K": [0]}
        for extra in ({}, {"ktas": [150], "mach": [0.3]}, {"ktas": [0]}, {"mach": [0.3, 0.2]},
                      {"ktas": [150], "phases": ["cruise", "cruise"]}, {"ktas": [150], "altitude_ft": [5, 5]}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                Grid.model_validate({**base, **extra})

    def test_saved_table_replays_and_detects_edits(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            spec = folder / "grid.json"
            spec.write_text(grid(["cruise", "climb"], [10000, 24000], [0.3, 0.45], axis="mach").model_dump_json(),
                            encoding="utf-8")
            out = folder / "out"
            run(out, PLAN, spec)
            self.assertEqual(verify(out), 8)
            hashes = json.loads((out / "increments.manifest.json").read_bytes())
            meta = json.loads((out / "increments.json").read_bytes())["metadata"]
            self.assertEqual((meta["plan_sha256"], meta["grid_sha256"]),
                             (hashes["inventory.snapshot.json"], hashes["grid.snapshot.json"]))
            self.assertIn("Drag increment table", (out / "index.html").read_text(encoding="utf-8"))
            table = out / "increments.csv"
            table.write_bytes(table.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "checksum mismatch for increments.csv"):
                verify(out)


if __name__ == "__main__":
    unittest.main()
