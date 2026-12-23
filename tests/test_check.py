"""The check command: every error named by feature, nothing written, and a code strict mode never uses."""
import copy
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

from exdrag import Case, cli
from exdrag.check import check_case
from exdrag.io import load_data
from exdrag.studies import cli as study_cli, inventory
from exdrag.studies.check import check_plan
from exdrag.studies.plan import Inventory

ROOT = Path(__file__).resolve().parents[1]
CASE = load_data(ROOT / "cases/aircraft_inventory.yaml")
PLAN = load_data(ROOT / "cases/atr42_inventory.yaml")


class Check(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def file(self, data, name="input.yaml"):
        path = self.dir / name
        path.write_text(data if isinstance(data, str) else yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return path

    def run_cli(self, main, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main([str(a) for a in args])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_valid_case_lists_open_rows_and_writes_nothing(self):
        path = self.file(CASE)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.dir)          # a run without -o would write results/ here
        code, out, _ = self.run_cli(cli.main, ["--check", path])
        self.assertEqual(code, 0)
        self.assertIn("Open - door_L.seal", out)
        self.assertEqual(list(self.dir.iterdir()), [path])

    def test_every_field_error_is_named_by_feature(self):
        data = copy.deepcopy(CASE)
        data["components"][0]["features"][0]["geometry"]["length_m"] = -1
        data["components"][1]["features"][0]["geometry"]["type"] = "nope"
        del data["components"][2]["features"][0]["effect"]
        errors, _, _ = check_case(self.file(data))
        self.assertEqual([e.split(": ")[0] for e in errors],
                         ["door_L.aft_edge", "window_group.bezel", "access_01.aft_edge"])
        self.assertIn("geometry.length_m: Input should be greater than 0, got -1", errors[0])
        self.assertIn("effect: Field required", errors[2])

    def test_every_case_rule_is_listed(self):
        data = copy.deepcopy(CASE)
        data["components"][0]["features"][0]["station"] = "nowhere"
        data["components"][2]["features"][0]["owner"] = "vendor"
        data["case"]["q_inf_Pa"] = 9999.0
        errors, _, _ = check_case(self.file(data))
        for part in ("case.q_inf_Pa", "door_L.aft_edge references unknown station", "access_01.aft_edge must be owned"):
            self.assertTrue(any(part in e for e in errors), (part, errors))
        code, out, _ = self.run_cli(cli.main, ["--check", self.file(data)])
        self.assertEqual(code, 1)          # never the strict or usage code 2
        self.assertIn(f"{len(errors)} errors", out)

    def test_a_plain_run_gives_the_same_lines(self):
        data = copy.deepcopy(CASE)
        data["components"][0]["features"][0]["geometry"]["length_m"] = -1
        code, _, err = self.run_cli(cli.main, [self.file(data), "-o", self.dir / "out"])
        self.assertEqual(code, 2)
        self.assertIn("door_L.aft_edge: geometry.length_m", err)
        self.assertFalse((self.dir / "out").exists())

    def test_unreadable_files_give_one_line(self):
        for name, text, part in (("syntax", "a: [1,\nb: 2\n", "Line 3"), ("twice", "a: 1\na: 2\n", "duplicate key")):
            errors, _, _ = check_case(self.file(text, f"{name}.yaml"))
            self.assertEqual(len(errors), 1)
            self.assertIn(part, errors[0])
        self.assertEqual(len(check_case(self.dir / "absent.yaml")[0]), 1)

    def test_check_refuses_output_options(self):
        for extra in (["-o", self.dir / "x"], ["--strict"]):
            self.assertEqual(self.run_cli(cli.main, ["--check", self.file(CASE), *extra])[0], 2)

    def test_owner_defaults_on_an_add_row_only(self):
        data = copy.deepcopy(CASE)
        del data["components"][0]["features"][0]["owner"]
        self.assertEqual(Case.model_validate(data), Case.model_validate(CASE))
        del data["components"][0]["features"][1]["owner"]
        errors, _, _ = check_case(self.file(data))
        self.assertEqual(errors, ["door_L.seal: State the owner of a row with action unresolved"])

    def test_plan_errors_from_building_are_all_listed(self):
        data = copy.deepcopy(PLAN)
        first, second = list(data["tolerances"])[:2]
        data["tolerances"][first]["nominal"] = data["tolerances"][first]["high"]
        data["tolerances"][second]["effects"] = ["nothing.here"]
        errors, _, _ = check_plan(self.file(data))
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("Check dimension and nominal value", errors[0])
        self.assertIn("nothing.here", errors[1])

    def test_a_run_still_reports_only_the_first_build_error(self):
        """Study tables record this message, so only check lists them all."""
        data = copy.deepcopy(PLAN)
        first, second = list(data["tolerances"])[:2]
        data["tolerances"][first]["nominal"] = data["tolerances"][first]["high"]
        data["tolerances"][second]["effects"] = ["nothing.here"]
        with self.assertRaises(ValueError) as caught:
            Inventory.model_validate(data).build("cruise", "nominal")
        self.assertNotIn("\n", str(caught.exception))
        self.assertEqual(len(caught.exception.lines), 2)

    def test_plan_field_errors_name_the_assembly_row(self):
        data = copy.deepcopy(PLAN)
        name, assembly = next(iter(data["assemblies"].items()))
        assembly["features"][0]["count"] = 0
        errors, _, _ = check_plan(self.file(data))
        code, _, err = self.run_cli(study_cli.main, ["inventory", self.file(data), "-o", self.dir / "run"])
        self.assertEqual(code, 2)
        self.assertIn(errors[0], err)
        self.assertTrue(errors[0].startswith(f"{name}.{assembly['features'][0]['id']}: count:"), errors)

    def test_plan_without_tolerances_checks_and_runs(self):
        data = copy.deepcopy(PLAN)
        del data["tolerances"], data["scenarios"]
        path = self.file(data)
        code, out, _ = self.run_cli(study_cli.main, ["check", path])
        self.assertEqual(code, 0, out)
        rows = inventory.run(self.dir / "run", path)
        self.assertEqual({r["scenario"] for r in rows}, {"nominal"})
        self.assertEqual(inventory.verify(self.dir / "run"), len(rows))
        self.assertEqual(Inventory.model_validate(data).tolerances, {})
        code, _, err = self.run_cli(study_cli.main, ["sensitivity", path, "-o", self.dir / "rank"])
        self.assertEqual(code, 2)
        self.assertIn("at least one priced tolerance", err)
        self.assertFalse((self.dir / "rank").exists())


if __name__ == "__main__":
    unittest.main()
