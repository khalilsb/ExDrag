"""Seeded uncertainty sampling: separation by kind and source, batches, exact limits, a closed-form mean,
determinism and replay."""
import csv
import os
import subprocess
import sys
from hashlib import sha256
from math import fsum, sqrt
from random import Random
from statistics import pvariance, variance
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import evaluate
from exdrag.io import load_data
from exdrag.studies.plan import load_inventory
from exdrag.studies import as_built
from exdrag.studies.as_built import Measurements, load_measurements
from exdrag.studies.uncertainty import UncertaintyStudy, _case, _results, run, verify

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "cases" / "atr42_inventory.yaml"
READINGS = ROOT / "cases" / "atr42_wing_measurements.yaml"
AS_BUILT_SPEC = ROOT / "cases" / "atr42_as_built_uncertainty.yaml"


def spec(sources, samples=40, **extra):
    return UncertaintyStudy.model_validate(dict(version="1", id="test", applicability="Test only", seed=7,
                                                samples=samples, phases=["cruise"], sources=sources, **extra))


def rings(low, high, shape="uniform", mode=None):
    d = dict(shape=shape, low=low, high=high, **({} if mode is None else {"mode": mode}))
    return dict(kind="metrology", effects=["body.rings"], dimension="signed_height_mm", distribution=d, source="t")


def joint_factor(low, high):
    return dict(kind="model", method="hoerner_fig10_c_v1", distribution=dict(shape="uniform", low=low, high=high),
                source="t")


def speed(low, high):
    return dict(kind="operating_point", field="ktas", distribution=dict(shape="uniform", low=low, high=high),
                source="t")


def batch(effects, low, high, apply="factor", dimension="signed_height_mm", shape="uniform", mode=None):
    d = dict(shape=shape, low=low, high=high, **({} if mode is None else {"mode": mode}))
    return dict(kind="batch", effects=effects, dimension=dimension, apply=apply, distribution=d, source="t")


def rows(result, kind):
    return [r for r in result["samples"] if r["set"] == kind]


def stats(result, kind):
    return next(r for r in result["summary"] if r["set"] == kind)


