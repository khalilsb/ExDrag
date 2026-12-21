"""Charts in the reports: deterministic, escaped, unique ids, and faithful to the numbers they show."""
import re
import unittest
from pathlib import Path

from exdrag import evaluate, load_case
from exdrag.report import render
from exdrag.svg import bar_chart, histogram, line_chart, ticks, waterfall

CASES = Path(__file__).resolve().parents[1] / "cases"


class Charts(unittest.TestCase):
    def test_ticks_cover_the_range_with_round_steps(self):
        values, (lo, hi) = ticks(-0.13, 0.27)
        self.assertLessEqual(lo, -0.13)
        self.assertGreaterEqual(hi, 0.27)
        steps = {round(b - a, 12) for a, b in zip(values, values[1:])}
        self.assertEqual(len(steps), 1)
        self.assertEqual(ticks(0, 0)[1], (-1, 1))

    def test_bar_chart_is_byte_stable_and_escaped(self):
        rows = [("wing <upper>", (0.5, -0.25)), ("tail", (None, 0.125))]
        args = dict(title="A & B", description="d", unit="Counts", ids=("x", "y"),
                    series=[("Low", "#000"), ("High", "#111")])
        first, second = bar_chart(rows, **args), bar_chart(rows, **args)
        self.assertEqual(first, second)
        self.assertIn("wing &lt;upper&gt;", first)
        self.assertIn("A &amp; B", first)
        self.assertIn("—", first)  # a missing value is shown, not drawn as zero
        self.assertIn('aria-labelledby="x y"', first)

    def test_waterfall_ends_at_the_sum(self):
        out = waterfall([("a", 0.25), ("b", -0.125)], title="t", description="d", unit="u", ids=("w1", "w2"))
        self.assertIn("+0.1250", out)  # the total bar's label

    def test_lines_break_at_blank_points_and_histogram_counts_every_value(self):
        out = line_chart([("10,000 ft", [(0.3, 1.0), (0.4, None), (0.5, 1.2)])], title="t", description="d",
                         xlabel="Mach", ylabel="Counts", ids=("l1", "l2"))
        self.assertNotIn("<path", out)  # two runs of one point each: dots only
        self.assertEqual(out.count("<circle"), 2)
        values = [0.1*k for k in range(50)]
        out = histogram(values, title="t", description="d", xlabel="Counts", ids=("h1", "h2"), bins=5)
        heights = re.findall(r'<rect x="[^"]+" y="[^"]+" width="[^"]+" height="([^"]+)" fill="#257de0"', out)
        self.assertEqual(len(heights), 5)
        args = dict(title="t", description="d", xlabel="Counts", ids=("h1", "h2"))
        self.assertEqual(histogram([None], **args), "")  # nothing to draw
        same = histogram([1.0]*4, marks=(("P5", None), ("nominal", 1.0)), **args)
        self.assertIn("nominal", same)
        self.assertNotIn("P5", same)


class Report(unittest.TestCase):
    def test_run_report_shows_drag_by_zone_and_method_with_unique_ids(self):
        case = load_case(CASES / "regional_cruise.yaml")
        page = render(evaluate(case))
        self.assertEqual(page.count("<svg"), 2)
        ids = re.findall(r' id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("Evaluated drag by zone", page)
        self.assertIn("Unresolved", page)


if __name__ == "__main__":
    unittest.main()
