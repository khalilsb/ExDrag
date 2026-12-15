"""As-built rebuild from measured readings: drawing and tolerance reproduction, pricing by reading, refusals, replay."""
from math import fsum, isclose
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import evaluate
from exdrag.roughness import equivalent_sand_grain
from exdrag.studies.as_built import Measurements, _results, load_measurements, run, verify
from exdrag.studies.plan import load_inventory

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "cases" / "atr42_inventory.yaml"
EXAMPLE = ROOT / "cases" / "atr42_wing_measurements.yaml"
COVER = dict(effect="access_L.laps", dimension="signed_height_mm", drawing_revision="DEMO-COVER-A",
             inspection_station="Six cover leading edges per wing", instrument="t")


def record(readings, reduction="mean", **changes):
    return {**COVER, "reduction": reduction, "readings": readings, **changes}


def measurements(records):
    return Measurements.model_validate(dict(version="1", id="test", article="t", date="t", applicability="Test only",
                                            records=records))


def ledger(result):
    return {r["effect"]: r for r in result["rows"]}


class AsBuilt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def test_readings_at_the_drawing_reproduce_the_drawing(self):
        result, cases = _results(self.plan, measurements(dict(c=record([0.5, 0.5, 0.5]))))
        for drawing, built in zip(cases[0::2], cases[1::2]):
            old, new = ledger(drawing[1]), ledger(built[1])
            self.assertEqual(old.keys(), new.keys())
            for key, row in old.items():
                self.assertEqual(row["force_N"], new[key]["force_N"], key)
        self.assertTrue(all(r["delta_counts"] == 0 for r in result["summary"]))
        self.assertTrue(all(r["residual_counts"] == 0 for r in result["aggregation"]))
        self.assertEqual({r["basis"] for r in result["effects"] if r["effect"] == "access_L.laps"}, {"measured"})

    def test_low_limit_readings_reproduce_the_low_scenario(self):
        records = {}
        for tolerance in self.plan.tolerances.values():
            for effect in tolerance.effects:
                records[effect.replace(".", "_").lower()] = dict(
                    effect=effect, dimension=tolerance.dimension, reduction="mean", readings=[tolerance.low],
                    drawing_revision=tolerance.drawing_revision, inspection_station=tolerance.inspection_station,
                    instrument="t")
        result, cases = _results(self.plan, measurements(records))
        for phase, (_, built) in zip(self.plan.points, cases[1::2]):
            low = ledger(evaluate(self.plan.build(phase, "low")))
            for key, row in ledger(built).items():
                self.assertEqual(row["force_N"], low[key]["force_N"], key)
        cruise = next(r for r in result["summary"] if r["phase"] == "cruise")
        self.assertEqual((round(cruise["delta_counts"], 6), cruise["changed_rows"]), (-0.181755, 11))

    def test_pricing_by_reading_is_the_mean_of_single_reading_rebuilds(self):
        readings = [0.42, 0.55, 0.61]
        result, _ = _results(self.plan, measurements(dict(c=record(readings))))
        single = [next(r for r in _results(self.plan, measurements(dict(c=record([h]))))[0]["aggregation"]
                       if r["phase"] == "cruise")["reduced_counts"] for h in readings]
        row = next(r for r in result["aggregation"] if r["phase"] == "cruise")
        self.assertAlmostEqual(row["mean_of_readings_counts"], fsum(single) / 3, places=15)
        self.assertGreater(row["residual_counts"], 0)   # Fig. 10c force is convex in height

    def test_a_comparison_row_on_the_same_key_is_left_alone(self):
        data = self.plan.model_dump()
        features = data["assemblies"]["access_panel"]["features"]
        alternate = dict(features[0], id="alternate", action="comparison",
                         geometry=dict(features[0]["geometry"], signed_height_m=0.0009,
                                                                length_m=3 * features[0]["geometry"]["length_m"]))
        features.insert(0, alternate)
        plan = type(self.plan).model_validate(data)
        statement = measurements(dict(c=record([0.42, 0.55, 0.61])))
        plain, _ = _results(self.plan, statement)
        with_alternate, cases = _results(plan, statement)
        self.assertEqual(with_alternate["aggregation"], plain["aggregation"])
        rows = [r for r in cases[1][1]["rows"] if r["effect"] == "access_L.laps"]
        self.assertEqual([(r["action"], r["force_N"] == rows[0]["force_N"]) for r in rows],
                         [("comparison", True), ("add", False)])

    def test_reductions(self):
        for reduction, expected in (("mean", 0.53), ("median", 0.5), ("largest_magnitude", 0.62)):
            m = measurements(dict(c=record([0.47, 0.5, 0.62], reduction)))
            with self.subTest(reduction=reduction):
                self.assertTrue(isclose(m.records["c"].reduced(), expected))
        self.assertEqual(measurements(dict(c=record([-0.4, -0.7], "largest_magnitude"))).records["c"].reduced(), -0.7)

    def test_texture_readings_use_flack_schultz(self):
        m = load_measurements(EXAMPLE)
        paint = m.records["paint"]
        for reading, value in zip(paint.readings, paint.values()):
            hand = 4.43 * reading.rms_um * (1 + reading.skewness) ** 1.37
            self.assertAlmostEqual(value, hand, places=12)
            self.assertAlmostEqual(value, equivalent_sand_grain(rms_m=reading.rms_um / 1e6,
                                                                skewness=reading.skewness) * 1e6, places=12)
        result, cases = _results(self.plan, m)
        built = next(f for f in cases[1][0].features if f.effect == "wing_L.finish")
        self.assertAlmostEqual(built.geometry.ks_m, fsum(paint.values()) / 6 / 1e6, places=18)
        self.assertIn("As built wing_l_m1 / paint", built.evidence)

    def test_limits_are_flagged_not_refused(self):
        result, _ = _results(self.plan, measurements(dict(c=record([0.35, 0.5, 0.6, 0.65]))))
        self.assertEqual([r["within_limits"] for r in result["readings"]], [False, True, True, False])
        self.assertEqual((result["records"][0]["outside_limits"], result["records"][0]["count"]), (2, 6))
        example, _ = _results(self.plan, load_measurements(EXAMPLE))
        heads = next(r for r in example["records"] if r["record"] == "heads")
        self.assertIsNone(heads["outside_limits"])

    def test_statements_are_checked_against_the_plan(self):
        cases = [
            (record([0.5], effect="wing_L.skin_joint"), "not a primary addition"),
            (record([0.5], effect="wing_L.nothing"), "not a primary addition"),
            (record([-0.5]), "opposite sign"),
            (record([8.0], dimension="ks_um"), "has no ks_m"),
            (record([0.5], drawing_revision="DEMO-COVER-B"), "plan limits access_L.laps at DEMO-COVER-A"),
            (record([0.5, 0.5, 0.5, 20.0]), "reading 4 of access_L.laps cannot be priced"),
            (record([30.0, 30.0]), "unresolved as built"),
        ]
        for statement, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, measurements(dict(c=statement)))

    def test_records_are_well_formed(self):
        texture = [dict(rms_um=1.0, skewness=0.1)]
        bad = [dict(c=record([])), dict(c=record([0.5, -0.5])), dict(c=record([0.0])),
               dict(c=record([0.5], reduction="max")), dict(c=record(texture)),
               dict(c=record([1.0], dimension="texture")),
               dict(c=record([dict(rms_um=1.0, skewness=-1.0)], dimension="texture", effect="wing_L.finish")),
               dict(c=record([0.5]), d=record([0.6])), dict(Covers=record([0.5]))]
        for records in bad:
            with self.subTest(records=records), self.assertRaises(ValueError):
                measurements(records)

    def test_saved_study_replays_and_detects_edits(self):
        with TemporaryDirectory() as d:
            out = Path(d) / "out"
            result = run(out, PLAN, EXAMPLE)
            self.assertEqual(verify(out), 6)
            self.assertEqual(len(result["records"]), 3)
            self.assertIn("Pricing by reading", (out / "index.html").read_text(encoding="utf-8"))
            for name in ("records.csv", "atr42_inventory.cruise.as_built/ledger.csv"):
                path = out / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.subTest(edited=name), self.assertRaisesRegex(ValueError, "mismatch|Unexpected"):
                    verify(out)
                path.write_bytes(original)
            self.assertEqual(verify(out), 6)


if __name__ == "__main__":
    unittest.main()