class Uncertainty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.nominal = evaluate(cls.plan.build("cruise", "nominal"))
        cls.counts = cls.nominal["evaluated_subtotal"]["counts"]
        cls.ring = next(r for r in cls.nominal["rows"] if r["effect"] == "body.rings")

    def test_zero_width_sources_reproduce_nominal(self):
        result = _results(self.plan, spec(dict(a=rings(.8, .8), b=joint_factor(1, 1), c=speed(0, 0)), samples=10))
        for kind in ("metrology", "operating_point", "model", "all"):
            s = stats(result, kind)
            self.assertEqual((s["in_scope"], s["out_of_scope"]), (10, 0))
            self.assertTrue(all(r["counts"] == self.counts for r in rows(result, kind)), kind)
            self.assertEqual(s["variance_counts2"], 0)
        self.assertEqual(stats(result, "interaction")["variance_counts2"], 0)

    def test_model_factor_scales_its_method_only(self):
        study = spec(dict(j=joint_factor(.5, 1.5)), samples=30)
        joints = fsum(r["counts"] for r in self.nominal["rows"]
                      if r["action"] == "add" and r["method"] == "hoerner_fig10_c_v1")
        result = _results(self.plan, study)
        for r, factor in zip(rows(result, "model"), study.draws()["j"]):
            self.assertAlmostEqual(r["counts"], self.counts + (factor - 1) * joints, places=12)
        self.assertEqual([k for k in ("metrology", "operating_point") if any(r["set"] == k for r in result["summary"])],
                         [])

    def test_ring_height_follows_the_four_thirds_power(self):
        """Fig. 10c on a fixed-thickness station: force goes as h q_eff(h), so as h^(4/3)."""
        self.assertEqual(self.ring["method"], "hoerner_fig10_c_v1")
        a, b, h0, n = .7, .9, .8, 300
        study = spec(dict(r=rings(a, b)), samples=n)
        result = _results(self.plan, study)
        c0 = self.ring["counts"]
        for r, h in zip(rows(result, "metrology"), study.draws()["r"]):
            self.assertAlmostEqual(r["counts"], self.counts + c0 * ((h / h0) ** (4 / 3) - 1), places=12)
        # Closed-form mean of h^(4/3) over a uniform height, against the sample mean within three standard errors.
        expected = self.counts + c0 * ((b ** (7 / 3) - a ** (7 / 3)) / (7 / 3 * (b - a)) / h0 ** (4 / 3) - 1)
        s = stats(result, "metrology")
        self.assertLess(abs(s["mean_counts"] - expected), 3 * s["se_mean_counts"])
        self.assertIsNotNone(s["p05_counts"])

    def test_kinds_are_separated_on_the_same_draws(self):
        study = spec(dict(r=rings(.7, .9), j=joint_factor(.8, 1.2), v=speed(-3, 3)), samples=20)
        result = _results(self.plan, study)
        self.assertEqual([(s["level"], s["set"]) for s in result["summary"]],
                         [("kind", "metrology"), ("kind", "operating_point"), ("kind", "model"), ("source", "r"),
                          ("source", "j"), ("source", "v"), ("all", "all"), ("kind", "interaction"),
                          ("source", "interaction")])
        # A kind with one source is that source: the same draws, the same samples.
        for kind, active in (("metrology", "r"), ("operating_point", "v"), ("model", "j")):
            self.assertEqual([r["counts"] for r in rows(result, kind)], [r["counts"] for r in rows(result, active)])
        draws = study.draws()
        for kind, active in (("metrology", "r"), ("operating_point", "v"), ("model", "j")):
            for r, value in zip(rows(result, kind), draws[active]):
                self.assertEqual(r[active], value)
                self.assertTrue(all(r[n] is None for n in "rjv" if n != active))
        for r in rows(result, "all"):
            self.assertEqual([r[n] is None for n in "rjv"], [False] * 3)
        speed_only = stats(result, "operating_point")
        self.assertGreater(speed_only["sd_force_N"], 0)   # force moves with q, counts far less
        self.assertIsNone(speed_only["p05_counts"])        # too few samples for a tail
        additive = [self.counts + fsum(rows(result, k)[i]["counts"] - self.counts
                                       for k in ("metrology", "operating_point", "model")) for i in range(20)]
        joint = [r["counts"] for r in rows(result, "all")]
        interaction = stats(result, "interaction")
        self.assertAlmostEqual(interaction["variance_counts2"], variance(joint) - variance(additive), places=15)
        self.assertAlmostEqual(interaction["mean_shift_counts"], fsum(joint) / 20 - fsum(additive) / 20, places=15)

    def test_interaction_is_the_product_term(self):
        """A factor on the ring's own method: joint minus additive is (F - 1)(ring(h) - ring(h0)) sample by sample."""
        study = spec(dict(r=rings(.7, .9), j=joint_factor(.8, 1.2)), samples=30)
        result = _results(self.plan, study)
        draws, c0 = study.draws(), self.ring["counts"]
        product = [(f - 1) * c0 * ((h / .8) ** (4 / 3) - 1) for h, f in zip(draws["r"], draws["j"])]
        for joint, metrology, model, term in zip(rows(result, "all"), rows(result, "metrology"),
                                                  rows(result, "model"), product):
            self.assertAlmostEqual(joint["counts"] - metrology["counts"] - model["counts"] + self.counts, term,
                                   places=12)
        self.assertAlmostEqual(stats(result, "interaction")["mean_shift_counts"], fsum(product) / 30, places=12)

    def test_draws_depend_on_seed_and_name_only(self):
        one = spec(dict(r=rings(.7, .9))).draws()
        two = spec(dict(j=joint_factor(.8, 1.2), r=rings(.7, .9))).draws()
        self.assertEqual(one["r"], two["r"])
        self.assertEqual(spec(dict(r=rings(.7, .9))).draws(), one)
        reseeded = UncertaintyStudy.model_validate({**spec(dict(r=rings(.7, .9))).model_dump(), "seed": 8})
        self.assertNotEqual(reseeded.draws()["r"], one["r"])

    def test_a_sample_that_changes_coverage_is_counted_not_averaged(self):
        delta_mm = 0.8 / self.ring["size_over_delta"]       # the station thickness in mm
        result = _results(self.plan, spec(dict(r=rings(.8, 1.2 * delta_mm)), samples=40))
        s = stats(result, "metrology")
        outside = [r for r in rows(result, "metrology") if r["r"] >= delta_mm]
        self.assertGreater(len(outside), 0)
        self.assertEqual(s["out_of_scope"], len(outside))
        self.assertTrue(all(r["counts"] is None and not r["in_scope"] for r in outside))
        self.assertIsNone(stats(result, "interaction")["variance_counts2"])

    def test_statements_are_checked_against_the_plan(self):
        cases = [
            (dict(r=rings(.9, 1.0)), "outside the stated range"),
            (dict(r=dict(rings(.7, .9), effects=["body.unknown"])), "not a primary addition"),
            (dict(j=dict(joint_factor(.8, 1.2), method="groove_curve_v1")), "prices no row"),
            (dict(r=dict(rings(.7, .9), effects=["body.windows"])), "not a primary addition"),
        ]
        for sources, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, spec(sources, samples=10))
        # An addition its method refuses at nominal, here a ring taller than the layer, would show no spread.
        tall = 1.1 * 0.8 / self.ring["size_over_delta"]
        data = self.plan.model_dump()
        data["tolerances"].pop("rings")
        data["scenarios"] = {k: {g: v for g, v in s.items() if g != "rings"} for k, s in data["scenarios"].items()}
        ring = next(f for f in data["assemblies"]["fuselage"]["features"] if f["id"] == "rings")
        ring["geometry"]["signed_height_m"] = tall / 1e3
        with self.assertRaisesRegex(ValueError, "not priced at nominal cruise"):
            _results(type(self.plan).model_validate(data), spec(dict(r=rings(tall * .9, tall * 1.1)), samples=10))
        with self.assertRaisesRegex(ValueError, "Not converged"):
            _results(self.plan, spec(dict(r=rings(.7, .9)), samples=10, max_standard_error_counts=1e-6))

    def test_statements_are_well_formed(self):
        bad = [dict(r=rings(-.1, .9)), dict(r=rings(.7, .9, shape="triangular")), dict(r=dict(rings(.7, .9),
               distribution=dict(shape="uniform", low=.7, high=.9, mode=.8))), dict(r=rings(.9, .7)),
               dict(phase=rings(.7, .9)), dict(a=rings(.7, .9), b=rings(.7, .8)),
               dict(j=joint_factor(-.1, 1)), dict(v=dict(speed(-1, 1), field="mass_kg"))]
        for sources in bad:
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                spec(sources)

    def test_saved_study_replays_and_detects_edits(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            plan_file, spec_file, out = folder / "plan.json", folder / "unc.json", folder / "out"
            plan_file.write_text(self.plan.model_dump_json(), encoding="utf-8")
            spec_file.write_text(spec(dict(r=rings(.7, .9), j=joint_factor(.8, 1.2)), samples=12).model_dump_json(),
                                 encoding="utf-8")
            run(out, plan_file, spec_file)
            self.assertEqual(verify(out), 60)        # metrology, model, r, j and all, 12 each
            self.assertIn("Drag counts by source", (out / "index.html").read_text(encoding="utf-8"))
            # Another hash seed gives the same tables: no draw depends on Python's salted hash().
            again = folder / "again"
            env = dict(os.environ, PYTHONHASHSEED="12345")
            subprocess.run([sys.executable, "-m", "exdrag.studies", "uncertainty", str(plan_file), str(spec_file),
                            "-o", str(again)], check=True, env=env, cwd=ROOT, capture_output=True)
            for table in ("summary.csv", "samples.csv", "uncertainty.json"):
                self.assertEqual((out / table).read_bytes(), (again / table).read_bytes(), table)
            with (out / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 7)
            (out / "samples.csv").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "samples.csv"):
                verify(out)


