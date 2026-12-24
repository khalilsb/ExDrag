"""The exdrag-study command line and the compatibility of the example runners."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag.studies.cli import main

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "cases" / "atr42_inventory.yaml"
FLOW = ROOT / "cases" / "atr42_flow.yaml"
SPEC = ROOT / "cases" / "atr42_uncertainty.yaml"
MEASUREMENTS = ROOT / "cases" / "atr42_wing_measurements.yaml"
GRID = ROOT / "cases" / "atr42_increments.yaml"


def call(*argv):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main([str(a) for a in argv])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class StudyCommandLine(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_inventory_run_verify_and_tamper(self):
        out = self.root / "inventory"
        code, text, _ = call("inventory", INPUT, "-o", out)
        self.assertEqual((code, text.strip()), (0, f"Saved 9 inventory cases in {out}"))
        code, text, _ = call("inventory", "--verify", out)
        self.assertEqual((code, text.strip()), (0, f"Verified 9 inventory cases in {out}"))
        matrix = out / "matrix.csv"
        matrix.write_bytes(matrix.read_bytes() + b"\n")
        code, _, err = call("inventory", "--verify", out)
        self.assertEqual(code, 2)
        self.assertIn("Study checksum mismatch for matrix.csv", err)

    def test_rejected_arguments(self):
        out = self.root / "unused"
        for argv, message in (
            (("inventory", INPUT, "--verify", out), "Use --verify by itself"),
            (("inventory", "-o", out), "Supply the input files"),
            (("inventory", INPUT), "Supply the input files"),
            (("flow", INPUT, "-o", out), "Supply the input files"),
            (("uncertainty", INPUT, "-o", out), "Supply the input files"),
            (("uncertainty", "--verify", self.root), "uncertainty.manifest.json"),
            (("uncertainty", "--verify", self.root, "--measurements", MEASUREMENTS), "Use --verify by itself"),
            (("as-built", INPUT, "-o", out), "Supply the input files"),
            (("increments", INPUT, "-o", out), "Supply the input files"),
            (("increments", "--verify", self.root), "increments.manifest.json"),
            (("as-built", MEASUREMENTS, "--verify", out), "Use --verify by itself"),
            (("inventory", self.root / "absent.yaml", "-o", out), "absent.yaml"),
            (("sensitivity", "--verify", self.root), "sensitivity.manifest.json"),
        ):
            with self.subTest(argv=argv[:2]):
                code, text, err = call(*argv)
                self.assertEqual((code, text), (2, ""))
                self.assertIn(message, err)
        self.assertFalse(out.exists())
        code, _, err = call()
        self.assertEqual(code, 2)
        self.assertIn("{check,template,import,inventory,sensitivity,flow,uncertainty,as-built,increments}", err)

    def test_as_built_run_and_verify(self):
        out = self.root / "as_built"
        code, text, _ = call("as-built", INPUT, MEASUREMENTS, "-o", out)
        self.assertEqual((code, text.strip()), (0, f"Saved 3 measured records, 1 checked against limits only, and 3 phases in {out}"))
        code, text, _ = call("as-built", "--verify", out)
        self.assertEqual((code, text.strip()), (0, "Verified 6 drawing and as-built cases"))

    def test_increments_run_and_verify(self):
        out = self.root / "increments"
        code, text, _ = call("increments", INPUT, GRID, "-o", out)
        self.assertEqual((code, text.strip()), (0, f"Saved 126 grid points in {out}"))
        code, text, _ = call("increments", "--verify", out)
        self.assertEqual((code, text.strip()), (0, "Verified 126 grid points"))

    def test_flow_refuses_existing_destination(self):
        code, _, err = call("flow", INPUT, FLOW, "-o", self.root)
        self.assertEqual(code, 2)
        self.assertIn("exists", err)

    def test_example_runners_keep_their_names(self):
        from examples import (atr42, atr42_as_built, atr42_as_built_uncertainty, atr42_flow, atr42_increments,
                              atr42_inventory, atr42_sensitivity, atr42_uncertainty)
        from exdrag.studies import as_built, common, flow, increments, inventory, sensitivity, uncertainty
        self.assertIs(atr42.compare, common.compare)
        self.assertIs(atr42_inventory.write_csv, common.write_csv)
        for name in ("summarize", "publish", "render", "verified_batch", "STUDY_FILES"):
            self.assertIs(getattr(atr42_inventory, name), getattr(inventory, name))
        self.assertIs(atr42_inventory.verify_study, inventory.verify)
        self.assertIs(atr42_sensitivity.verify, sensitivity.verify)
        self.assertIs(atr42_flow.verify, flow.verify)
        self.assertEqual(atr42_flow.FLOW, FLOW)
        self.assertIs(atr42_uncertainty.verify, uncertainty.verify)
        self.assertEqual(atr42_uncertainty.SPEC, SPEC)
        self.assertIs(atr42_as_built.verify, as_built.verify)
        self.assertEqual(atr42_as_built.MEASUREMENTS, MEASUREMENTS)
        self.assertIs(atr42_as_built_uncertainty.verify, uncertainty.verify)
        self.assertEqual(atr42_as_built_uncertainty.SPEC, ROOT / "cases" / "atr42_as_built_uncertainty.yaml")
        self.assertIs(atr42_increments.verify, increments.verify)
        self.assertEqual(atr42_increments.GRID, GRID)
        self.assertEqual(atr42_inventory.INPUT, INPUT)


if __name__ == "__main__":
    unittest.main()
