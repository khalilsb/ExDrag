from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

from exdrag import load_case

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("atr42",ROOT/"examples/atr42.py")
demo = module_from_spec(spec)
spec.loader.exec_module(demo)


class Atr42Comparison(unittest.TestCase):
    def test_isa_and_change(self):
        case = load_case(ROOT/"cases/atr42_600.yaml")
        ref = demo.cruise()
        self.assertAlmostEqual(ref["q"],case.case.q_inf_Pa)
        self.assertAlmostEqual(ref["mach"],.478126,places=6)
        for station in case.case.local_flow.values():
            if station.flat_plate:
                self.assertAlmostEqual(station.flat_plate.rho_kg_m3,ref["rho"])
                self.assertAlmostEqual(station.flat_plate.mu_Pa_s,ref["mu"],places=12)
        for code, ratio in [("d",.275), ("e",.10)]:
            v = demo.joint_variant(case,code)
            result = list(demo.compare(case,v))
            self.assertEqual(len(result),10)
            self.assertEqual(sum(r["delta_counts"] is None for r in result),5)
            changed = [r for r in result if r["delta_counts"]]
            self.assertEqual(len(changed),3)
            for row in changed:
                self.assertAlmostEqual(row["after_counts"]/row["before_counts"],ratio)
            self.assertEqual(case.features[0].geometry.sketch,"c")

    def test_reject_mismatches(self):
        a = load_case(ROOT/"cases/atr42_600.yaml")
        for edit in ("remove","q","area","owner","profile"):
            b = demo.joint_variant(a,"e")
            if edit=="remove":
                b.features.pop()
            elif edit=="q":
                b.case.q_inf_Pa += 50
            elif edit=="area":
                b.baseline.S_ref_m2 += 1
            elif edit=="owner":
                b.components[-1].features[-1].owner="external"
            else:
                b.features[0].geometry.matched_profile=False
            with self.assertRaises(ValueError):
                list(demo.compare(a,b))