class EmpiricalValues(unittest.TestCase):
    """Listed values, each equally likely: one per draw by a written-out index rule, never outside the list."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.nominal = evaluate(cls.plan.build("cruise", "nominal"))
        cls.counts = cls.nominal["evaluated_subtotal"]["counts"]

    def test_draws_pick_listed_values_by_the_index_rule(self):
        ratios = [0.82, 0.95, 1.0, 1.07, 1.21]
        study = spec(dict(j=dict(joint_factor(0, 0), distribution=dict(shape="empirical", values=ratios))),
                     samples=400)
        rng = Random(int.from_bytes(sha256(b"7:j").digest()[:8], "big"))
        draws = study.draws()["j"]
        self.assertEqual(draws, [ratios[int(rng.random() * 5)] for _ in range(400)])
        for value in ratios:   # each listed value about a fifth of the time
            self.assertLess(abs(draws.count(value) / 400 - 0.2), 4 * sqrt(0.2 * 0.8 / 400))

    def test_a_listed_model_factor_scales_its_method(self):
        ratios = [0.9, 1.1, 1.3]
        study = spec(dict(j=dict(joint_factor(0, 0), distribution=dict(shape="empirical", values=ratios))),
                     samples=20)
        joints = fsum(r["counts"] for r in self.nominal["rows"]
                      if r["action"] == "add" and r["method"] == "hoerner_fig10_c_v1")
        result = _results(self.plan, study)
        for r, factor in zip(rows(result, "model"), study.draws()["j"]):
            self.assertIn(factor, ratios)
            self.assertAlmostEqual(r["counts"], self.counts + (factor - 1) * joints, places=12)

    def test_listed_offsets_on_the_operating_point(self):
        errors = [-2.5, -0.5, 0.0, 1.5, 3.0]
        study = spec(dict(v=dict(speed(0, 0), distribution=dict(shape="empirical", values=errors))), samples=20)
        result = _results(self.plan, study)
        for r, error in zip(rows(result, "operating_point"), study.draws()["v"]):
            self.assertEqual(r["v"], error)
            point = self.plan.points["cruise"]
            moved = self.plan.model_copy(update={"points": {**self.plan.points, "cruise": point.model_copy(
                update={"ktas": point.ktas + error})}})
            self.assertEqual(r["counts"], evaluate(moved.build("cruise", "nominal"))["evaluated_subtotal"]["counts"])

    def test_lists_are_for_operating_point_and_model_only(self):
        """A listed dimension would be readings, which belong in a measurement file; a listed batch could omit the
        plan value. Both take bounded shapes only. A listed factor obeys the factor rules."""
        listed = lambda values: dict(shape="empirical", values=values)
        bad = [dict(j=dict(joint_factor(0, 0), distribution=listed([1.0]))),
               dict(j=dict(joint_factor(0, 0), distribution=listed([-0.1, 1.0]))),
               dict(j=dict(joint_factor(0, 0), distribution=dict(listed([0.9, 1.1]), low=0.9))),
               dict(r=dict(rings(0, 0), distribution=listed([0.75, 0.8]))),
               dict(t=batch(["body.rings"], 0, 0) | dict(distribution=listed([0.9, 1.0, 1.2])))]
        for sources in bad:
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                spec(sources)

    def test_a_listed_study_replays(self):
        sources = dict(j=dict(joint_factor(0, 0), distribution=dict(shape="empirical", values=[0.9, 1.1, 1.3])),
                       v=dict(speed(0, 0), distribution=dict(shape="empirical", values=[-1.0, 0.5, 2.0])))
        with TemporaryDirectory() as d:
            folder = Path(d)
            plan_file, spec_file, out = folder / "plan.json", folder / "unc.json", folder / "out"
            plan_file.write_text(self.plan.model_dump_json(), encoding="utf-8")
            spec_file.write_text(spec(sources, samples=10).model_dump_json(), encoding="utf-8")
            run(out, plan_file, spec_file)
            self.assertEqual(verify(out), 50)       # operating_point, model, j, v and all, 10 each
            self.assertIn("empirical -1 to 2, 3 values", (out / "index.html").read_text(encoding="utf-8"))
            snapshot = out / "uncertainty.snapshot.json"
            snapshot.write_text(snapshot.read_text(encoding="utf-8").replace("1.3", "1.4"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "uncertainty.snapshot.json"):
                verify(out)


class Batches(unittest.TestCase):
    """A batch moves every listed effect from its own plan value with one draw; separate batches draw apart."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.nominal = evaluate(cls.plan.build("cruise", "nominal"))
        cls.counts = cls.nominal["evaluated_subtotal"]["counts"]
        cls.row = {r["effect"]: r for r in cls.nominal["rows"] if r["action"] == "add"}

    def test_factor_on_ring_height_follows_the_four_thirds_power(self):
        study = spec(dict(t=batch(["body.rings"], .85, 1.1)), samples=30)
        result = _results(self.plan, study)
        c0 = self.row["body.rings"]["counts"]
        for r, f in zip(rows(result, "batch"), study.draws()["t"]):
            self.assertAlmostEqual(r["counts"], self.counts + c0 * (f ** (4 / 3) - 1), places=12)

    def test_offset_moves_each_effect_from_its_own_plan_value(self):
        study = spec(dict(t=batch(["door_L.leading_edge", "access_L.laps"], -.05, .05, apply="offset")), samples=10)
        for draw in study.draws()["t"][:3]:
            case = _case(self.plan, "cruise", study, {"t": draw})
            primary = {f.effect: getattr(f.geometry, "signed_height_m", None) for f in case.features
                       if f.action != "comparison"}
            self.assertAlmostEqual(primary["door_L.leading_edge"], 0.6e-3 + draw / 1e3, places=15)
            self.assertAlmostEqual(primary["access_L.laps"], 0.5e-3 + draw / 1e3, places=15)
            self.assertEqual(primary["door_R.leading_edge"], 0.6e-3)

    def test_one_lot_moves_together_and_two_lots_do_not(self):
        """Mirror-image rough walls: one lot on both doubles one side's change; two lots add side by side."""
        finish = dict(dimension="ks_um", shape="triangular", mode=1.0)
        both = _results(self.plan, spec(dict(lot=batch(["wing_L.finish", "wing_R.finish"], .8, 1.5, **finish))))
        left = _results(self.plan, spec(dict(lot=batch(["wing_L.finish"], .8, 1.5, **finish))))
        apart = _results(self.plan, spec(dict(lot=batch(["wing_L.finish"], .8, 1.5, **finish),
                                              other=batch(["wing_R.finish"], .8, 1.5, **finish))))
        change = lambda result, name: [r["counts"] - self.counts for r in rows(result, name)]
        for a, b in zip(change(both, "lot"), change(left, "lot")):
            self.assertAlmostEqual(a, 2 * b, places=12)
        for a, b, c in zip(change(apart, "all"), change(apart, "lot"), change(apart, "other")):
            self.assertAlmostEqual(a, b + c, places=12)
        self.assertEqual(change(apart, "lot"), change(left, "lot"))   # adding a source leaves the others' draws
        shared, independent = stats(both, "all")["variance_counts2"], stats(apart, "all")["variance_counts2"]
        single = stats(left, "all")["variance_counts2"]
        self.assertAlmostEqual(shared, 4 * single, delta=1e-12)
        self.assertLess(independent, 0.75 * shared)
        self.assertAlmostEqual(stats(apart, "interaction")["variance_counts2"], 0, delta=1e-12)

    def test_source_sets_add_up_where_the_physics_is_linear(self):
        """Model factors act after evaluation and linearly, so the sources' changes sum to the kind's exactly."""
        study = spec(dict(j=joint_factor(.8, 1.2), w=dict(joint_factor(.9, 1.1), method="rough_wall_v1")), samples=20)
        result = _results(self.plan, study)
        for kind, j, w in zip(rows(result, "model"), rows(result, "j"), rows(result, "w")):
            self.assertAlmostEqual(kind["counts"] - self.counts, j["counts"] + w["counts"] - 2 * self.counts,
                                   places=12)
        for level in ("kind", "source"):
            row = next(r for r in result["summary"] if r["set"] == "interaction" and r["level"] == level)
            self.assertAlmostEqual(row["variance_counts2"], 0, delta=1e-12)

    def test_batches_are_checked_against_the_plan(self):
        cases = [
            (dict(t=batch(["body.rings"], -.9, .1, apply="offset")), "would reach"),
            (dict(t=batch(["wing_L.fasteners"], -1.0, .1, apply="offset", dimension="height_mm")), "would reach"),
            (dict(t=batch(["body.windows"], .9, 1.1)), "not a primary addition"),
            (dict(t=batch(["wing_L.finish"], .9, 1.1)), "has no signed_height_m"),
        ]
        for sources, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, spec(sources, samples=10))

    def test_batches_are_well_formed(self):
        bad = [dict(t=batch(["body.rings"], .1, .2, apply="offset")), dict(t=batch(["body.rings"], .5, .9)),
               dict(r=rings(.7, .9), t=batch(["body.rings"], .9, 1.1)),
               dict(t=batch(["body.rings"], .9, 1.1), u=batch(["body.rings", "door_L.leading_edge"], .9, 1.1))]
        bad += [{name: rings(.7, .9)} for name in ("all", "interaction", "batch", "level")]
        for sources in bad:
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                spec(sources)
        # A batch and a measured dimension on different dimensions of one effect may coexist.
        spec(dict(r=rings(.7, .9), t=batch(["body.rings"], .9, 1.1, dimension="length_mm")))


