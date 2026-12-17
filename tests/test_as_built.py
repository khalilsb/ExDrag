"""As-built rebuild from measured readings: drawing and tolerance reproduction, pricing by reading, refusals, replay."""
from math import fsum, isclose
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import evaluate
from exdrag.roughness import equivalent_sand_grain
import hashlib
import shutil

import yaml

from exdrag.studies.as_built import Measurements, _results, load_measurements, load_snapshot, run, verify
from exdrag.studies.plan import load_inventory

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "cases" / "atr42_inventory.yaml"
EXAMPLE = ROOT / "cases" / "atr42_wing_measurements.yaml"
EXPORTED = ROOT / "cases" / "atr42_wing_export.yaml"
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
            self.assertEqual(len(result["records"]), 4)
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


def repeatable(form, sd, coverage, bias=None):
    """Instrument t with a stated repeatability and, optionally, a bias from biased()."""
    instrument = dict(description="t", gauge_study="t", repeatability=dict(form=form, sd=sd, coverage_factor=coverage))
    return {"t": instrument | ({k: v for k, v in bias["t"].items() if k != "description"} if bias else {})}


class Repeatability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def decide(self, readings, instruments):
        result, _ = _results(self.plan, measurements(dict(c=record(readings)), instruments))
        return result

    def test_repeatability_widens_the_reading_before_the_bias_correction(self):
        # Limits 0.4 to 0.6 mm. With the bias alone 0.58 allows 0.56 to 0.60 and conforms; k s = 0.008 widens it to
        # 0.552 to 0.608, which straddles the limit.
        alone = self.decide([0.58], biased("offset", 0.0, 0.02))["readings"][0]
        both = self.decide([0.58], repeatable("absolute", 0.004, 2, biased("offset", 0.0, 0.02)))["readings"][0]
        self.assertEqual(alone["conformance"], "conforming")
        self.assertAlmostEqual(both["true_low"], 0.552, places=12)
        self.assertAlmostEqual(both["true_high"], 0.608, places=12)
        self.assertEqual(both["conformance"], "indeterminate")
        # Widening happens on the raw reading, then each end is corrected by each end of a factor bias.
        r = self.decide([0.5], repeatable("relative", 0.02, 2, biased("factor", 1.0, 0.1)))["readings"][0]
        self.assertAlmostEqual(r["true_low"], 0.5 * 0.96 / 1.1, places=12)
        self.assertAlmostEqual(r["true_high"], 0.5 * 1.04 / 0.9, places=12)

    def test_repeatability_alone_makes_a_guard_band(self):
        result = self.decide([0.5, 0.595, 0.62], repeatable("absolute", 0.005, 2))
        self.assertEqual([r["conformance"] for r in result["readings"]],
                         ["conforming", "indeterminate", "nonconforming"])
        row = result["records"][0]
        self.assertEqual((row["bias_limit"], row["repeatability_sd"], row["coverage_factor"]), (None, 0.005, 2))
        self.assertEqual((row["nonconforming"], row["indeterminate"]), (1, 1))

    def test_pricing_and_the_plain_classification_are_unchanged(self):
        plain = self.decide([0.48, 0.61], biased("offset", 0.0, 0.02))
        wide = self.decide([0.48, 0.61], repeatable("absolute", 0.01, 3, biased("offset", 0.0, 0.02)))
        for table in ("summary", "effects", "aggregation"):
            self.assertEqual([{k: v for k, v in r.items() if "indeterminate" not in k and "nonconforming" not in k}
                              for r in plain[table]],
                             [{k: v for k, v in r.items() if "indeterminate" not in k and "nonconforming" not in k}
                              for r in wide[table]], table)
        self.assertEqual([r["within_limits"] for r in plain["readings"]], [r["within_limits"] for r in wide["readings"]])

    def test_a_negative_step_keeps_an_ordered_band(self):
        m = measurements(dict(c=record([-0.2])), repeatable("relative", 0.05, 2, biased("factor", 1.0, 0.1)))
        (low, high), = m.records["c"].true_ranges()
        self.assertAlmostEqual(low, -0.2 * 1.1 / 0.9, places=12)
        self.assertAlmostEqual(high, -0.2 * 0.9 / 1.1, places=12)

    def test_texture_repeatability_is_relative_to_rms(self):
        patch = dict(effect="wing_L.finish", dimension="texture", reduction="mean", drawing_revision="DEMO-WING-A",
                     inspection_station="t", instrument="t", readings=[dict(rms_um=1.6, skewness=0.1)])
        m = measurements(dict(p=patch), repeatable("relative", 0.05, 2))
        ks = m.records["p"].values()[0]
        (low, high), = m.records["p"].true_ranges()
        self.assertAlmostEqual(low, ks * 0.9, places=12)
        self.assertAlmostEqual(high, ks * 1.1, places=12)
        with self.assertRaisesRegex(ValueError, "a texture repeatability must be relative to rms"):
            measurements(dict(p=patch), repeatable("absolute", 0.1, 2))

    def test_repeatability_is_well_formed(self):
        with self.assertRaisesRegex(ValueError, "needs the gauge study it comes from"):
            measurements(dict(c=record([0.5])), {"t": dict(description="t", repeatability=dict(
                form="absolute", sd=0.01, coverage_factor=2))})
        for change, message in ((dict(sd=0), "greater than 0"), (dict(coverage_factor=0), "greater than 0"),
                                (dict(form="relative", sd=5), "not a percentage"),
                                (dict(form="percent"), "'absolute' or 'relative'")):
            stated = repeatable("absolute", 0.01, 2)
            stated["t"]["repeatability"] |= change
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                measurements(dict(c=record([0.5])), stated)
        missing = repeatable("absolute", 0.01, 2)
        del missing["t"]["repeatability"]["coverage_factor"]
        with self.assertRaisesRegex(ValueError, "coverage_factor"):
            measurements(dict(c=record([0.5])), missing)


GAUGE = "id,point,value,unit,instrument\nA,1,0.52,mm,t\nB,1,0.55,mm,t\nA,2,0.48,mm,t\nZ,1,9.9,in,other\n"


