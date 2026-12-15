"""Independent arithmetic, isolation, interaction and replay checks."""
import csv
from math import fsum
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag.studies.plan import load_inventory, Tolerance
from exdrag.studies.ranking import analyze, expand_plan
from exdrag.studies.inventory import summarize
from exdrag.studies.sensitivity import render, run, verify

INPUT = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"


def cruise_plan(*groups):
    plan = load_inventory(INPUT)
    plan.points = {"cruise": plan.points["cruise"]}
    plan.tolerances = {g: plan.tolerances[g] for g in groups}
    plan.scenarios = {"nominal": {}}
    return plan


class SensitivityTests(unittest.TestCase):
    def test_full_study_isolation_order_and_reconciliation(self):
        plan = load_inventory(INPUT)
        original = plan.model_dump()
        batch = list(summarize(expand_plan(plan)))
        rankings, checks = analyze(plan, batch)
        self.assertEqual(plan.model_dump(), original)
        self.assertEqual((len(batch), len(rankings), len(checks)), (45, 18, 6))
        samples = {s["case_id"]: (s, changes) for s, changes, _, _ in batch}
        for phase in plan.points:
            rows = [r for r in rankings if r["phase"] == phase]
            self.assertEqual([r["rank"] for r in rows], list(range(1, 7)))
            self.assertEqual([r["group"] for r in rows],
                             ["cowl_finish", "rings", "covers", "doors", "cowl_joints", "tail_panels"])
            # Every finish patch sits below ks+ 5 at all three tolerance limits, so critical onset
            # removes the finish range and only the finish group changes.
            self.assertEqual([r["critical_onset_rank"] for r in rows], [6, 1, 2, 3, 4, 5])
            self.assertEqual([r["regime_dependent"] for r in rows], [True] + [False]*5)
            for row in rows:
                nominal, _ = samples[row["reference_id"]]
                for level in ("low", "high"):
                    run_row, deltas = samples[row[level+"_case_id"]]
                    self.assertEqual(run_row["phase"], phase)
                    self.assertEqual(run_row["input_sha256"], row[level+"_sha256"])
                    self.assertEqual({d["effect"] for d in deltas if d["delta_N"]},
                                     set(plan.tolerances[row["group"]].effects))
                    self.assertEqual(sum(d["delta_counts"] is None for d in deltas), 52)
                    self.assertEqual((row["unresolved"], row["missing"]), (50, 0))
                    self.assertAlmostEqual(row[level+"_delta_counts"],
                                           run_row["subtotal_counts"] - nominal["subtotal_counts"])
                    self.assertAlmostEqual(row[level+"_delta_N"],
                                           row[level+"_delta_counts"]*nominal["q_Pa"]*54.5/1e4)
        for check in checks:
            self.assertEqual(check["status"], "additive")
            self.assertFalse(check["shared_effects"])
            self.assertAlmostEqual(check["residual_counts"], 0)
            self.assertAlmostEqual(check["residual_N"], 0)
        cruise = next(r for r in rankings if r["phase"] == "cruise" and r["group"] == "cowl_finish")
        self.assertEqual(cruise["unit"], "um")
        self.assertAlmostEqual(cruise["range_counts"], .21448886578517673)
        self.assertAlmostEqual(cruise["low_counts_per_unit"], -.0782182411358 / -5)
        self.assertAlmostEqual(cruise["high_counts_per_unit"], .1362706246494 / 10)

    def test_ring_hand_calculation_and_collapsed_lower_limit(self):
        plan = cruise_plan("rings")
        plan.tolerances["rings"].low = .8
        rows, checks = analyze(plan, summarize(expand_plan(plan)))
        self.assertFalse(checks)
        row = rows[0]
        self.assertIsNone(row["low_counts_per_unit"])
        self.assertEqual(row["low_delta_N"], 0)
        # Four 5 m laps on a 45 mm historical layer, Fig. 10c, freestream edge.
        def counts(h):
            return 4*5*h*.4*.75*(h/.045)**(1/3)*1e4/54.5
        difference = counts(.001) - counts(.0008)
        self.assertAlmostEqual(row["range_counts"], difference)
        self.assertAlmostEqual(row["high_counts_per_unit"], difference/.2)

    def test_interaction_is_retained_for_shared_effect(self):
        plan = cruise_plan("rings")
        plan.tolerances["run_length"] = Tolerance(
            effects=["body.rings"], dimension="length_mm", low=4500, nominal=5000, high=5500,
            inspection_station="Test ring length", drawing_revision="Synthetic")
        plan.scenarios["mixed"] = {"rings": "high", "run_length": "low"}
        rows, checks = analyze(plan, summarize(expand_plan(plan)))
        height = next(r for r in rows if r["group"] == "rings")
        self.assertTrue(checks[0]["shared_effects"])
        self.assertEqual(checks[0]["status"], "interaction")
        self.assertAlmostEqual(checks[0]["residual_counts"], -.1*height["high_delta_counts"])

    def test_tied_groups_and_long_names(self):
        plan = cruise_plan("doors")
        left = plan.tolerances.pop("doors")
        right = left.model_copy(deep=True)
        left.effects, right.effects = ["door_L.leading_edge"], ["door_R.leading_edge"]
        plan.tolerances = {"right": right, "left_"+"a"*26: left}
        rows, _ = analyze(plan, summarize(expand_plan(plan)))
        self.assertEqual([r["rank"] for r in rows], [1, 1])
        self.assertTrue(rows[0]["group"].startswith("left"))
        self.assertNotEqual(rows[0]["high_case_id"], rows[1]["high_case_id"])

    def test_reject_invalid_or_unmatched_study(self):
        plan = cruise_plan("rings")
        plan.scenarios["only_rings_low"] = {"rings": "high"}
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            expand_plan(plan)
        plan.scenarios.pop("only_rings_low")
        batch = list(summarize(expand_plan(plan)))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            analyze(plan, batch[:-1])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            analyze(plan, batch+batch[:1])
        plan.points["cruise"].elevator_deg += 1
        with self.assertRaisesRegex(ValueError, "mismatched"):
            analyze(plan, batch)

    def test_bad_limit_rejected_before_output(self):
        plan = cruise_plan("rings")
        plan.tolerances["rings"].high = 50
        with TemporaryDirectory() as d:
            src, out = Path(d)/"plan.json", Path(d)/"run"
            src.write_text(plan.model_dump_json(), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "body.rings"):
                run(out, src)
            self.assertFalse(out.exists())

    def test_non_target_or_unexplained_changes_block_ranking(self):
        plan = cruise_plan("doors")
        plan.scenarios["upper"] = {"doors": "high"}
        batch = list(summarize(expand_plan(plan)))
        reports = {s["scenario"]: (s, rows) for s, rows, _, _ in batch}
        reports["upper"][0]["change_counts"] += .1
        with self.assertRaisesRegex(ValueError, "do not reconcile"):
            analyze(plan, batch)
        rows = reports["only_doors_low"][1]
        next(r for r in rows if r["effect"] == "body.rings")["delta_N"] = 1
        with self.assertRaisesRegex(ValueError, "Unexpected change"):
            analyze(plan, batch)

    def test_saved_study_replay_links_and_tamper_detection(self):
        plan = cruise_plan("doors")
        plan.scenarios["upper"] = {"doors": "high"}
        plan.tolerances["doors"].inspection_station = "<test & fixture>"
        with TemporaryDirectory() as d:
            src, out = Path(d)/"plan.json", Path(d)/"run"
            src.write_text(plan.model_dump_json(), encoding="utf-8")
            result = run(out, src)
            self.assertEqual(verify(out), 4)
            self.assertEqual(json.loads((out/"sensitivity.json").read_bytes()), result)
            with (out/"rankings.csv").open(encoding="utf-8-sig", newline="") as stream:
                row = next(csv.DictReader(stream))
            page = (out/"index.html").read_text(encoding="utf-8")
            self.assertIn("&lt;test &amp; fixture&gt;", page)
            for key in ("low_case_id", "high_case_id", "reference_id"):
                path = f"runs/{row[key]}/summary.html"
                self.assertIn(path, page)
                self.assertTrue((out/path).is_file())
            (out/"rankings.csv").write_text("edited", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "rankings.csv"):
                verify(out)