def measured(record, name="m"):
    return {name: dict(kind="measured", record=record, source="t")}


class MeasuredSources(unittest.TestCase):
    """Resampled as-built readings: the as-built nominal, the draw rule, the spread of a mean, and the linkage."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.readings = load_measurements(READINGS)

    def test_the_nominal_is_the_as_built_article(self):
        result = _results(self.plan, spec(measured("covers"), samples=10, measurements="wing_l_m1"), self.readings)
        built, _ = as_built._results(self.plan, self.readings)
        cruise = next(r for r in built["summary"] if r["phase"] == "cruise")
        self.assertEqual(stats(result, "all")["nominal_counts"], cruise["as_built_counts"])

    def test_identical_readings_give_no_spread(self):
        data = self.readings.model_dump()
        data["records"] = {"covers": dict(data["records"]["covers"], readings=[0.55] * 5)}
        same = Measurements.model_validate(data)
        result = _results(self.plan, spec(measured("covers"), samples=10, measurements="wing_l_m1"), same)
        s = stats(result, "all")
        self.assertEqual(s["variance_counts2"], 0)
        self.assertTrue(all(r["counts"] == s["nominal_counts"] and r["m"] == 0.55 for r in rows(result, "all")))

    def test_draw_rule_is_written_out(self):
        """Texture patches are resampled as whole patches: each pick is one patch's k_s from its rms and skewness."""
        for record in ("heads", "paint"):
            study = spec(measured(record, record), samples=10, measurements="wing_l_m1")
            values = self.readings.records[record].values()
            rng = Random(int.from_bytes(sha256(f"7:{record}".encode()).digest()[:8], "big"))
            first = [values[int(rng.random() * len(values))] for _ in values]
            self.assertEqual(study.draws(self.readings)[record][0], fsum(first) / len(first), record)

    def test_largest_magnitude_is_one_sided(self):
        """A resample never exceeds the largest reading, so the as-built value is the top of the distribution."""
        data = self.readings.model_dump()
        data["records"] = {"covers": dict(data["records"]["covers"], reduction="largest_magnitude")}
        record = Measurements.model_validate(data)
        draws = spec(measured("covers"), samples=400, measurements="wing_l_m1").draws(record)["m"]
        top = record.records["covers"].reduced()
        self.assertTrue(all(abs(d) <= abs(top) for d in draws))
        n = len(record.records["covers"].readings)
        share = sum(d == top for d in draws) / len(draws)
        self.assertAlmostEqual(share, 1 - (1 - 1 / n) ** n, delta=0.1)   # the top reading is drawn at least once

    def test_a_resampled_mean_spreads_as_the_readings_over_root_n(self):
        n_draws = 2000
        for record in ("covers", "heads"):
            values = self.readings.records[record].values()
            draws = spec(measured(record), samples=n_draws, measurements="wing_l_m1").draws(self.readings)["m"]
            expected = pvariance(values) / len(values)
            # The sample variance of n_draws values has a relative standard error of sqrt(2 / (n_draws - 1)).
            self.assertLess(abs(variance(draws) / expected - 1), 4 * sqrt(2 / (n_draws - 1)), record)

    def test_texture_is_resampled_by_patch(self):
        draws = spec(measured("paint"), samples=50, measurements="wing_l_m1").draws(self.readings)["m"]
        record = self.readings.records["paint"]
        self.assertTrue(all(min(record.values()) <= d <= max(record.values()) for d in draws))
        self.assertGreater(len(set(draws)), 10)

    def test_statements_and_file_must_name_each_other(self):
        good = dict(sources=measured("covers"), samples=10)
        cases = [
            (spec(**good, measurements="wing_l_m1"), None, "supply that file"),
            (spec(**good, measurements="other"), self.readings, "not wing_l_m1"),
            (spec(dict(r=rings(.7, .9)), samples=10), self.readings, "the statements name none"),
            (spec(measured("absent"), samples=10, measurements="wing_l_m1"), self.readings, "no record absent"),
            (spec(dict(b=batch(["wing_L.fasteners"], -.1, .1, apply="offset", dimension="height_mm")), samples=10,
                  measurements="wing_l_m1"), self.readings, "is measured in wing_l_m1"),
            (spec(dict(t=dict(kind="metrology", effects=["wing_L.finish"], dimension="ks_um", source="t",
                              distribution=dict(shape="uniform", low=1, high=9))), samples=10,
                  measurements="wing_l_m1"), self.readings, "is measured in wing_l_m1"),
        ]
        for study, readings, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, study, readings)
        for sources in (measured("covers"), {**measured("covers", "a"), **measured("covers", "b")}):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                spec(sources, **({} if len(sources) == 1 else {"measurements": "wing_l_m1"}))

    def test_saved_study_keeps_its_readings(self):
        self.assertEqual(UncertaintyStudy.model_validate(load_data(AS_BUILT_SPEC)).measurements, self.readings.id)
        with TemporaryDirectory() as d:
            out, spec_file = Path(d) / "out", Path(d) / "spec.json"
            spec_file.write_text(spec(measured("covers"), samples=10, measurements="wing_l_m1").model_dump_json(),
                                 encoding="utf-8")
            run(out, PLAN, spec_file, READINGS)
            self.assertEqual(verify(out), 30)       # measured, m and all, 10 each
            self.assertIn("as built from measurements wing_l_m1", (out / "index.html").read_text(encoding="utf-8"))
            snapshot = out / "measurements.snapshot.json"
            snapshot.write_text(snapshot.read_text(encoding="utf-8").replace("0.48", "0.49"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "measurements.snapshot.json"):
                verify(out)
            snapshot.unlink()
            with self.assertRaisesRegex(ValueError, "incomplete uncertainty manifest"):
                verify(out)


def gauge(instrument, name="g"):
    return {name: dict(kind="gauge", instrument=instrument, source="t")}


class GaugeSources(unittest.TestCase):
    """The bias left after calibration: one draw per instrument, shared by its records, independent of the count."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.readings = load_measurements(READINGS)

    def with_instruments(self, instruments, **records):
        data = self.readings.model_dump()
        data["instruments"] = {**data["instruments"], **instruments}
        for name, changes in records.items():
            data["records"][name] = {**data["records"][name], **changes}
        return Measurements.model_validate(data)

    def geometry(self, study, m, values):
        case = _case(self.plan, "cruise", study, values, m)
        return {f.effect: f.geometry for f in case.features if f.action != "comparison"}

    def test_an_offset_draw_moves_the_as_built_value(self):
        study = spec(gauge("step_gauge"), samples=10, measurements="wing_l_m1")
        covers = self.readings.records["covers"]
        for actual in study.draws(self.readings)["g"][:3]:
            got = self.geometry(study, self.readings, {"g": actual})["access_L.laps"].signed_height_m
            self.assertAlmostEqual(got, (covers.reduced() - actual) / 1e3, places=15)
            self.assertLessEqual(abs(actual), 0.02)

    def test_a_factor_draw_scales_texture(self):
        study = spec(gauge("profilometer"), samples=10, measurements="wing_l_m1")
        paint = self.readings.records["paint"]
        for actual in study.draws(self.readings)["g"][:3]:
            got = self.geometry(study, self.readings, {"g": actual})["wing_L.finish"].ks_m
            self.assertAlmostEqual(got, paint.reduced() / actual / 1e6, places=15)
            self.assertAlmostEqual(got, paint.reduced(actual) / 1e6, places=15)

    def test_one_instrument_moves_its_records_together(self):
        shared = self.with_instruments({}, heads=dict(instrument="step_gauge"))
        study = spec(gauge("step_gauge"), samples=10, measurements="wing_l_m1")
        for actual in study.draws(shared)["g"][:3]:
            g = self.geometry(study, shared, {"g": actual})
            self.assertAlmostEqual(g["access_L.laps"].signed_height_m,
                                   (shared.records["covers"].reduced() - actual) / 1e3, places=15)
            self.assertAlmostEqual(g["wing_L.fasteners"].height_m,
                                   (shared.records["heads"].reduced() - actual) / 1e3, places=15)
        apart = _results(self.plan, spec({**gauge("step_gauge"), **gauge("dial_gauge", "h")}, samples=20,
                                         measurements="wing_l_m1"), self.readings)
        draws = spec({**gauge("step_gauge"), **gauge("dial_gauge", "h")}, samples=20,
                     measurements="wing_l_m1").draws(self.readings)
        self.assertNotEqual(draws["g"], draws["h"])
        self.assertEqual(stats(apart, "all")["out_of_scope"], 0)

    def test_more_readings_shrink_the_scatter_not_the_gauge(self):
        covers = self.readings.records["covers"].readings
        doubled = self.with_instruments({}, covers=dict(readings=covers * 2))
        study = spec({**measured("covers"), **gauge("step_gauge")}, samples=2000, measurements="wing_l_m1")
        once, twice = study.draws(self.readings), study.draws(doubled)
        self.assertEqual(once["g"], twice["g"])
        ratio = variance(twice["m"]) / variance(once["m"])
        self.assertLess(abs(ratio - 0.5), 4 * sqrt(2 * 2 / 2000) * 0.5)

    def test_both_on_one_record_compose(self):
        study = spec({**measured("covers"), **gauge("step_gauge")}, samples=10, measurements="wing_l_m1")
        draws = study.draws(self.readings)
        for i in range(3):
            got = self.geometry(study, self.readings, {"m": draws["m"][i], "g": draws["g"][i]})
            self.assertAlmostEqual(got["access_L.laps"].signed_height_m, (draws["m"][i] - draws["g"][i]) / 1e3,
                                   places=15)

    def test_a_stated_bias_is_undone_before_the_actual_one(self):
        """With a nonzero stated bias, a gauge draw must give the readings corrected for the drawn bias instead."""
        stated = {"step_gauge": dict(description="t", calibration="t", bias=dict(form="offset", value=0.03, limit=0.01)),
                  "profilometer": dict(description="t", calibration="t",
                                       bias=dict(form="factor", value=1.04, limit=0.03))}
        for reduction in ("mean", "median", "largest_magnitude"):
            m = self.with_instruments(stated, covers=dict(reduction=reduction), paint=dict(reduction=reduction))
            for instrument, record, field, scale in (("step_gauge", "covers", "signed_height_m", 1e3),
                                                     ("profilometer", "paint", "ks_m", 1e6)):
                study = spec(gauge(instrument), samples=10, measurements="wing_l_m1")
                r = m.records[record]
                for actual in study.draws(m)["g"][:3]:
                    with self.subTest(reduction=reduction, instrument=instrument):
                        g = self.geometry(study, m, {"g": actual})
                        self.assertAlmostEqual(getattr(g[r.effect], field), r.reduced(actual) / scale, places=15)
                        self.assertNotAlmostEqual(r.reduced(actual), r.reduced(), places=9)
                        # Every other record keeps its as-built value.
                        heads = m.records["heads"]
                        self.assertEqual(g["wing_L.fasteners"].height_m, heads.reduced() / 1e3)
        # With a resample active: the resampled readings, corrected for the drawn bias.
        m = self.with_instruments(stated)
        study = spec({**measured("covers"), **gauge("step_gauge")}, samples=10, measurements="wing_l_m1")
        draws, raw = study.draws(m), m.records["covers"].raw_values()
        rng = Random(int.from_bytes(sha256(b"7:m").digest()[:8], "big"))
        picks = [raw[int(rng.random() * len(raw))] for _ in raw]
        got = self.geometry(study, m, {"m": draws["m"][0], "g": draws["g"][0]})["access_L.laps"].signed_height_m
        self.assertAlmostEqual(got, fsum(p - draws["g"][0] for p in picks) / len(picks) / 1e3, places=15)

    def test_gauge_statements_are_checked(self):
        bare = self.with_instruments({"bare": dict(description="t")}, covers=dict(instrument="bare"))
        idle = self.with_instruments({"spare": dict(description="t", calibration="t",
                                                    bias=dict(form="offset", value=0.0, limit=0.01))})
        for study, m, message in (
                (spec(gauge("absent"), samples=10, measurements="wing_l_m1"), self.readings, "no instrument absent"),
                (spec(gauge("bare"), samples=10, measurements="wing_l_m1"), bare, "states no calibrated bias"),
                (spec(gauge("spare"), samples=10, measurements="wing_l_m1"), idle, "took no reading"),
                (spec(gauge("dial_gauge"), samples=10, measurements="wing_l_m1"),
                 self.with_instruments({}, heads=dict(readings=[20.0] * 3)), "not priced as built")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, study, m)
        for sources in (gauge("step_gauge"), {"gauge": dict(rings(.7, .9))},
                        {**gauge("step_gauge"), **gauge("step_gauge", "h")}):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                spec(sources, **({"measurements": "wing_l_m1"} if "h" in sources else {}))



class GapRecords(unittest.TestCase):
    """A gap width is checked against its limits only, so no source may sample it."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.readings = load_measurements(READINGS)

    def test_a_gap_record_is_not_sampled(self):
        cases = [(measured("flap_gap"), "flap_gap: controls_L.flap_hinge width_mm is checked against its limits, "
                                        "not priced"),
                 (gauge("gap_gauge"), "instrument gap_gauge serves only records checked against limits")]
        for sources, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, spec(sources, samples=10, measurements="wing_l_m1"), self.readings)

    def test_the_as_built_nominal_keeps_the_drawing_gap(self):
        study = spec(measured("covers"), samples=10, measurements="wing_l_m1")
        case = _case(self.plan, "cruise", study, {}, self.readings)
        drawing = self.plan.build("cruise", "nominal")
        pick = lambda c: next(f for f in c.features if f.effect == "controls_L.flap_hinge")
        self.assertEqual(pick(case).geometry, pick(drawing).geometry)
        self.assertEqual((pick(case).action, pick(drawing).action), ("unresolved", "unresolved"))

    def test_a_gauge_draw_moves_the_priced_record_and_never_the_gap(self):
        # One instrument serving a priced record and a gap record: the draw acts on the priced one only.
        data = self.readings.model_dump()
        data["records"]["flap_gap"]["instrument"] = "step_gauge"
        del data["instruments"]["gap_gauge"]
        shared = Measurements.model_validate(data)
        study = spec(gauge("step_gauge"), samples=10, measurements="wing_l_m1")
        drawing = self.plan.build("cruise", "nominal")
        pick = lambda c, effect: next(f for f in c.features if f.effect == effect)
        for actual in study.draws(shared)["g"][:3]:
            case = _case(self.plan, "cruise", study, {"g": actual}, shared)
            self.assertEqual(pick(case, "controls_L.flap_hinge"), pick(drawing, "controls_L.flap_hinge"))
            self.assertAlmostEqual(pick(case, "access_L.laps").geometry.signed_height_m,
                                   (shared.records["covers"].reduced() - actual) / 1e3, places=15)
        result = _results(self.plan, study, shared)
        self.assertEqual(len(result["samples"]), 30)


