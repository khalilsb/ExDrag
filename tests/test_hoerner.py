import csv
from collections import Counter
from pathlib import Path
import unittest

from exdrag import Case, evaluate, load_case
from exdrag.empirical import catalog, groove_reference, hoerner_points, hoerner_rows

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "cases/atr42_600.yaml"


class SourceChecks(unittest.TestCase):
    def test_source_and_export(self):
        rows = list(hoerner_rows())
        self.assertEqual(Counter(r["reading"] for r in rows),
                         dict(label=56, marker=63, trace=23, equation_bound=2))
        self.assertEqual(len(set(r["figure"] for r in rows)), 17)
        for r in rows:
            self.assertEqual(r["pdf_page"], int(r["page"].split("-")[1])+79)
            self.assertTrue(r["source_url"].endswith(f'#page={r["pdf_page"]}'))
            self.assertTrue(r["conditions"] and r["basis"])
        file = ROOT/"sample_outputs/hoerner/Hoerner_Data.csv"
        with file.open(encoding="utf-8-sig", newline="") as f:
            expected = list(csv.DictReader(f))
        self.assertEqual(expected,[{k:"" if v is None else str(v) for k,v in row.items()} for row in rows])

    def test_calibration(self):
        self.assertEqual(hoerner_points("flat_rivet")[0], (-.038,.0043))
        self.assertEqual(hoerner_points("groove_width_trace")[3], (.25,.0063))
        self.assertEqual(len([v for u,v in hoerner_points("groove_width_marker") if u==1]),3)
        for name in ("groove_depth_trace", "groove_width_trace"):
            x = [u for u,v in hoerner_points(name)]
            self.assertEqual(sorted(set(x)),x)

    def test_equation_vs_plotted_plateau(self):
        # Hoerner V eq 9 with each independent asymptote gives the outer-q scale.
        for trace, c in [("groove_width_trace",.014),("groove_depth_trace",.29)]:
            self.assertAlmostEqual(hoerner_points(trace)[-1][1]/(.75*.06**(1/3)*c),1,delta=.05)

    def test_bases_and_rejection(self):
        args = dict(width_m=.001,depth_m=.00025,span_m=.4,delta_m=.001/.06,x_m=1,
                    q_edge_Pa=5000,attached_turbulent=True,transverse_flush_blind_rectangular=True)
        self.assertAlmostEqual(groove_reference(figure=20,**args)["force_N"],.0126)
        for key,bad in [("delta_m",.02),("x_m",2),("depth_m",.004),("attached_turbulent",False),
                        ("transverse_flush_blind_rectangular",False),("span_m",.008)]:
            with self.assertRaises(ValueError):
                groove_reference(figure=20,**{**args,key:bad})
        with self.assertRaises(ValueError):
            groove_reference(figure=21,**args)
        args.update(width_m=.008,depth_m=.001)
        self.assertAlmostEqual(groove_reference(figure=21,**args)["force_N"],.168)

    def test_sheet_loading(self):
        m = load_case(CASE)
        m.case.local_flow["barrel"].drag_projection = .8
        printed = dict(hoerner_points("joints"))
        for code, factor in zip("cdeg",[.40,.11,.04,.41]):
            self.assertEqual(printed[code],factor)
            self.assertEqual(catalog()["models"]["hoerner_10"+code]["cd"],factor)
            m.features[0].geometry.sketch = code
            row = evaluate(m)["rows"][0]
            expected = 6284.26786062*.75*(.0008/.045)**(1/3)*.0008*5*4*factor*.8
            self.assertAlmostEqual(row["force_N"],expected)

    def test_joint_guards_and_legacy(self):
        raw = load_case(CASE).model_dump()
        f = raw["features"][0]
        for k,v in [("signed_height_m",-.001),("edge_to_flow_deg",60),
                    ("signed_height_m",.05),("matched_profile",False)]:
            m = Case.model_validate(raw)
            setattr(m.features[0].geometry,k,v)
            self.assertIsNone(evaluate(m)["rows"][0]["force_N"])
        f["geometry"].pop("matched_profile")
        f["geometry"].pop("sketch")
        f["geometry"].update(type="forward_joint",shape="fig10g")
        self.assertEqual(evaluate(raw)["rows"][0]["coefficient"],.4)

    def test_aircraft(self):
        m = load_case(CASE)
        ref = evaluate(m)
        self.assertEqual(len(ref["unresolved"]),4)
        self.assertEqual(ref["missing_effects"],[])
        self.assertAlmostEqual(ref["evaluated_subtotal"]["counts"],.505392,places=6)
        self.assertAlmostEqual(ref["q_inf_Pa"]*ref["S_ref_m2"]*.0001,34.24926,places=5)
        self.assertEqual(ref["coverage"],"incomplete")
