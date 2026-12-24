"""Charts in the reports: deterministic, escaped, unique ids, and faithful to the numbers they show."""
import re
import unittest
from pathlib import Path

from exdrag import evaluate, load_case
from exdrag.report import BARS, PRINTED_OPEN, render
from exdrag.studies.uncertainty import _variance_shares
from exdrag.svg import bar_chart, histogram, line_chart, stacked_chart, ticks, waterfall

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

    def test_stacked_parts_end_at_their_sums_and_the_net_is_labelled(self):
        args = dict(title="t", description="d", unit="Counts", ids=("s1", "s2"),
                    series=[("Supplied", "#111"), ("Screening", "#222")])
        rows = [("a <b>", (0.25, 0.5)), ("mixed", (-0.125, 0.5)), ("falls", (None, -0.25)), ("none", (None, None))]
        out = stacked_chart(rows, **args)
        self.assertEqual(out, stacked_chart(rows, **args))
        self.assertIn("a &lt;b&gt;", out)
        for label in (">0.7500<", ">net 0.3750<", ">-0.2500<", ">—<"):
            self.assertIn(label, out)
        bars = re.findall(r'<rect x="([^"]+)" y="75" width="([^"]+)" height="16" fill="#(111|222)"', out)
        self.assertEqual([color for _, _, color in bars], ["111", "222"])
        (x1, w1, _), (x2, w2, _) = bars
        self.assertAlmostEqual(float(x1) + float(w1), float(x2), delta=.02)  # the second part starts at the first's end
        self.assertAlmostEqual(float(w2), 2*float(w1), delta=.03)

    def test_variance_shares_are_of_all_together_with_the_interaction_last(self):
        def row(level, name, variance):
            return dict(phase="cruise", level=level, set=name, variance_counts2=variance)

        summary = [row("kind", "model", 1.0), row("source", "small", 1.0), row("source", "large", 3.0),
                   row("all", "all", 4.0), row("source", "interaction", -0.2)]
        out = _variance_shares(summary, ["cruise"])
        labels = re.findall(r'>(large|small|interaction|model)<', out)
        self.assertEqual(labels, ["large", "small", "interaction"])
        for share in ("75.0%", "25.0%", "-5.0%"):
            self.assertIn(share, out)
        self.assertEqual(_variance_shares([row("source", "a", 0.0), row("all", "all", 0.0)], ["cruise"]), "")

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

    def test_run_report_splits_supplied_from_screening_and_lists_open_items(self):
        result = evaluate(load_case(CASES / "aircraft_inventory.yaml"))
        page = render(result)
        for basis, name in (("supplied", "Supplied"), ("screening", "Screening")):
            total = result[basis]
            count = sum(r["action"] == "add" and r["status"] == basis for r in result["rows"])
            cell = "—" if total is None else f'{total["counts"]:,.5f}'
            self.assertIn(f'<tr><td>{name}</td><td class="r">{count}</td><td class="r">{cell}</td>', page)
        items = len(result["unresolved"]) + len(result["missing_effects"])
        self.assertGreater(items, 0)
        self.assertIn(f"Open items ({items})", page)
        # An open item is listed once, not again among the excluded rows.
        for key in result["unresolved"]:
            self.assertEqual(page.count(f"<td>{key}</td>"), 1)

    def test_printed_report_bounds_its_open_items_and_bars(self):
        result = evaluate(load_case(CASES / "aircraft_inventory.yaml"))
        priced = next(r for r in result["rows"] if r["action"] == "add" and r["counts"] is not None)
        result["rows"] += [dict(priced, id=f"z{n}", zone=f"zone {n:02d}") for n in range(15)]
        result["missing_effects"] = [f"missing.{n}" for n in range(14)]
        items = len(result["unresolved"]) + 14
        page = render(result)
        self.assertEqual(page.count('<tr class="more">'), items - PRINTED_OPEN)
        self.assertIn(f"{items - PRINTED_OPEN} more open items: see ledger.csv.", page)
        self.assertIn(f"missing.{PRINTED_OPEN - 1} and {14 - PRINTED_OPEN} more under open items</aside>", page)
        self.assertIn("<td>missing.13</td>", page)
        zones = page[page.index("Evaluated drag by zone"):page.index("Evaluated drag by method")]
        self.assertIn(" others</text>", zones)
        self.assertEqual(len(set(re.findall(r">(zone \d\d|\d+ others)<", zones))),
                         len(re.findall(r">(zone \d\d|\d+ others)<", zones)))
        self.assertLessEqual(len(re.findall(r'text-anchor="end" fill="#191919"', zones)), BARS)


if __name__ == "__main__":
    unittest.main()