def exported(folder, text, readings=None, export=None, records=None, name="survey.csv", instruments=None,
             **changes):
    """Write a CSV export and a measurement file that takes one cover record from it; return the file's path."""
    folder = Path(folder)
    data = text.encode("utf-8") if isinstance(text, str) else text
    (folder / name).write_bytes(data)
    stated = dict(file=name, sha256=hashlib.sha256(data).hexdigest()) | (export or {})
    file = dict(version="2", id="test", article="t", date="t", applicability="Test only",
                instruments=instruments or dict(t=dict(description="t")), exports=dict(survey=stated),
                records=records or dict(c=record(readings or dict(export="survey", ids=["A", "B"]), **changes)))
    path = folder / "measurements.yaml"
    path.write_text(yaml.safe_dump(file), encoding="utf-8")
    return path


class Exports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def test_the_exported_example_equals_the_listed_one(self):
        """Except that the export reads four flap-gap points twice or three times: their means are the listed
        readings, and their spread is the gap gauge's repeatability, which widens the gap readings' guard band."""
        listed, taken = load_measurements(EXAMPLE), load_measurements(EXPORTED)
        self.assertEqual({n: r.readings for n, r in listed.records.items()},
                         {n: r.readings for n, r in taken.records.items()})
        (a, cases_a), (b, cases_b) = _results(self.plan, listed), _results(self.plan, taken)
        self.assertEqual([evaluated for _, evaluated in cases_a], [evaluated for _, evaluated in cases_b])
        for table in ("summary", "effects", "aggregation"):
            self.assertEqual(a[table], b[table], table)
        band = ("repeats", "true_low", "true_high")
        self.assertEqual([r for r in a["readings"] if r["record"] != "flap_gap"],
                         [r for r in b["readings"] if r["record"] != "flap_gap"])
        self.assertEqual([{k: v for k, v in r.items() if k not in band} for r in a["readings"]],
                         [{k: v for k, v in r.items() if k not in band} for r in b["readings"]])
        self.assertEqual([r["repeats"] for r in b["readings"] if r["record"] == "flap_gap"], [1, 2, 2, 3, 2])
        provenance = ("export", "export_file", "export_sha256")
        repeat = ("readings_taken", "repeatability_form", "repeatability_sd", "coverage_factor",
                  "repeatability_basis", "computed_sd", "computed_df")
        self.assertEqual([{k: v for k, v in r.items() if k not in provenance} for r in a["records"][:3]],
                         [{k: v for k, v in r.items() if k not in provenance} for r in b["records"][:3]])
        self.assertEqual({k: v for k, v in a["records"][3].items() if k not in provenance + repeat},
                         {k: v for k, v in b["records"][3].items() if k not in provenance + repeat})
        self.assertEqual({k: b["records"][3][k] for k in repeat[:2] + repeat[3:5] + repeat[6:]},
                         dict(readings_taken=10, repeatability_form="absolute", coverage_factor=2,
                              repeatability_basis="computed", computed_df=5))
        self.assertEqual({r["export"] for r in a["records"]}, {None})
        self.assertEqual([r["export_file"] for r in b["records"]],
                         ["atr42_wing_gauges.csv", "atr42_wing_gauges.csv", "atr42_wing_texture.csv",
                          "atr42_wing_gauges.csv"])

    def test_rows_are_taken_in_file_order_and_others_ignored(self):
        with TemporaryDirectory() as folder:
            m = load_measurements(exported(folder, GAUGE, dict(export="survey", ids=["B", "A"])))
            self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])
            self.assertEqual(m.records["c"].source.ids, ["B", "A"])
            # A byte-order mark and Windows line endings are read alike; the hash covers the bytes as they are.
            m = load_measurements(exported(folder, b"\xef\xbb\xbf" + GAUGE.replace("\n", "\r\n").encode()))
            self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])

    def test_texture_export(self):
        text = "id,rms_um,skewness\nP,1.6,0.1\nP,2.2,-0.05\n"
        patch = dict(effect="wing_L.finish", dimension="texture", reduction="mean", drawing_revision="DEMO-WING-A",
                     inspection_station="t", instrument="t", readings=dict(export="survey", ids=["P"]))
        with TemporaryDirectory() as folder:
            m = load_measurements(exported(folder, text, records=dict(p=patch)))
            self.assertEqual([(t.rms_um, t.skewness) for t in m.records["p"].readings], [(1.6, 0.1), (2.2, -0.05)])
            with self.assertRaisesRegex(ValueError, "holds texture readings, not signed_height_mm"):
                load_measurements(exported(folder, text, dict(export="survey", ids=["P"])))

    def test_the_export_must_match_its_hash(self):
        with TemporaryDirectory() as folder:
            path = exported(folder, GAUGE, export=dict(sha256="0" * 64))
            with self.assertRaisesRegex(ValueError, "survey.csv has SHA-256 [0-9a-f]{64}, not the stated 0{64}"):
                load_measurements(path)
            with self.assertRaisesRegex(ValueError, "cannot read missing.csv"):
                load_measurements(exported(folder, GAUGE, export=dict(file="missing.csv")))

    def test_malformed_exports_are_refused(self):
        bad = [
            ("id,value\nA,1_000\n", {}, "line 2: value '1_000' is not a number"),
            ("id,value\nA,nan\n", {}, "value 'nan' is not a number"),
            ("id,value\nA,inf\n", {}, "value 'inf' is not a number"),
            ("id,value\nA,\n", {}, "value '' is not a number"),
            ("id,value\nA,0.5,1\n", {}, "line 2: 3 cells for 2 columns"),
            ("id,value,value\nA,0.5,0.6\n", {}, "a column is named twice"),
            ("id,reading\nA,0.5\n", {}, "needs an id column and either value or rms_um and skewness"),
            ("id,value,rms_um,skewness\nA,0.5,1,0\n", {}, "either value or rms_um and skewness"),
            ("id,value,unit\nA,0.5,in\n", {}, "unit 'in', but c is read in mm"),
            ("id,value,instrument\nA,0.5,other\n", {}, "instrument 'other', but c names t"),
            ("id,value\nA,0.5\n", {}, "c: survey.csv has no rows with id B"),
            ("id,value\nA,0.5\nB,0.6\n", dict(ids=["A", "A"]), "distinct"),
            ("id,value\nA,0.5\nB,0.6\n", dict(ids=["A", ""]), "at least 1 character"),
            ("id,value\nA,0.5\nB,0.6\n", dict(export="other"), "c: no export other"),
        ]
        with TemporaryDirectory() as folder:
            for text, change, message in bad:
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load_measurements(exported(folder, text, dict(export="survey", ids=["A", "B"]) | change))
            with self.assertRaisesRegex(ValueError, "pattern"):
                load_measurements(exported(folder, GAUGE, export=dict(file="../survey.csv")))
            with self.assertRaisesRegex(ValueError, "source is written on import"):
                load_measurements(exported(folder, GAUGE, source=dict(export="survey", ids=["A"])))
            with self.assertRaisesRegex(ValueError, "No record takes readings from export survey"):
                load_measurements(exported(folder, GAUGE, [0.5]))
            two = dict(c=record(dict(export="survey", ids=["A"])),
                       h=dict(effect="wing_L.fasteners", dimension="height_mm", reduction="mean", instrument="t",
                              drawing_revision="t", inspection_station="t", readings=dict(export="survey", ids=["A"])))
            with self.assertRaisesRegex(ValueError, "id A feeds both c and h"):
                load_measurements(exported(folder, GAUGE, records=two))

    def test_loose_shapes_end_as_value_errors(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "list.yaml").write_text("[1, 2]\n", encoding="utf-8")
            (folder / "exports.yaml").write_text(yaml.safe_dump(dict(exports=["survey.csv"], records={})),
                                                 encoding="utf-8")
            for name in ("list.yaml", "exports.yaml"):
                with self.subTest(name), self.assertRaises(ValueError):
                    load_measurements(folder / name)
            with self.assertRaisesRegex(ValueError, "c: dimension must be one of"):
                load_measurements(exported(folder, GAUGE, dimension="depth_mm"))
            with self.assertRaisesRegex(ValueError, "survey.csv is not UTF-8 text"):
                load_measurements(exported(folder, "id,value,unit\nA,0.5,\xb5m\n".encode("cp1252")))
            with self.assertRaisesRegex(ValueError, "pattern"):
                load_measurements(exported(folder, GAUGE, export=dict(file="C:survey.csv")))

    def test_mapped_headings_read_an_export_in_its_own_layout(self):
        # Foreign order, a decoy value column, a repeated heading and a blank trailing one, none of them mapped.
        text = ("Note,DEV,FEATURE,value,Note,UNIT,READING,\n"
                "x,0.02,A,9,y,mm,0.52,\nx,0.05,B,9,y,mm,0.55,\nx,-0.02,A,9,y,mm,0.48,\n")
        columns = dict(id="FEATURE", value="READING", unit="UNIT")
        with TemporaryDirectory() as folder:
            m = load_measurements(exported(folder, text, export=dict(columns=columns)))
            self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])
            self.assertEqual(m.exports["survey"].columns.value, "READING")
            # An unmapped unit column is not read, so its inches do not matter; mapped, they are refused by heading.
            inches = text.replace(",mm,", ",in,")
            m = load_measurements(exported(folder, inches, export=dict(columns=dict(id="FEATURE", value="READING"))))
            self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])
            with self.assertRaisesRegex(ValueError, "line 2: UNIT 'in', but c is read in mm"):
                load_measurements(exported(folder, inches, export=dict(columns=columns)))
            with self.assertRaisesRegex(ValueError, "line 2: READING 'n/a' is not a number"):
                load_measurements(exported(folder, text.replace(",0.52,", ",n/a,"), export=dict(columns=columns)))
            bad = [
                (dict(id="FEATURE", value="VALUE"), "the value heading 'VALUE' appears 0 times, not once"),
                (dict(id="FEATURE", value="Note"), "the value heading 'Note' appears 2 times, not once"),
                (dict(id="FEATURE", value="FEATURE"), "Two roles name one heading"),
                (dict(id="FEATURE", value="READING", depth="DEV"), "Extra inputs"),
                (dict(id="FEATURE", value="READING", rms_um="DEV", skewness="Note"), "a value, or an rms_um"),
                (dict(id="FEATURE", rms_um="READING"), "a value, or an rms_um"),
                (dict(value="READING"), "id"),
            ]
            for mapping, message in bad:
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load_measurements(exported(folder, text, export=dict(columns=mapping)))

    def test_a_stated_last_line_cuts_off_a_trailer(self):
        report = ("Survey report;wing\nOperator;x;y;z\n\nFEATURE;READING;UNIT\n"
                  "A;0,52;mm\nB;0,55;mm\nA;0,48;mm\n")
        cut = dict(delimiter="semicolon", decimal="comma", heading_line=4, last_line=7,
                   columns=dict(id="FEATURE", value="READING", unit="UNIT"))
        # The trailer is not parsed: a stray quote there cannot reach a row, nor an unlisted id.
        trailer = 'End of report\nSigned: "J. Doe\nZ;9,9;in\n'
        with TemporaryDirectory() as folder:
            for text in (report + trailer, (report + trailer).replace("\n", "\r\n")):
                m = load_measurements(exported(folder, text, export=cut))
                self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])
                self.assertEqual(m.exports["survey"].last_line, 7)
            # A blank line above the last line is skipped, as without one.
            spaced = report.replace("B;0,55", "\nB;0,55") + trailer
            self.assertEqual(load_measurements(exported(folder, spaced, export=cut | dict(last_line=8)))
                             .records["c"].readings, [0.52, 0.55, 0.48])
            # With the id in the second column: a short trailer line is ignored, a listed id below the cut is not.
            second = "Report\nUNIT;FEATURE;READING\nmm;A;0,52\nmm;B;0,55\n"
            moved = cut | dict(heading_line=2, last_line=4)
            self.assertEqual(load_measurements(exported(folder, second + "End\nmm;Z;1,0\n", export=moved))
                             .records["c"].readings, [0.52, 0.55])
            with self.assertRaisesRegex(ValueError, "line 6, below its last line 4, has the id A that c takes"):
                load_measurements(exported(folder, second + "End\nmm;A;1,0\n", export=moved))
            for text, changes, message in (
                    (report + trailer, dict(last_line=6),
                     "survey.csv line 7, below its last line 6, has the id A that c takes"),
                    (report + '"B";0,1;mm\n', {}, "line 8, below its last line 7, has the id B"),
                    (report, dict(last_line=20), "survey.csv ends at line 7, before its last line 20"),
                    (report + "End\x00\n", {}, "contains a NUL character"),
                    ((report + "Ende \xfc\n").encode("cp1252"), {}, "survey.csv is not UTF-8 text"),
                    (report + trailer, dict(last_line=4), "last_line 4 must be below heading_line 4")):
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load_measurements(exported(folder, text, export=cut | changes))

    def test_delimiters_decimal_commas_and_lines_above_the_headings(self):
        report = ("Survey report;wing\nOperator;x;y;z\n\nFEATURE;READING;UNIT\n"
                  "A;0,52;mm\nB;0,55;mm\nA;0,48;mm\n")
        report_export = dict(delimiter="semicolon", decimal="comma", heading_line=4,
                             columns=dict(id="FEATURE", value="READING", unit="UNIT"))
        with TemporaryDirectory() as folder:
            for text in (report, report.replace("\n", "\r\n")):
                m = load_measurements(exported(folder, text, export=report_export, name="REPORT.CSV"))
                self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])
            tabs = GAUGE.replace(",", "\t")
            m = load_measurements(exported(folder, tabs, export=dict(delimiter="tab"), name="survey.txt"))
            self.assertEqual(m.records["c"].readings, [0.52, 0.55, 0.48])
            # Errors count lines in the file, preamble included.
            with self.assertRaisesRegex(ValueError, "line 6: READING '0.55' is not a number with a decimal comma"):
                load_measurements(exported(folder, report.replace("0,55", "0.55"), export=report_export))
            with self.assertRaisesRegex(ValueError, "READING '1.234,5' is not a number with a decimal comma"):
                load_measurements(exported(folder, report.replace("0,55", "1.234,5"), export=report_export))
            # Only lines above the headings are skipped: a trailer below the data must still be a full row.
            with self.assertRaisesRegex(ValueError, "line 8: 1 cells for 3 columns"):
                load_measurements(exported(folder, report + "End of report\n", export=report_export))
            with self.assertRaisesRegex(ValueError, "survey.csv is not UTF-8 text"):
                load_measurements(exported(folder, ("Temp 20\xb0C\n" + report).encode("cp1252"),
                                           export=report_export | dict(heading_line=5)))
            with self.assertRaisesRegex(ValueError, "survey.csv ends before its heading line 9"):
                load_measurements(exported(folder, report, export=report_export | dict(heading_line=9)))
            with self.assertRaisesRegex(ValueError, "A decimal comma needs a semicolon or tab delimiter"):
                load_measurements(exported(folder, GAUGE, export=dict(decimal="comma")))
            with self.assertRaisesRegex(ValueError, "the id heading 'FEATURE' appears 0 times"):
                load_measurements(exported(folder, report, export=report_export | dict(heading_line=3)))
            with self.assertRaisesRegex(ValueError, "Input should be 'comma', 'semicolon' or 'tab'"):
                load_measurements(exported(folder, GAUGE, export=dict(delimiter="|")))
            with self.assertRaisesRegex(ValueError, "pattern"):
                load_measurements(exported(folder, GAUGE, export=dict(file="survey.xlsx")))

    def test_the_parser_cannot_hide_or_garble_rows(self):
        quoted = 'id,value,note\nA,0.52,"a remark, with a comma"\nB,0.55,""\nA,0.48,plain\n'
        bad = [
            # An unbalanced quote in an unread column would join the next lines into one cell and drop B = 0.9 and
            # A = 0.48.
            ('id,value,note\nA,0.52,"oops\nB,0.9,x\nA,0.48,y"\nB,0.55,\n',
             'line 2: a quoted cell runs on to line 4; an unbalanced quote would hide the rows after it'),
            ('id,value,note\nA,0.52,"one\ntwo"\nB,0.55,\n', "line 2: a quoted cell runs on to line 3"),
            ("id,value,note\nA,0.52," + "x" * 200_000 + "\nB,0.55,\n", "line 2: field larger than field limit"),
            (GAUGE.replace("0.52", "0.5\x002"), "contains a NUL character"),
        ]
        with TemporaryDirectory() as folder:
            self.assertEqual(load_measurements(exported(folder, quoted)).records["c"].readings, [0.52, 0.55, 0.48])
            for text, message in bad:
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load_measurements(exported(folder, text))
            report = "Report\nFEATURE;READING\nA;0,52\nB;0,55\n"
            with self.assertRaisesRegex(ValueError, "line 4: a quoted cell runs on to line 6"):
                load_measurements(exported(folder, report.replace("B;0,55\n", 'B;"0,55\n\nA;0,4"\n'), export=dict(
                    delimiter="semicolon", decimal="comma", heading_line=2,
                    columns=dict(id="FEATURE", value="READING"))))

    def test_stated_encodings(self):
        text = "Temp 20\u00b0C\nid,value,unit\nA,0.52,\u00b5m\nB,0.55,\u00b5m\nA,0.48,\u00b5m\n"
        patch = dict(effect="wing_L.finish", dimension="ks_um", reduction="mean", drawing_revision="DEMO-WING-A",
                     inspection_station="t", instrument="t", readings=dict(export="survey", ids=["A", "B"]))
        read = dict(records=dict(p=patch))
        with TemporaryDirectory() as folder:
            for encoding, data in (("utf-8", text.encode("utf-8")), ("windows-1252", text.encode("cp1252")),
                                   ("iso-8859-1", text.encode("latin-1")), ("utf-16", text.encode("utf-16")),
                                   ("utf-16", b"\xfe\xff" + text.encode("utf-16-be"))):
                with self.subTest(encoding=encoding, bom=data[:2]):
                    m = load_measurements(exported(folder, data, export=dict(encoding=encoding, heading_line=2), **read))
                    self.assertEqual(m.records["p"].readings, [0.52, 0.55, 0.48])
            refused = [
                (text.encode("cp1252"), "utf-8", "is not UTF-8 text"),
                (text.encode("utf-16-le"), "utf-16", "no UTF-16 byte-order mark"),
                (text.encode("utf-16"), "utf-8", "is not UTF-8 text"),
                (b"\x81" + text.encode("cp1252"), "windows-1252", "is not WINDOWS-1252 text"),
                # Every byte is defined in a single-byte encoding, so a UTF-16 file stated as one is stopped by its NULs.
                (text.encode("utf-16"), "iso-8859-1", "contains a NUL character"),
                (text.encode("utf-16"), "windows-1252", "contains a NUL character"),
            ]
            for data, encoding, message in refused:
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load_measurements(exported(folder, data, export=dict(encoding=encoding, heading_line=2), **read))
            # A UTF-8 file declared as Windows-1252 still gives the same numbers; its unit is garbled and refused.
            garbled = dict(encoding="windows-1252", heading_line=2)
            with self.assertRaisesRegex(ValueError, "line 3: unit '\u00c2\u00b5m', but p is read in um"):
                load_measurements(exported(folder, text.encode("utf-8"), export=garbled, **read))
            no_unit = text.replace(",\u00b5m", "").replace(",unit", "").encode("utf-8")
            m = load_measurements(exported(folder, no_unit, export=garbled, **read))
            self.assertEqual(m.records["p"].readings, [0.52, 0.55, 0.48])
            with self.assertRaisesRegex(ValueError, "'utf-8', 'utf-16', 'windows-1252' or 'iso-8859-1'"):
                load_measurements(exported(folder, text.encode("utf-8"), export=dict(encoding="ascii"), **read))

    def test_micro_sign_and_greek_mu_both_read_as_um(self):
        patch = dict(effect="wing_L.finish", dimension="texture", reduction="mean", drawing_revision="DEMO-WING-A",
                     inspection_station="t", instrument="t", readings=dict(export="survey", ids=["P"]))
        for unit in ("um", "\u00b5m", "\u03bcm"):
            with self.subTest(unit=unit), TemporaryDirectory() as folder:
                text = f"id,rms_um,skewness,unit\nP,1.6,0.1,{unit}\n"
                self.assertEqual(len(load_measurements(exported(folder, text, records=dict(p=patch))).records["p"]
                                     .readings), 1)

    def test_a_snapshot_reruns_only_from_listed_readings(self):
        with TemporaryDirectory() as folder:
            listed, taken = Path(folder) / "listed.json", Path(folder) / "taken.json"
            listed.write_text(load_measurements(EXAMPLE).model_dump_json(), encoding="utf-8")
            taken.write_text(load_measurements(EXPORTED).model_dump_json(), encoding="utf-8")
            self.assertEqual(load_measurements(listed), load_measurements(EXAMPLE))
            with self.assertRaisesRegex(ValueError, "covers: these readings were taken from an export"):
                load_measurements(taken)

    def test_a_saved_study_replays_without_the_export(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "in"
            source.mkdir()
            for name in ("atr42_wing_export.yaml", "atr42_wing_gauges.csv", "atr42_wing_texture.csv"):
                shutil.copyfile(ROOT / "cases" / name, source / name)
            out = Path(tmp) / "out"
            run(out, PLAN, source / "atr42_wing_export.yaml")
            shutil.rmtree(source)
            self.assertEqual(verify(out), 6)


REPEATS = "id,point,value\nA,1,0.50\nB,1,0.55\nA,1,0.52\nA,2,0.58\nA,1,0.54\nB,1,0.57\n"


class Repeats(unittest.TestCase):
    """Rows of an export with one id and one point are repeat readings of that point: their mean is one reading, and
    their spread within points, pooled over an instrument's records, is its repeatability."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def load(self, text=REPEATS, instrument=None, ids=("A", "B"), **changes):
        with TemporaryDirectory() as folder:
            return load_measurements(exported(folder, text, dict(export="survey", ids=list(ids)),
                                              instruments=dict(t=dict(description="t") | (instrument or {})),
                                              **changes))

    def test_repeats_of_a_point_give_one_reading_where_the_first_stands(self):
        r = self.load().records["c"]
        self.assertEqual(r.readings, [fsum([0.50, 0.52, 0.54]) / 3, fsum([0.55, 0.57]) / 2, 0.58])
        self.assertEqual(r.repeat_readings, [[0.50, 0.52, 0.54], [0.55, 0.57], [0.58]])
        self.assertEqual(r.repeats(), [3, 2, 1])
        # Without a point column, every row is its own reading, as before.
        plain = self.load(REPEATS.replace("point", "station")).records["c"]
        self.assertEqual((len(plain.readings), plain.repeat_readings), (6, None))
        # Mapped, the point role may have any heading; columns that leave it out leave every row its own reading.
        mapped = self.load(REPEATS.replace("point", "Pt"), export=dict(columns=dict(id="id", point="Pt", value="value")))
        self.assertEqual(mapped.records["c"].repeats(), [3, 2, 1])
        unmapped = self.load(export=dict(columns=dict(id="id", value="value"))).records["c"]
        self.assertEqual((len(unmapped.readings), unmapped.repeat_readings), (6, None))
        # A point column with no point read twice changes nothing.
        once = self.load("id,point,value\nA,1,0.50\nA,2,0.52\nB,1,0.55\n").records["c"]
        self.assertEqual((once.readings, once.repeat_readings), ([0.50, 0.52, 0.55], None))

    def test_the_pooled_sd_and_its_degrees_of_freedom(self):
        m = self.load(instrument=dict(computed_repeatability=dict(coverage_factor=2)))
        squares = fsum(d * d for d in (-0.02, 0.0, 0.02, -0.01, 0.01))
        sd, df = m.instruments["t"]._pooled
        self.assertEqual(df, 3)
        self.assertAlmostEqual(sd, (squares / 3) ** 0.5, places=15)
        result, _ = _results(self.plan, m)
        row = result["records"][0]
        self.assertEqual((row["readings"], row["readings_taken"], row["repeatability_basis"], row["computed_df"]),
                         (3, 6, "computed", 3))
        self.assertEqual((row["repeatability_form"], row["repeatability_sd"], row["coverage_factor"], row["gauge_study"]),
                         ("absolute", sd, 2, None))
        # The band is k sd about each reading, a point mean included: a point read three times is not narrowed.
        for reading in result["readings"]:
            self.assertAlmostEqual(reading["true_high"] - reading["value"], 2 * sd, places=15)
            self.assertAlmostEqual(reading["value"] - reading["true_low"], 2 * sd, places=15)
        self.assertEqual([r["repeats"] for r in result["readings"]], [3, 2, 1])
        # The as-built value is the mean of points, and the trace says so.
        self.assertEqual(row["as_built_value"], fsum(m.records["c"].readings) / 3)
        built = _results(self.plan, m)[1][1][0]
        lap = next(f for f in built.features if f.effect == "access_L.laps")
        self.assertIn("(mean of 3 points from 6 readings)", lap.evidence)

    def test_the_spread_is_pooled_over_every_record_of_an_instrument(self):
        doors = dict(effect="door_L.leading_edge", dimension="signed_height_mm", reduction="mean",
                     drawing_revision="t", inspection_station="t", instrument="t",
                     readings=dict(export="survey", ids=["D"]))
        text = REPEATS + "D,1,0.60\nD,1,0.66\n"
        both = self.load(text, records=dict(c=record(dict(export="survey", ids=["A", "B"])), d=doors))
        sd, df = both.instruments["t"]._pooled
        self.assertEqual(df, 4)
        self.assertAlmostEqual(sd, (fsum(d * d for d in (-0.02, 0.0, 0.02, -0.01, 0.01, -0.03, 0.03)) / 4) ** 0.5,
                               places=15)

    def test_a_stated_repeatability_governs_and_the_computed_one_is_reported(self):
        stated = dict(gauge_study="t", repeatability=dict(form="absolute", sd=0.004, coverage_factor=2))
        result, _ = _results(self.plan, self.load(instrument=stated))
        row = result["records"][0]
        self.assertEqual((row["repeatability_basis"], row["repeatability_sd"], row["computed_df"]), ("stated", 0.004, 3))
        self.assertAlmostEqual(result["readings"][2]["true_high"], 0.588, places=15)
        # Without either, the spread is reported and no band is drawn.
        result, _ = _results(self.plan, self.load())
        row = result["records"][0]
        self.assertEqual((row["repeatability_basis"], row["repeatability_sd"], row["computed_df"]), (None, None, 3))
        self.assertEqual(result["readings"][2]["true_high"], 0.58)

    def test_refusals(self):
        computed = dict(computed_repeatability=dict(coverage_factor=2))
        with self.assertRaisesRegex(ValueError, "no point it read was read more than once"):
            self.load("id,point,value\nA,1,0.50\nB,1,0.55\n", computed)
        with self.assertRaisesRegex(ValueError, "resolution governs"):
            self.load("id,point,value\nA,1,0.50\nA,1,0.50\nB,1,0.55\n", computed)
        with self.assertRaisesRegex(ValueError, "not both"):
            self.load(instrument=computed | dict(gauge_study="t", repeatability=dict(
                form="absolute", sd=0.004, coverage_factor=2)))
        with self.assertRaisesRegex(ValueError, "survey.csv line 3: point is blank"):
            self.load("id,point,value\nA,1,0.50\nB,,0.55\n")
        with self.assertRaisesRegex(ValueError, "point '1' of P is read again; repeats of a texture patch"):
            patch = dict(effect="wing_L.finish", dimension="texture", reduction="mean", drawing_revision="t",
                         inspection_station="t", instrument="t", readings=dict(export="survey", ids=["P"]))
            self.load("id,point,rms_um,skewness\nP,1,1.6,0.1\nP,1,1.7,0.1\n", records=dict(p=patch))
        with self.assertRaisesRegex(ValueError, "Signed heights must be nonzero and share one sign"):
            self.load("id,point,value\nA,1,-0.02\nA,1,0.06\nB,1,0.55\n")
        with self.assertRaisesRegex(ValueError, "serves texture records"):
            patch = dict(effect="wing_L.finish", dimension="texture", reduction="mean", drawing_revision="t",
                         inspection_station="t", instrument="t", readings=dict(export="survey", ids=["P"]))
            self.load("id,rms_um,skewness\nP,1.6,0.1\n", computed, records=dict(p=patch))
        with self.assertRaisesRegex(ValueError, "repeat_readings are written on import"):
            self.load(repeat_readings=[[0.5]])
        # A snapshot keeps them, and must keep each reading the mean of its repeats.
        taken = self.load().model_dump()
        self.assertEqual(Measurements.model_validate(taken), self.load())
        taken["records"]["c"]["readings"][0] = 0.53
        with self.assertRaisesRegex(ValueError, "mean of its point's repeat readings"):
            Measurements.model_validate(taken)
        listed = dict(c=record([0.52, 0.58], repeat_readings=[[0.5, 0.54], [0.58]]))
        with self.assertRaisesRegex(ValueError, "only from the point column"):
            measurements(listed)

    def test_a_snapshot_replays_the_computed_repeatability(self):
        m = self.load(instrument=dict(computed_repeatability=dict(coverage_factor=2)))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            path.write_text(m.model_dump_json(), encoding="utf-8")
            self.assertEqual(load_snapshot(path).instruments["t"]._pooled, m.instruments["t"]._pooled)


class AreaWeights(unittest.TestCase):
    """An area-weighted mean, opted into by the record: each reading weighted by the relative area it stands for, in
    the reduction and in pricing by reading alike."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def weighted(self, readings, areas, instruments=None):
        return measurements(dict(c=record(readings, "area_weighted_mean", areas=areas)), instruments)

    def test_the_reduction_and_its_effective_count(self):
        m = self.weighted([0.5, 0.6], [3, 1])
        self.assertEqual(m.records["c"].reduced(), fsum([1.5, 0.6]) / 4)
        self.assertEqual(m.records["c"].effective_readings(), 16 / 10)
        result, cases = _results(self.plan, m)
        row = result["records"][0]
        self.assertEqual((row["reduction"], row["as_built_value"], row["effective_readings"]),
                         ("area_weighted_mean", fsum([1.5, 0.6]) / 4, 1.6))
        lap = next(f for f in cases[1][0].features if f.effect == "access_L.laps")
        self.assertIn("signed_height_mm=0.525 (area_weighted_mean of 2)", lap.evidence)
        # Unweighted records report no effective count.
        plain, _ = _results(self.plan, measurements(dict(c=record([0.5, 0.6]))))
        self.assertIsNone(plain["records"][0]["effective_readings"])

    def test_equal_areas_give_exactly_the_mean(self):
        readings = [0.48, 0.52, 0.55, 0.61, 0.47, 0.50]
        b, cases_b = _results(self.plan, measurements(dict(c=record(readings))))
        for area in (3, 0.1, 2.5):
            a, cases_a = _results(self.plan, self.weighted(readings, [area] * 6))
            with self.subTest(area=area):
                self.assertEqual(a["summary"], b["summary"])
                self.assertEqual([r["mean_of_readings_counts"] for r in a["aggregation"]],
                                 [r["mean_of_readings_counts"] for r in b["aggregation"]])
                self.assertEqual([r["force_N"] for _, e in cases_a for r in e["rows"]],
                                 [r["force_N"] for _, e in cases_b for r in e["rows"]])
                self.assertEqual([r["area"] for r in a["readings"]], [area] * 6)
        self.assertEqual([r["area"] for r in b["readings"]], [None] * 6)

    def test_pricing_by_reading_is_weighted_alike(self):
        alone = [next(r for r in _results(self.plan, measurements(dict(c=record([v]))))[0]["aggregation"]
                      if r["phase"] == "cruise")["reduced_counts"] for v in (0.45, 0.6)]
        result, _ = _results(self.plan, self.weighted([0.45, 0.6], [3, 1]))
        cruise = next(r for r in result["aggregation"] if r["phase"] == "cruise")
        self.assertAlmostEqual(cruise["mean_of_readings_counts"], (3 * alone[0] + alone[1]) / 4, places=12)

    def test_a_bias_redraw_is_exact_under_weights(self):
        for bias in (biased("offset", 0.02, 0.01), biased("factor", 1.04, 0.03)):
            r = self.weighted([0.5, 0.6, 0.62], [3, 1, 2], bias).records["c"]
            stated = r._bias
            for actual in stated.range():
                with self.subTest(form=stated.form, actual=actual):
                    self.assertAlmostEqual(stated.redraw(r.reduced(), actual), r.reduced(actual), places=15)

    def test_refusals(self):
        for readings, reduction, areas, message in (
                ([0.5, 0.6], "mean", [3, 1], "only it takes them"),
                ([0.5, 0.6], "median", [3, 1], "only it takes them"),
                ([0.5, 0.6], "area_weighted_mean", None, "needs areas"),
                ([0.5, 0.6], "area_weighted_mean", [3], "1 areas for 2 readings"),
                ([0.5, 0.6], "area_weighted_mean", [3, 0], "greater than 0")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                measurements(dict(c=record(readings, reduction, **({} if areas is None else {"areas": areas}))))

    def test_areas_by_export_id(self):
        """An export without an area column: the measurement file gives each id's area, one reading per id."""
        text = "id,point,value\nA,1,0.50\nB,1,0.60\nA,1,0.54\n"
        with TemporaryDirectory() as folder:
            r = load_measurements(exported(folder, text, dict(export="survey", ids=["B", "A"]),
                                           reduction="area_weighted_mean", areas=dict(A=3, B=1))).records["c"]
            self.assertEqual((r.readings, r.areas), ([fsum([0.50, 0.54]) / 2, 0.60], [3, 1]))
            with self.assertRaisesRegex(ValueError, "areas are for an area_weighted_mean only"):
                load_measurements(exported(folder, text, dict(export="survey", ids=["A", "B"]),
                                           areas=dict(A=3, B=1)))

    def test_a_weighted_study_from_an_export_replays(self):
        text = "id,point,value,area\nA,1,0.50,3\nA,1,0.54,3\nB,1,0.60,1\n"
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "in"
            source.mkdir()
            path = exported(source, text, dict(export="survey", ids=["A", "B"]), reduction="area_weighted_mean")
            out = Path(tmp) / "out"
            result = run(out, PLAN, path)
            shutil.rmtree(source)
            self.assertEqual(verify(out), 6)
            self.assertEqual([(r["repeats"], r["area"]) for r in result["readings"]], [(2, 3.0), (1, 1.0)])

    def test_areas_from_an_export(self):
        text = "id,point,value,area\nA,1,0.50,3\nA,1,0.54,3\nB,1,0.60,1\nA,2,0.58,2\n"
        source = dict(export="survey", ids=["A", "B"])
        with TemporaryDirectory() as folder:
            m = load_measurements(exported(folder, text, source, reduction="area_weighted_mean"))
            r = m.records["c"]
            self.assertEqual((r.readings, r.areas), ([fsum([0.50, 0.54]) / 2, 0.60, 0.58], [3.0, 1.0, 2.0]))
            # Unweighted, the area column is not read and changes nothing.
            plain = load_measurements(exported(folder, text, source)).records["c"]
            self.assertEqual((plain.areas, plain.reduced()), (None, fsum(r.readings) / 3))
            # Mapped under its own heading, in a semicolon export.
            mapped = load_measurements(exported(folder, text.replace(",", ";").replace("area", "Fläche"), source,
                                                export=dict(delimiter="semicolon", columns=dict(
                                                    id="id", point="point", value="value", area="Fläche")),
                                                reduction="area_weighted_mean"))
            self.assertEqual(mapped.records["c"].areas, [3.0, 1.0, 2.0])
            for bad, message, changes in (
                    ("id,value\nA,0.5\nB,0.6\n", "takes its areas from an area column, and survey.csv has none", {}),
                    ("id,point,value,area\nA,1,0.5,3\nA,1,0.52,2\nB,1,0.6,1\n",
                     "line 3: area 2 differs from 3 for the same point", {}),
                    ("id,value,area\nA,0.5,0\nB,0.6,1\n", "line 2: area must be positive", {}),
                    ("id,value,area\nA,0.5,big\nB,0.6,1\n", "line 2: area 'big' is not a number", {}),
                    ("id,value,area\nA,0.5,1\nB,0.6,1\n", "give the areas of export readings by id",
                     dict(areas=[1, 1])),
                    ("id,value,area\nA,0.5,1\nB,0.6,1\n", "both by id and in the area column",
                     dict(areas=dict(A=1, B=1))),
                    ("id,value\nA,0.5\nB,0.6\n", "must name exactly the ids", dict(areas=dict(A=1))),
                    ("id,value\nA,0.5\nB,0.6\nA,0.52\n", "A give more than one reading",
                     dict(areas=dict(A=1, B=2)))):
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    load_measurements(exported(folder, bad, source, reduction="area_weighted_mean", **changes))


FLAP = dict(effect="controls_L.flap_hinge", dimension="width_mm", reduction="mean", drawing_revision="DEMO-FLAP-A",
            inspection_station="Stowed flap hinge line, five spanwise stations", instrument="g")
GAP_GAUGE = dict(g=dict(description="t", calibration="t", bias=dict(form="offset", value=0.0, limit=0.05)))


def gap(readings, **changes):
    return {**FLAP, "readings": readings, **changes}


class GapWidths(unittest.TestCase):
    """A gap width is checked against its limits and never priced: the article keeps the drawing's drag."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)

    def plan_with(self, change):
        data = self.plan.model_dump()
        change(data)
        return type(self.plan).model_validate(data)

    def test_a_gap_is_checked_and_the_drag_is_the_drawing(self):
        result, cases = _results(self.plan, measurements(dict(g=gap([4.8, 5.3, 6.02, 6.3])), GAP_GAUGE))
        for (_, drawing), (_, built) in zip(cases[0::2], cases[1::2]):
            self.assertEqual({k: r["force_N"] for k, r in ledger(drawing).items()},
                             {k: r["force_N"] for k, r in ledger(built).items()})
        self.assertTrue(all(r["delta_counts"] == 0 and r["changed_rows"] == 0 and r["measured_effects"] == 0
                            for r in result["summary"]))
        self.assertEqual(result["aggregation"], [])
        row = result["records"][0]
        self.assertEqual((row["priced"], row["drawing_value"], row["outside_limits"], row["nonconforming"],
                          row["indeterminate"]), (False, 5.0, 2, 1, 1))
        self.assertAlmostEqual(row["as_built_value"], fsum([4.8, 5.3, 6.02, 6.3]) / 4, places=12)
        self.assertEqual([r["conformance"] for r in result["readings"]],
                         ["conforming", "conforming", "indeterminate", "nonconforming"])
        self.assertEqual({r["basis"] for r in result["effects"] if r["effect"].startswith("controls_L.")}, {"drawing"})
        # The row stays exactly as drawn, so an open row keeps its reason in the ledger note.
        drawn, built = (next(f for f in case.features if f.effect == "controls_L.flap_hinge")
                        for case in (cases[0][0], cases[1][0]))
        self.assertEqual(built, drawn)
        note = ledger(cases[1][1])["controls_L.flap_hinge"]["note"]
        self.assertEqual(note, "Need stowed flap gap and pressure loading")

    def test_the_example_checks_its_flap_gap(self):
        result, _ = _results(self.plan, load_measurements(EXAMPLE))
        row = next(r for r in result["records"] if r["record"] == "flap_gap")
        self.assertEqual((row["priced"], row["readings"], row["nonconforming"], row["indeterminate"]),
                         (False, 5, 1, 1))
        self.assertTrue(all(r["priced"] for r in result["records"] if r["record"] != "flap_gap"))
        self.assertTrue(all(r["measured_effects"] == 3 for r in result["summary"]))

    def test_a_width_limit_is_never_applied_or_varied(self):
        from exdrag.studies.ranking import expand_plan
        tolerance = self.plan.tolerances["flap_gaps"]
        self.assertEqual((tolerance.dimension, tolerance.priced), ("width_mm", False))
        nominal = self.plan.build("cruise", "nominal")
        row = next(f for f in nominal.features if f.effect == "controls_L.flap_hinge")
        self.assertNotIn("DEMO-FLAP-A", row.evidence or "")
        self.assertFalse(any("flap_gaps" in name for name in expand_plan(self.plan).scenarios))

        def select(data):
            data["scenarios"]["low"]["flap_gaps"] = "low"
        with self.assertRaisesRegex(ValueError, "Scenario low selects flap_gaps, a width_mm limit"):
            self.plan_with(select)

    def test_a_width_limit_on_a_groove_must_match_its_drawing(self):
        def groove(width_m):
            def change(data):
                hinge = data["assemblies"]["wing_controls"]["features"][0]
                hinge["geometry"] = dict(type="groove", width_m=width_m, depth_m=0.01, length_m=2.0,
                                         edge_to_flow_deg=90, blind=True, flush=True, section="rectangular")
            return change
        plan = self.plan_with(groove(0.005))
        self.assertEqual(next(f for f in plan.build("cruise", "nominal").features
                              if f.effect == "controls_L.flap_hinge").geometry.width_m, 0.005)
        with self.assertRaisesRegex(ValueError, "Check dimension and nominal value for controls_L.flap_hinge.width_m"):
            self.plan_with(groove(0.004)).build("cruise", "nominal")

    def test_gap_records_are_checked_against_the_plan(self):
        cases = [
            (gap([5.0], effect="controls_L.flap_side"), "no width_mm limit in the plan"),
            (gap([5.0], effect="controls_L.nothing"), "not a primary effect"),
            (gap([5.0], drawing_revision="DEMO-FLAP-B"), "plan limits controls_L.flap_hinge at DEMO-FLAP-A"),
            (record([0.5], effect="controls_L.flap_hinge"), "not a primary addition"),
        ]
        for statement, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, measurements(dict(g=statement), GAP_GAUGE))
        for readings in ([0.0], [5.0, -1.0]):
            with self.subTest(readings=readings), self.assertRaisesRegex(ValueError, "width_mm readings must be positive"):
                measurements(dict(g=gap(readings)), GAP_GAUGE)

    def test_a_width_limit_needs_a_primary_effect(self):
        def stray(data):
            data["tolerances"]["flap_gaps"]["effects"] = ["controls_L.nothing"]
        with self.assertRaisesRegex(ValueError, "Tolerance requires a primary feature for controls_L.nothing"):
            self.plan_with(stray).build("cruise", "nominal")
