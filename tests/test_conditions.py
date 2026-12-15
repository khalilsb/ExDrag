"""Typed flight conditions: derived state, consistency with the case, matching and the frozen mission matrix."""
from contextlib import redirect_stdout
import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from exdrag import Case, compare_saved, evaluate, load_case, write_results
from exdrag.cli import main
from exdrag.conditions import OperatingPoint
from exdrag.matching import require_matched
from exdrag.studies.inventory import summarize
from exdrag.studies.plan import Inventory, load_inventory

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL = ["mass_kg", "lift_over_weight", "reference_length_m", "elevator_deg", "trim_reference",
            "power_per_prop_W", "prop_rpm", "cooling_schedule"]


def point(**fields):
    return OperatingPoint(**{**dict(altitude_ft=24000, ktas=289, source="test"), **fields})


class Conditions(unittest.TestCase):
    def test_undeclared_values_stay_null(self):
        bare = point()
        self.assertEqual(bare.undeclared(), OPTIONAL)
        state = bare.derived(54.5)
        self.assertEqual([k for k, v in state.items() if v is None], ["lift_N", "CL", "Re_ref"])
        # Zero power and neutral elevator are declared values.
        self.assertNotIn("power_per_prop_W", point(power_per_prop_W=0).undeclared())
        self.assertNotIn("elevator_deg", point(elevator_deg=0).undeclared())

    def test_hot_day_at_fixed_pressure_altitude(self):
        cold, hot = point().flow(), point(isa_offset_K=20).flow()
        standard = 288.15 - .0065*24000*.3048
        ratio = standard/(standard+20)
        self.assertAlmostEqual(hot["rho"]/cold["rho"], ratio)
        self.assertAlmostEqual(hot["q"]/cold["q"], ratio)
        self.assertAlmostEqual(hot["mach"]/cold["mach"], ratio**.5)
        self.assertGreater(hot["mu"], cold["mu"])

    def test_case_must_agree_with_declared_condition(self):
        data = load_case(ROOT/"cases/atr42_600.yaml").model_dump()
        for part, field, value in (("case", "q_inf_Pa", 6300.0), ("case", "V_inf_m_s", 149.0)):
            changed = {**data, part: {**data[part], field: value}}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, f"{field}.*disagrees"):
                Case.model_validate(changed)
        data["study"]["operating_point"]["altitude_ft"] = 23000.0
        with self.assertRaisesRegex(ValueError, "disagrees with study.operating_point"):
            Case.model_validate(data)

    def test_text_condition_is_rejected(self):
        data = load_case(ROOT/"cases/atr42_600.yaml").model_dump()
        data["study"]["operating_point"] = "FL240, 289 KTAS"
        with self.assertRaisesRegex(ValueError, "operating_point"):
            Case.model_validate(data)

    def test_mismatch_names_values_and_undeclared_state(self):
        a = load_inventory(ROOT/"cases/atr42_inventory.yaml").build("cruise", "nominal")
        b = a.model_copy(deep=True)
        b.study.operating_point.power_per_prop_W = None
        b.study.operating_point.elevator_deg = 2.0
        with self.assertRaises(ValueError) as caught:
            require_matched(a, b, ("operating_point",))
        self.assertIn("elevator_deg (0.0 / 2.0)", str(caught.exception))
        self.assertIn("power_per_prop_W (1100000.0 / undeclared)", str(caught.exception))

    def test_plan_requires_complete_points(self):
        data = load_inventory(ROOT/"cases/atr42_inventory.yaml").model_dump()
        data["points"]["climb"]["prop_rpm"] = None
        with self.assertRaisesRegex(ValueError, "Declare prop_rpm for operating point climb"):
            Inventory.model_validate(data)

    def test_report_and_comparison_list_undeclared_conditions(self):
        case = load_case(ROOT/"cases/atr42_600.yaml")
        result = evaluate(case)
        missing = [name for name in OPTIONAL if name not in ("mass_kg", "lift_over_weight")]
        self.assertEqual(result["undeclared_conditions"], missing)
        self.assertAlmostEqual(result["flight_state"]["CL"], 17670*9.80665/(54.5*6284.26786062))
        with TemporaryDirectory() as folder:
            write_results(case, result, Path(folder)/"a")
            html = (Path(folder)/"a/summary.html").read_text(encoding="utf-8")
            self.assertIn("24,000 ft ISA · 289 KTAS · Mach 0.478", html)
            self.assertIn("Undeclared flight conditions — reference_length_m", html)
            runs = [str(Path(folder)/"a")]*2
            self.assertEqual(compare_saved(*runs)["undeclared_conditions"], missing)
            with redirect_stdout(StringIO()) as text:
                main(["--compare", *runs])
            self.assertIn("Not checked, undeclared in both runs", text.getvalue())

    def test_source_note_does_not_block_a_match(self):
        a = load_inventory(ROOT/"cases/atr42_inventory.yaml").build("cruise", "nominal")
        b = a.model_copy(deep=True)
        b.study.operating_point.source = "Condition table revision B"
        require_matched(a, b, ("operating_point",))

    def test_ground_state_keeps_scope_and_null_counts(self):
        data = load_case(ROOT/"cases/regional_cruise.yaml").model_dump()
        data["study"] = dict(configuration="Ground run", geometry_revision="A",
                             operating_point=dict(altitude_ft=0, ktas=0, source="Static cooling test"),
                             flow_reference="Static", scope_reference="S1",
                             expected_effects=["cooling_stream", "absent_item"])
        data["case"].update(q_inf_Pa=0.0, V_inf_m_s=0.0)
        data["features"] = [f for f in data["features"] if f["geometry"]["type"] == "cooling_stream"]
        data["features"][0]["effect"] = "cooling_stream"
        result = evaluate(Case.model_validate(data))
        self.assertIsNone(result["flight_state"]["CL"])
        self.assertEqual(result["flight_state"]["mach"], 0)
        self.assertEqual(result["missing_effects"], ["absent_item"])
        row = result["rows"][0]
        self.assertIsNotNone(row["force_N"])
        self.assertIsNone(row["counts"])

    def test_case_without_study_has_no_flight_state(self):
        result = evaluate(load_case(ROOT/"cases/example_case.yaml"))
        self.assertIsNone(result["flight_state"])
        self.assertEqual(result["undeclared_conditions"], [])

    def test_frozen_mission_matrix(self):
        """Replay all nine points of the ATR-scale plan against archived values."""
        with (ROOT/"sample_outputs/atr42_inventory/matrix.csv").open(encoding="utf-8-sig", newline="") as stream:
            frozen = list(csv.DictReader(stream))
        fresh = [row for row, *_ in summarize(load_inventory(ROOT/"cases/atr42_inventory.yaml"))]
        self.assertEqual(len(frozen), 9)
        self.assertEqual([r["case_id"] for r in frozen], [r["case_id"] for r in fresh])
        for old, new in zip(frozen, fresh):
            for field in ("q_Pa", "mach", "CL", "Re_ref", "subtotal_N", "subtotal_counts", "change_counts"):
                with self.subTest(case=new["case_id"], field=field):
                    self.assertAlmostEqual(float(old[field]), new[field], delta=abs(new[field])*1e-9 + 1e-12)
            for field in ("evaluated", "unresolved", "missing"):
                self.assertEqual(int(old[field]), new[field])


if __name__ == "__main__":
    unittest.main()