class WeightedResampling(unittest.TestCase):
    """An area travels with its reading, so a resample of an area-weighted record is weighted as the record is."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.readings = load_measurements(READINGS)

    def with_areas(self, areas):
        data = self.readings.model_dump()
        data["records"]["paint"] = dict(data["records"]["paint"], reduction="area_weighted_mean", areas=areas)
        return Measurements.model_validate(data)

    def test_draw_rule_is_written_out(self):
        m = self.with_areas([4, 1, 1, 2, 1, 3])
        paint = m.records["paint"]
        values, n = paint.values(), len(paint.readings)
        rng = Random(int.from_bytes(sha256(b"7:paint").digest()[:8], "big"))
        picks = [int(rng.random() * n) for _ in range(n)]
        expected = fsum(paint.areas[i] * values[i] for i in picks) / fsum(paint.areas[i] for i in picks)
        draws = spec(measured("paint", "paint"), samples=10, measurements="wing_l_m1").draws(m)["paint"]
        self.assertEqual(draws[0], expected)

    def test_equal_areas_draw_exactly_as_the_mean(self):
        study = spec(measured("paint", "paint"), samples=50, measurements="wing_l_m1")
        for area in (3.0, 0.1, 2.0):
            with self.subTest(area=area):
                self.assertEqual(study.draws(self.with_areas([area] * 6))["paint"], study.draws(self.readings)["paint"])

    def test_the_page_gives_the_effective_count(self):
        with TemporaryDirectory() as d:
            out, spec_file, readings = Path(d) / "out", Path(d) / "spec.json", Path(d) / "m.json"
            spec_file.write_text(spec(measured("paint"), samples=10, measurements="wing_l_m1").model_dump_json(),
                                 encoding="utf-8")
            readings.write_text(self.with_areas([4, 1, 1, 2, 1, 3]).model_dump_json(), encoding="utf-8")
            run(out, PLAN, spec_file, readings)
            self.assertEqual(verify(out), 30)
            self.assertIn("area_weighted_mean of 6 readings, effective 4.5", (out / "index.html").read_text(
                encoding="utf-8"))


def spread(record, low, high, apply="offset", name="s", shape="uniform", mode=None):
    d = dict(shape=shape, low=low, high=high, **({} if mode is None else {"mode": mode}))
    return {name: dict(kind="representativeness", record=record, apply=apply, distribution=d, source="t")}


class RepresentativenessSources(unittest.TestCase):
    """A stated spread for how far readings taken where access allowed may sit from the surface they stand for."""

    @classmethod
    def setUpClass(cls):
        cls.plan = load_inventory(PLAN)
        cls.readings = load_measurements(READINGS)

    def geometry(self, study, values, m=None):
        case = _case(self.plan, "cruise", study, values, m or self.readings)
        return {f.effect: f.geometry for f in case.features if f.action != "comparison"}

    def test_a_draw_moves_the_reduced_value(self):
        covers, paint = self.readings.records["covers"], self.readings.records["paint"]
        offset = spec(spread("covers", -0.05, 0.05), samples=10, measurements="wing_l_m1")
        factor = spec(spread("paint", 0.8, 1.25, "factor"), samples=10, measurements="wing_l_m1")
        for draw in offset.draws(self.readings)["s"][:3]:
            g = self.geometry(offset, {"s": draw})
            self.assertAlmostEqual(g["access_L.laps"].signed_height_m, (covers.reduced() + draw) / 1e3, places=15)
            # Every other record keeps its as-built value.
            self.assertEqual(g["wing_L.finish"].ks_m, paint.reduced() / 1e6)
        for draw in factor.draws(self.readings)["s"][:3]:
            self.assertAlmostEqual(self.geometry(factor, {"s": draw})["wing_L.finish"].ks_m,
                                   paint.reduced() * draw / 1e6, places=15)

    def test_it_composes_after_the_resample_and_the_bias(self):
        sources = {**measured("paint"), **gauge("profilometer"), **spread("paint", 0.8, 1.25, "factor")}
        study = spec(sources, samples=10, measurements="wing_l_m1")
        draws, bias = study.draws(self.readings), self.readings.instruments["profilometer"].bias
        for i in range(3):
            got = self.geometry(study, {k: v[i] for k, v in draws.items()})["wing_L.finish"].ks_m
            self.assertAlmostEqual(got, bias.redraw(draws["m"][i], draws["g"][i]) * draws["s"][i] / 1e6, places=15)
        result = _results(self.plan, study, self.readings)
        self.assertEqual([r["set"] for r in result["summary"]][:5],
                         ["measured", "representativeness", "gauge", "m", "g"])
        self.assertGreater(stats(result, "representativeness")["sd_counts"], 0)

    def test_a_spread_the_readings_cannot_show(self):
        """Identical readings resample to nothing; the stated spread still moves the value."""
        data = self.readings.model_dump()
        data["records"] = {"covers": dict(data["records"]["covers"], readings=[0.55] * 5)}
        same = Measurements.model_validate(data)
        study = spec({**measured("covers"), **spread("covers", -0.05, 0.05)}, samples=40, measurements="wing_l_m1")
        result = _results(self.plan, study, same)
        self.assertEqual(stats(result, "measured")["variance_counts2"], 0)
        self.assertGreater(stats(result, "representativeness")["variance_counts2"], 0)
        self.assertEqual(stats(result, "all")["variance_counts2"], stats(result, "representativeness")["variance_counts2"])

    def test_statements_are_checked(self):
        def refuse(sources, message, m=None):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                _results(self.plan, spec(sources, samples=10, measurements="wing_l_m1"), m or self.readings)

        refuse(spread("absent", -0.05, 0.05), "no record absent")
        refuse(spread("flap_gap", -0.5, 0.5), "flap_gap: controls_L.flap_hinge width_mm is checked against its "
                                               "limits, not priced")
        # The covers reduce to 0.5308; their smallest reading is 0.44 mm, and the gauge may take 0.02 mm more off.
        # Alone, the reduced value stays positive.
        _results(self.plan, spec(spread("covers", -0.45, 0.05), samples=10, measurements="wing_l_m1"), self.readings)
        refuse({**measured("covers"), **spread("covers", -0.45, 0.05)},
               "s: access_L.laps signed_height_mm 0.44 would reach -0.01 at the end of the representativeness range")
        refuse({**gauge("step_gauge"), **spread("covers", -0.52, 0.05)}, "would reach")
        refuse(spread("paint", -0.1, 1.2, "factor"), "would reach")
        # Listed first, beside a gauge on an instrument without a bias: the gauge's own refusal, not a crash.
        bare = Measurements.model_validate({**self.readings.model_dump(), "instruments": {
            **self.readings.model_dump()["instruments"], "step_gauge": dict(description="t")}})
        refuse({**spread("covers", -0.05, 0.05), **gauge("step_gauge")}, "states no calibrated bias", bare)
        for sources, message in ((spread("covers", 0.01, 0.05), "must contain 0"),
                                 (spread("paint", 1.1, 1.2, "factor"), "must contain 1"),
                                 ({"representativeness": dict(rings(.7, .9))}, "may not be"),
                                 ({**spread("covers", -0.05, 0.05), **spread("covers", -0.05, 0.05, name="t")},
                                  "repeats a target"),
                                 (dict(s=dict(spread("covers", -0.05, 0.05)["s"],
                                              distribution=dict(shape="empirical", values=[-0.05, 0.05]))),
                                  "shape")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                spec(sources, measurements="wing_l_m1")
        with self.assertRaisesRegex(ValueError, "needs the id of its measurement file"):
            spec(spread("covers", -0.05, 0.05))

    def test_a_saved_study_replays(self):
        with TemporaryDirectory() as d:
            out, spec_file = Path(d) / "out", Path(d) / "spec.json"
            study = spec({**measured("paint"), **spread("paint", 0.9, 1.1, "factor")}, samples=10,
                         measurements="wing_l_m1")
            spec_file.write_text(study.model_dump_json(), encoding="utf-8")
            run(out, PLAN, spec_file, READINGS)
            self.assertEqual(verify(out), 50)       # measured, representativeness, m, s and all, 10 each
            self.assertIn("representativeness", (out / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
