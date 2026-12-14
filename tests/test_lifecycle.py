"""Fault injections for traceability and coverage across design revisions."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import evaluate, load_case, verify_results, write_results
from exdrag.cli import main

CASES = Path(__file__).resolve().parents[1] / "cases"


class Lifecycle(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "review"
        self.case = load_case(CASES / "example_case.yaml")

    def test_changed_model_or_edited_result_cannot_replace_good_run(self):
        result = evaluate(self.case)
        write_results(self.case, result, self.folder)
        self.case.case.id = "revised"
        with self.assertRaisesRegex(ValueError, "Re-evaluate"):
            write_results(self.case, result, self.folder)
        self.case.case.id = "example_01"
        result["rows"][0]["counts"] = -123.0
        with self.assertRaisesRegex(ValueError, "Re-evaluate"):
            write_results(self.case, result, self.folder)
        self.assertEqual(verify_results(self.folder), evaluate(self.case))

    def test_archive_and_replay(self):
        result = evaluate(self.case)
        write_results(self.case, result, self.folder, archive=True)
        with self.assertRaises(FileExistsError):
            write_results(self.case, result, self.folder, archive=True)
        replay = evaluate(load_case(self.folder / "case.snapshot.json"))
        self.assertEqual(replay, verify_results(self.folder))
        self.assertEqual(result["catalog_version"],
                         json.loads((self.folder / "catalog.json").read_bytes())["version"])
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--verify", str(self.folder)]), 0)

    def test_detect_changed_ledger(self):
        write_results(self.case, evaluate(self.case), self.folder)
        (self.folder / "ledger.csv").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ledger.csv"):
            verify_results(self.folder)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            main(["--verify", str(self.folder)])
        self.assertEqual(error.exception.code, 2)

    def test_strict_detects_removed_component_even_if_all_other_rows_resolve(self):
        m = load_case(CASES / "aircraft_inventory.yaml")
        m.components[0].features.pop()
        m.components.pop(3)
        data = evaluate(m)
        self.assertEqual(data["missing_effects"], ["door_L.seal_drag", "elevator_L.hinge_drag"])
        self.assertEqual(data["unresolved"], [])
        path = self.folder.parent / "omitted.json"
        path.write_text(m.model_dump_json(), encoding="utf-8")
        with redirect_stdout(StringIO()):
            self.assertEqual(main([str(path), "--strict", "-o", str(self.folder)]), 2)
        self.assertIn("door_L.seal_drag", (self.folder / "summary.html").read_text(encoding="utf-8"))

    def test_combined_and_comparison_coverage(self):
        m = load_case(CASES / "aircraft_inventory.yaml")
        m.components[0].features[0].action = "comparison"
        self.assertEqual(evaluate(m)["missing_effects"], ["door_L.aft_edge_drag"])
        m.components[0].features[1].covers = ["aft_edge_drag"]
        r = evaluate(m)
        self.assertEqual(r["missing_effects"], [])
        self.assertEqual(r["coverage"], "incomplete")

    def test_tn695_delta99_conversion_and_unsupported_thickness(self):
        station = self.case.case.local_flow["station_01"]
        original = evaluate(self.case)["rows"][0]["force_N"]
        station.thickness_definition = "delta99"
        self.assertAlmostEqual(evaluate(self.case)["rows"][0]["force_N"], original * .99**2)
        station.thickness_definition = "displacement_thickness"
        self.assertIsNone(evaluate(self.case)["evaluated_subtotal"])
