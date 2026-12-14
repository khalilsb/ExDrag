import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from exdrag import evaluate, load_case, verify_results

# Examples ship in the project folder alongside the solver wheel.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from examples.atr42_matrix import CASES, Point, load_matrix, run, summarize
finally:
    sys.path.pop(0)


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.config = load_matrix()
        self.base = load_case(CASES/"atr42_600.yaml")

    def test_sea_level_and_limits(self):
        point = Point(altitude_ft=0, ktas=100, source="test")
        self.assertAlmostEqual(point.flow()["rho"], 1.225, places=6)
        for alt, speed in [(36090, 100), (-1, 100), (10000, 0)]:
            with self.assertRaises(ValueError):
                Point(altitude_ft=alt, ktas=speed, source="test")

    def test_cruise_and_open_effects(self):
        reference = evaluate(self.base)
        cases = list(summarize(self.config, self.base))
        self.assertEqual(len(cases), 9)
        self.assertEqual(evaluate(self.base), reference)
        for row, case, result in cases:
            self.assertEqual(result["unresolved"], reference["unresolved"])
            self.assertEqual(result["coverage"], "incomplete")
            if row["scenario"] == "nominal":
                self.assertEqual(row["change_counts"], 0)
                if row["phase"] == "cruise":
                    self.assertAlmostEqual(row["subtotal_counts"],
                                           reference["evaluated_subtotal"]["counts"], places=8)
            else:
                self.assertEqual(row["change_counts"] > 0, row["scenario"] == "high")
            for station in case.case.local_flow.values():
                self.assertEqual(station.q_edge_Pa, row["q_Pa"])
                if station.flat_plate:
                    self.assertEqual(station.flat_plate.Ue_m_s, case.case.V_inf_m_s)

    def test_invalid_inputs(self):
        with TemporaryDirectory() as d:
            p = Path(d)/"bad.yaml"
            s = (CASES/"atr42_matrix.yaml").read_text(encoding="utf-8")
            for bad in [s.replace("nominal:", "other:"), s+"version: '2'",
                        s.replace("ring_mm: 0.6","ring_mm: -0.6")]:
                p.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_matrix(p)
        self.config.scenarios["high"].ring_mm = 60
        with self.assertRaises(ValueError):
            list(summarize(self.config,self.base))

    def test_saved_cases(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            rows = run(folder)
            for r in rows:
                result = verify_results(folder/r["case_id"])
                self.assertEqual(result["input_sha256"],r["input_sha256"])
                self.assertAlmostEqual(r["subtotal_N"],r["q_Pa"]*54.5*r["subtotal_counts"]/1e4)
            self.assertEqual((folder/"index.html").read_text(encoding="utf-8").count("<tr>"),10)
