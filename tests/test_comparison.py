from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from exdrag import (Case, compare_saved, evaluate, load_case, verify_comparison,
                    write_comparison, write_results)
from exdrag.artifacts import write_manifest
from exdrag.cli import main
from exdrag.conditions import OperatingPoint
from exdrag.studies.plan import load_inventory

ROOT = Path(__file__).resolve().parents[1]
# Standard density is 1.0 kg/m³ here, so 100 m/s gives 5000 Pa.
POINT = OperatingPoint(altitude_ft=6772.624, ktas=194.384449, source="Synthetic cruise")


class SavedComparisons(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = Case.model_validate(dict(
            schema_version="0.3",
            study=dict(configuration="Full aircraft", geometry_revision="A",
                       operating_point=POINT.model_dump(), flow_reference="FLOW-1",
                       scope_reference="Rev1", expected_effects=["mount"]),
            case=dict(id="before", q_inf_Pa=5000, V_inf_m_s=100),
            baseline=dict(id="smooth", S_ref_m2=50, transition="fully_turbulent"),
            features=[dict(id="fixture", effect="mount", zone="body", owner="exdrag", action="add",
                           geometry=dict(type="installed_area", delta_drag_area_m2=.0025,
                                         source="Synthetic installation delta"))]))
        self.before = self.save(self.base, "before")
        self.other = self.base.model_copy(deep=True)
        self.other.case.id = "after"

    def save(self, model, name="after"):
        folder = self.root/name
        write_results(model, evaluate(model), folder)
        return folder

    def test_transfer_needs_bound_evidence_and_preserves_total(self):
        self.other.baseline.id = "mesh_resolved"
        self.other.baseline.embedded_effects = ["mount"]
        row = self.other.features[0]
        row.owner, row.action, row.evidence = "CFD", "included", "Mesh revision B"
        after = self.save(self.other)
        result = compare_saved(self.before, after)
        self.assertEqual(result["rows"][0]["change"], "baseline_transfer")
        self.assertIsNone(result["rows"][0]["delta_counts"])
        self.assertIsNone(result["fixed_scope_delta"])
        self.assertIsNone(result["reconstructed_delta"])
        self.assertTrue(result["blockers"])
        bridge = dict(version="1", before_counts=250, after_counts=250.5,
                      before_input_sha256=result["before"]["input_sha256"],
                      after_input_sha256=result["after"]["input_sha256"],
                      evidence="Synthetic CFD baseline from the program workflow")
        reconciled = compare_saved(self.before, after, bridge=bridge)
        self.assertEqual(reconciled["blockers"], [])
        self.assertEqual(reconciled["reconstructed_delta"]["counts"], 0)
        self.assertIsNone(reconciled["matched_effect_delta"])
        with self.assertRaisesRegex(ValueError, "ordered input hashes"):
            compare_saved(after, self.before, bridge=bridge)
        with self.assertRaises(ValueError):
            compare_saved(self.before, after, bridge={**bridge, "evidence": ""})
        bridge_file = self.root/"bridge.json"
        bridge_file.write_text(json.dumps(bridge), encoding="utf-8")
        with redirect_stdout(StringIO()) as captured:
            self.assertEqual(main(["--compare", str(self.before), str(after),
                                   "--bridge", str(bridge_file), "--strict"]), 0)
        self.assertIn("0.000000 counts", captured.getvalue())

    def test_matched_signed_change_uses_effect_not_id(self):
        row = self.other.features[0]
        row.id = "renamed"
        row.geometry.delta_drag_area_m2 = -.001
        result = compare_saved(self.before, self.save(self.other))
        self.assertEqual(result["rows"][0]["change"], "changed")
        self.assertAlmostEqual(result["fixed_scope_delta"]["counts"], -.7)
        self.assertAlmostEqual(result["fixed_scope_delta"]["force_N"], -17.5)
        self.assertEqual(result["blockers"], [])

    def test_added_removed_and_missing_keys(self):
        self.other.features[0].effect = "replacement"
        self.other.study.expected_effects.append("replacement")
        result = compare_saved(self.before, self.save(self.other))
        self.assertEqual([r["change"] for r in result["rows"]], ["removed", "added"])
        self.assertEqual(result["after"]["missing_effects"], ["mount"])
        self.assertTrue(all(r["delta_counts"] is None for r in result["rows"]))
        self.assertIsNone(result["matched_effect_delta"])
        self.assertIsNone(result["fixed_scope_delta"])

    def test_unresolved_is_never_savings(self):
        row = self.other.features[0]
        row.action, row.owner = "unresolved", "survey"
        after = self.save(self.other)
        for a, b, status in [(self.before, after, "newly_unresolved"),
                             (after, self.before, "newly_resolved")]:
            result = compare_saved(a, b)
            self.assertEqual(result["rows"][0]["change"], status)
            self.assertIsNone(result["fixed_scope_delta"])
            self.assertIsNone(result["rows"][0]["delta_N"])

    def test_combined_coverage_and_alternative_do_not_multiply_drag(self):
        for case in (self.base, self.other):
            case.features[0].covers = ["blade"]
            case.study.expected_effects.append("blade")
            case.features.append(case.features[0].model_copy(
                deep=True, update={"action": "comparison", "id": "alternative"}))
        self.other.features[0].geometry.delta_drag_area_m2 *= 2
        before = self.save(self.base, "combined")
        result = compare_saved(before, self.save(self.other))
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["rows"][0]["change"], "covered")
        self.assertIsNone(result["rows"][0]["before_counts"])
        self.assertAlmostEqual(result["fixed_scope_delta"]["counts"], .5)
        self.other.features[0].covers.clear()
        result = compare_saved(before, self.save(self.other))
        self.assertEqual(result["after"]["missing_effects"], ["blade"])
        self.assertIsNone(result["fixed_scope_delta"])

    def test_unmatched_and_reclassified(self):
        for obj, key, value in (("case", "q_inf_Pa", 4999.9), ("baseline", "S_ref_m2", 49),
                                ("baseline", "transition", "unknown"),
                                ("study", "configuration", "Half model"),
                                ("study", "flow_reference", "other")):
            with self.subTest(field=key):
                other = self.other.model_copy(deep=True)
                setattr(getattr(other, obj), key, value)
                with self.assertRaisesRegex(ValueError, "Different"):
                    compare_saved(self.before, self.save(other))
        self.other.features[0].count = 2
        result = compare_saved(self.before, self.save(self.other))
        self.assertEqual(result["rows"][0]["change"], "installation_changed")
        self.assertIsNone(result["fixed_scope_delta"])
        self.other.features[0].count = 1
        self.other.features[0].action = "included"
        self.other.features[0].owner = "supplier"
        self.other.features[0].evidence = "Deck B"
        result = compare_saved(self.before, self.save(self.other))
        self.assertEqual(result["rows"][0]["change"], "owner_changed")
        self.assertIsNone(result["fixed_scope_delta"])

    def test_operating_point_guard_precedes_export(self):
        plan = load_inventory(ROOT/"cases/atr42_inventory.yaml")
        before = self.save(plan.build("cruise", "nominal"), "original")
        plan.points["cruise"].propellers["right"].power_W += 1
        after = self.save(plan.build("cruise", "low"))
        out = self.root/"out"
        with redirect_stderr(StringIO()) as captured, self.assertRaises(SystemExit) as caught:
            main(["--compare", str(before), str(after), "-o", str(out)])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("operating_point: propellers.right.power_W (1100000.0 / 1100001.0)", captured.getvalue())
        self.assertFalse(out.exists())

    def test_archived_joint_profiles_strict_csv_and_fresh_destination(self):
        runs = ROOT/"sample_outputs/hoerner/atr42"
        out = self.root/"out"
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--compare", str(runs/"sharp"), str(runs/"rounded"),
                                   "--strict", "-o", str(out)]), 2)
        report = json.loads((out/"comparison.json").read_bytes())
        self.assertAlmostEqual(report["fixed_scope_delta"]["counts"], -.26961, places=5)
        self.assertEqual(report["blockers"], [])
        with (out/"effects.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(sum(r["change"] == "changed" for r in rows), 3)
        self.assertEqual(sum(r["delta_counts"] == "" for r in rows), 5)
        page = (out/"comparison.html").read_text(encoding="utf-8")
        self.assertEqual(page.count("<svg"), 1)  # the waterfall of the three priced changes
        self.assertEqual(page.count('height="16" rx="2"'), 4)  # three steps and the total
        with self.assertRaises(FileExistsError):
            write_comparison(report, out)
        self.assertEqual(verify_comparison(out, runs=(runs/"sharp", runs/"rounded")), report)
        with self.assertRaisesRegex(ValueError, "does not match"):
            verify_comparison(out, runs=(runs/"rounded", runs/"sharp"))
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--verify", str(out)]), 0)
        pageless = self.root/"pageless"
        copytree(out, pageless)
        (pageless/"comparison.html").unlink()  # as saved by 0.10, before the page existed
        write_manifest(pageless/"comparison.manifest.json", pageless, ("comparison.json", "effects.csv"))
        with self.assertRaisesRegex(ValueError, "incomplete comparison manifest"):
            verify_comparison(pageless)
        (out/"effects.csv").write_text("stale", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "effects.csv"):
            verify_comparison(out)

    def test_reject_damaged_and_unscoped_runs(self):
        other = self.save(load_case(ROOT/"cases/example_case.yaml"))
        with self.assertRaisesRegex(ValueError, "study"):
            compare_saved(self.before, other)
        (self.before/"ledger.csv").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ledger.csv"):
            compare_saved(self.before, other)
