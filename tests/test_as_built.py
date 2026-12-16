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


def measurements(records, instruments=None):
    """Every named instrument without a bias unless instruments states it."""
    stated = {r["instrument"]: dict(description="t") for r in records.values()} | (instruments or {})
    return Measurements.model_validate(dict(version="2", id="test", article="t", date="t", applicability="Test only",
                                            instruments=stated, records=records))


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
                    instrument="t_" + tolerance.dimension.rsplit("_", 1)[1])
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
        # With no stated bias the guard band is empty: the decision is the flag itself.
        self.assertEqual([r["conformance"] for r in result["readings"]],
                         ["nonconforming", "conforming", "conforming", "nonconforming"])
        self.assertEqual(result["summary"][0]["readings_indeterminate"], 0)
        self.assertEqual(result["summary"][0]["readings_nonconforming"], 2)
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


def biased(form, value, limit=0.0):
    return {"t": dict(description="t", calibration="t", bias=dict(form=form, value=value, limit=limit))}


class Instruments(unittest.TestCase):
    """A stated bias corrects every reading taken with the instrument, exactly as if the readings were corrected."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def test_a_known_bias_equals_corrected_readings(self):
        raw = [0.52, 0.58, 0.61]
        for form, value, corrected in (("offset", 0.03, [h - 0.03 for h in raw]),
                                       ("factor", 1.04, [h / 1.04 for h in raw])):
            with self.subTest(form=form):
                biased_result, biased_cases = _results(self.plan, measurements(dict(c=record(raw)), biased(form, value)))
                plain_result, plain_cases = _results(self.plan, measurements(dict(c=record(corrected))))
                for x, y in zip(biased_cases, plain_cases):
                    for key, row in ledger(x[1]).items():
                        self.assertAlmostEqual(row["force_N"] or 0, ledger(y[1])[key]["force_N"] or 0, places=12)
                self.assertEqual([r["raw_value"] for r in biased_result["readings"]], raw)
                for r, c in zip(biased_result["readings"], corrected):
                    self.assertAlmostEqual(r["value"], c, places=15)
                built = next(f for f in biased_cases[1][0].features if f.effect == "access_L.laps")
                self.assertIn(f"corrected for t {form} bias", built.evidence)
                self.assertEqual(biased_result["records"][0]["bias_value"], value)

    def test_guard_band_decides_only_beyond_the_remaining_bias(self):
        """Limits 0.4 to 0.6 mm. A reading is conforming or nonconforming only if every true value it allows agrees."""
        readings = [0.5, 0.62, 0.7, 0.38, 0.3, 0.55]
        for form, value, limit, expected in (
                # 0.55 +- 0.05 ends on the limit, which counts as inside; 0.55 / 0.9 = 0.611 does not.
                ("offset", 0.0, 0.05, ["conforming", "indeterminate", "nonconforming", "indeterminate",
                                       "nonconforming", "conforming"]),
                ("factor", 1.0, 0.1, ["conforming", "indeterminate", "nonconforming", "indeterminate",
                                      "nonconforming", "indeterminate"])):
            with self.subTest(form=form):
                result, _ = _results(self.plan, measurements(dict(c=record(readings)), biased(form, value, limit)))
                self.assertEqual([r["conformance"] for r in result["readings"]], expected)
                self.assertEqual([r["within_limits"] for r in result["readings"]],
                                 [True, False, False, False, False, True])
                row = result["records"][0]
                self.assertEqual((row["outside_limits"], row["nonconforming"], row["indeterminate"]),
                                 (4, expected.count("nonconforming"), expected.count("indeterminate")))
                for r in result["readings"]:
                    self.assertLessEqual(r["true_low"], r["value"])
                    self.assertLessEqual(r["value"], r["true_high"])
        # A known bias shifts the band with the reading: 0.66 read high by 0.05 is 0.61, within 0.01 of 0.6.
        result, _ = _results(self.plan, measurements(dict(c=record([0.66])), biased("offset", 0.05, 0.02)))
        r = result["readings"][0]
        self.assertAlmostEqual(r["true_low"], 0.59, places=12)
        self.assertAlmostEqual(r["true_high"], 0.63, places=12)
        self.assertEqual(r["conformance"], "indeterminate")
        # A factor on a negative step reverses the ends; the band is still ordered: -0.2 / 0.9 to -0.2 / 1.1.
        (low, high), = measurements(dict(c=record([-0.2])), biased("factor", 1.0, 0.1)).records["c"].true_ranges()
        self.assertAlmostEqual(low, -0.2 / 0.9, places=12)
        self.assertAlmostEqual(high, -0.2 / 1.1, places=12)

    def test_texture_bias_scales_rms(self):
        patch = dict(effect="wing_L.finish", dimension="texture", reduction="mean", drawing_revision="DEMO-WING-A",
                     inspection_station="t", instrument="t", readings=[dict(rms_um=1.6, skewness=0.1)])
        m = measurements(dict(p=patch), biased("factor", 1.1))
        expected = equivalent_sand_grain(rms_m=1.6e-6 / 1.1, skewness=0.1) * 1e6
        self.assertAlmostEqual(m.records["p"].reduced(), expected, places=12)
        with self.assertRaisesRegex(ValueError, "texture bias must be a factor"):
            measurements(dict(p=patch), biased("offset", 0.1))

    def test_instruments_are_well_formed(self):
        bad = [
            (dict(c=record([0.5])), {"t": dict(description="t", bias=dict(form="offset", value=0, limit=0.1))},
             "calibration"),
            (dict(c=record([0.5])), biased("factor", 0.5, 0.5), "stay positive"),
            (dict(c=record([0.5])), biased("offset", 0.4, 0.2), "corrected for a t bias of 0.6"),
            (dict(c=record([0.5], instrument="absent")), {"absent": None}, ""),
            (dict(c=record([0.5]), h=dict(effect="wing_L.fasteners", dimension="height_mm", reduction="mean",
                                          readings=[1.0], drawing_revision="t", inspection_station="t",
                                          instrument="t"),
                  f=dict(effect="wing_L.finish", dimension="ks_um", reduction="mean", readings=[8.0],
                         drawing_revision="t", inspection_station="t", instrument="t")), None, "serves records in mm"),
        ]
        for records, instruments, message in bad:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                if instruments == {"absent": None}:
                    Measurements.model_validate(dict(version="2", id="x", article="t", date="t", applicability="t",
                                                     instruments={"t": dict(description="t")}, records=records))
                else:
                    measurements(records, instruments)


if __name__ == "__main__":
    unittest.main()