class CriticalOnsetTests(unittest.TestCase):
    """The critical-onset closure is a comparison beside the priced rough-wall result, never inside it."""

    def test_alternative_never_enters_a_priced_subtotal(self):
        plan = cruise_plan("cowl_finish")
        batch = {s["scenario"]: (s, result) for s, _, _, result in summarize(expand_plan(plan))}
        _, result = batch["nominal"]
        active = [r for r in result["rows"] if r["action"] == "add" and r["force_N"] is not None]
        rough = [r for r in active if r["geometry"] == "rough_wall"]
        self.assertEqual(len(rough), 6)
        self.assertEqual(result["evaluated_subtotal"]["force_N"], fsum(r["force_N"] for r in active))
        for row in rough:
            self.assertGreater(row["force_N"], 0)
            self.assertEqual((row["critical_onset_force_N"], row["critical_onset_counts"]), (0, 0))
            self.assertIn("hydraulically smooth, zero.", row["note"])
        others = [r for r in result["rows"] if r["geometry"] != "rough_wall"]
        self.assertTrue(all(r["critical_onset_force_N"] is None for r in others))
        self.assertAlmostEqual(result["critical_onset_subtotal"]["force_N"],
                               result["evaluated_subtotal"]["force_N"] - fsum(r["force_N"] for r in rough))
        rows, _ = analyze(plan, summarize(expand_plan(plan)))
        self.assertEqual(rows[0]["critical_onset_range_counts"], 0)
        self.assertGreater(rows[0]["range_counts"], .2)
        self.assertIs(rows[0]["regime_dependent"], True)
        self.assertEqual((rows[0]["rank"], rows[0]["critical_onset_rank"]), (1, 1))

    def test_above_onset_the_alternative_is_unavailable(self):
        # Smooth-wall ks+ on the cowl is 4.04 at 20 um and about 6.1 at 30 um.
        plan = cruise_plan("cowl_finish", "rings")
        plan.tolerances["cowl_finish"].high = 30
        batch = list(summarize(expand_plan(plan)))
        samples = {s["scenario"]: (s, result) for s, _, _, result in batch}
        sample, result = samples["only_cowl_finish_high"]
        cowl = [r for r in result["rows"] if r["effect"] in ("cowl_L.finish", "cowl_R.finish")]
        for row in cowl:
            self.assertIsNone(row["critical_onset_force_N"])
            self.assertIn("not available above onset", row["note"])
        self.assertIsNone(result["critical_onset_subtotal"])
        self.assertIsNone(sample["critical_onset_counts"])
        self.assertIsNotNone(result["evaluated_subtotal"])
        rows, _ = analyze(plan, batch)
        by_group = {r["group"]: r for r in rows}
        self.assertIsNone(by_group["cowl_finish"]["critical_onset_range_counts"])
        self.assertIsNone(by_group["cowl_finish"]["regime_dependent"])
        self.assertIs(by_group["rings"]["regime_dependent"], False)
        # One unavailable range leaves the whole phase without an alternative order.
        self.assertEqual([r["critical_onset_rank"] for r in rows], [None, None])
        self.assertEqual([r["rank"] for r in rows], [1, 2])
        page = render(plan, batch, rows, [])
        self.assertIn("not available above onset for: cowl finish.", page)
        self.assertNotIn("Regime-dependent", page)

    def test_baseline_above_onset_leaves_no_alternative(self):
        # A rough baseline cannot be compared with a hydraulically smooth wall either.
        plan = cruise_plan("cowl_finish")
        for assembly in plan.assemblies.values():
            for feature in assembly.features:
                if feature.effect == "finish" and feature.station == "cowl":
                    feature.geometry.baseline_ks_m = 30e-6
        batch = {s["scenario"]: result for s, _, _, result in summarize(expand_plan(plan))}
        cowl = [r for r in batch["nominal"]["rows"] if r["effect"] == "cowl_L.finish"][0]
        self.assertLess(cowl["force_N"], 0)
        self.assertIsNone(cowl["critical_onset_force_N"])
        self.assertIsNone(batch["nominal"]["critical_onset_subtotal"])
