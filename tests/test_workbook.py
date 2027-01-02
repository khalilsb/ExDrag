"""Input tables: the example imports to the YAML plan, and every unreadable cell is refused by sheet, row and column."""
from contextlib import redirect_stderr, redirect_stdout
import csv
import datetime
import importlib.util
from io import StringIO
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from exdrag.accounting import evaluate
from exdrag.provenance import digest
from exdrag.studies.cli import main
from exdrag.studies.plan import BuildError, Inventory, load_inventory
from exdrag.studies import workbook
from exdrag.studies.workbook import GEOMETRY, UNITS, import_plan, read_plan, write_template

CASES = Path(__file__).resolve().parents[1] / "cases"
TABLES = CASES / "atr42_inventory_tables"
EXCEL = importlib.util.find_spec("openpyxl") is not None


def read_sheet(folder, name):
    with (folder / f"{name}.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    return [dict(zip(rows[0], cells)) for cells in rows[1:]]


def write_sheet(folder, name, rows):
    headings = list(dict.fromkeys(k for row in rows for k in row))
    with (folder / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, headings, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def example(folder):
    """A copy of the example tables to break."""
    copy = Path(folder) / "tables"
    shutil.copytree(TABLES, copy)
    return copy


def as_workbook(folder, path):
    """The CSV tables as Excel would hold them: numbers and TRUE/FALSE as such, everything else as text."""
    import openpyxl
    book = openpyxl.Workbook()
    book.remove(book.active)
    for file in sorted(folder.glob("*.csv")):
        with file.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.reader(stream))
        sheet = book.create_sheet(file.stem)
        sheet.append(rows[0])
        for cells in rows[1:]:
            typed = []
            for heading, text in zip(rows[0], cells):
                if file.stem == "Aircraft" and heading == "value":
                    kind = workbook.AIRCRAFT[cells[0]]
                else:
                    kind = workbook._kind(file.stem, heading)
                if not text:
                    typed.append(None)
                elif kind in ("number", "integer"):
                    typed.append(float(text))
                elif kind == "boolean":
                    typed.append(text.upper() == "TRUE")
                else:
                    typed.append(text)
            sheet.append(typed)
    book.save(path)
    return path


def lines(source):
    try:
        read_plan(source)
    except BuildError as exc:
        return exc.lines
    raise AssertionError("The tables were accepted")


EDGE = dict(signed_height_mm="0.5", length_m="1", edge_to_flow_deg="90")
GROOVE = dict(width_mm="5", depth_mm="2", length_m="1", edge_to_flow_deg="90", blind="TRUE", flush="TRUE",
              section="rectangular")
EVERY_TYPE = {
    "plain_lap": dict(EDGE, profile="outside"),
    "forward_joint": dict(EDGE, shape="fig10c"),
    "sheet_joint": dict(EDGE, sketch="c", matched_profile="TRUE"),
    "groove": GROOVE,
    "groove_curve": dict(GROOVE, width_over_delta="0.2", matched_conditions="true", source="synthetic"),
    "groove_range": GROOVE,
    "cavity": dict(depth_mm="2", diameter_mm="6"),
    "cavity_curve": dict(depth_mm="2", diameter_mm="6", diameter_over_delta="0.3", matched_conditions="TRUE",
                         source="synthetic"),
    "brazier_head": dict(height_mm="2.1", frontal_area_mm2="4"),
    "step_curve": dict(EDGE, facing="forward", source="synthetic", matched_conditions="TRUE"),
    "finish_patch": dict(area_m2="1", cf_baseline="0.002", cf_actual="0.003", source="synthetic"),
    "rough_wall": dict(area_m2="1", ks_um="8", baseline_ks_um="0", source="synthetic"),
    "transition_strip": dict(area_m2="1", clean_xc="0.5", delta_cf="0.002", source="synthetic"),
    "wall_body": dict(shape="square_plate", height_mm="5"),
    "rod": dict(diameter_mm="6", length_m="0.3", axis_to_flow_deg="90"),
    "dome": dict(diameter_mm="100", height_mm="30"),
    "blister": dict(length_m="0.2", width_mm="50", height_mm="30"),
    "strut": dict(chord_mm="200", thickness_mm="24", height_mm="250", build="smooth"),
    "sharp_strip": dict(height_mm="4", length_m="0.5", edge_to_flow_deg="90", section="square"),
    "vent_pipe": dict(diameter_mm="20", height_mm="60", section="round", end="square", axis_to_flow_deg="90"),
    "axial_body": dict(diameter_mm="25", length_m="0.25", nose_length_mm="50", base_diameter_mm="25"),
    "cooling_stream": dict(circuit_id="c1", mdot_kg_s="0.1", V_exit_x_m_s="50", exit_area_m2="0.01",
                           exit_normal_x="1", p_exit_minus_ambient_Pa="0", uniform_capture="TRUE",
                           source="synthetic"),
    "installed_area": dict(delta_drag_area_m2="-0.001", source="synthetic"),
    "unmodeled": dict(reason="Not surveyed"),
}
CURVES = {"groove_curve": "depth_over_width", "cavity_curve": "depth_over_diameter", "step_curve": "h_over_delta"}


def every_type(folder):
    tables = example(folder)
    (tables / "Tolerances.csv").unlink()
    features = [dict(assembly="all", zone="wing", instances="one; two", id=kind, effect=kind, type=kind, count="2",
                     station="wing", action="add", **fields) for kind, fields in EVERY_TYPE.items()]
    features[0].update(covers="extra; more", evidence="Synthetic", method="stated_method")
    features[1].update(action="comparison", owner="exdrag")
    write_sheet(tables, "Features", features)
    curves = [{"assembly": "all", "id": kind, column: x, "cd_edge": cd}
              for kind, column in CURVES.items() for x, cd in (("0.1", "0.01"), ("0.2", "0.03"))]
    curves += [dict(assembly="all", id="transition_strip", trip_xc=xc, trip_span_low=low, trip_span_high=high)
               for xc, low, high in (("0.1", "0", "0.2"), ("0.3", "0.5", "0.6"))]
    write_sheet(tables, "Curves", curves)
    return tables


class Example(unittest.TestCase):
    def test_example_tables_give_the_yaml_plan_and_its_ledgers(self):
        data, hashes = read_plan(TABLES)
        imported, stated = Inventory.model_validate(data), load_inventory(CASES / "atr42_inventory.yaml")
        self.assertEqual(imported.model_dump_json(), stated.model_dump_json())   # same values in the same order
        for phase in stated.points:
            for scenario in stated.scenarios:
                with self.subTest(phase=phase, scenario=scenario):
                    self.assertEqual(evaluate(imported.build(phase, scenario))["rows"],
                                     evaluate(stated.build(phase, scenario))["rows"])
        self.assertEqual(hashes["Features.csv"], digest((TABLES / "Features.csv").read_bytes()))

    def test_every_geometry_type_and_curve_is_entered(self):
        self.assertEqual(set(EVERY_TYPE), set(GEOMETRY))
        with TemporaryDirectory() as folder:
            data, _ = read_plan(every_type(folder))
        rows = {f["id"]: f for f in data["assemblies"]["all"]["features"]}
        self.assertEqual({f["geometry"]["type"] for f in rows.values()}, set(GEOMETRY))
        self.assertEqual(rows["brazier_head"]["geometry"], dict(type="brazier_head", height_m=0.0021,
                                                               frontal_area_m2=0.000004))
        self.assertEqual(rows["rough_wall"]["geometry"]["ks_m"], 0.000008)
        self.assertEqual(rows["rough_wall"]["geometry"]["baseline_ks_m"], 0.0)   # a stated zero is kept
        self.assertEqual(rows["step_curve"]["geometry"]["h_over_delta"], [0.1, 0.2])
        self.assertEqual(rows["step_curve"]["geometry"]["cd_edge"], [0.01, 0.03])
        self.assertEqual(rows["transition_strip"]["geometry"]["trips"],
                         [dict(xc=0.1, span=[0.0, 0.2]), dict(xc=0.3, span=[0.5, 0.6])])
        self.assertEqual(rows["plain_lap"]["covers"], ["extra", "more"])
        self.assertEqual(rows["plain_lap"]["count"], 2)
        self.assertEqual(data["assemblies"]["all"]["instances"], ["one", "two"])
        self.assertNotIn("scenarios", data)
        self.assertNotIn("tolerances", data)

    def test_every_dimension_states_its_unit(self):
        kept = {"length_m", "area_m2", "exit_area_m2", "delta_drag_area_m2"}
        dimensions = {f for model in GEOMETRY.values() for f in model.model_fields if f.endswith(("_m", "_m2"))}
        self.assertEqual(dimensions, kept | UNITS.keys(), "Choose the table unit of a new dimension")

    def test_a_scenario_column_that_selects_nothing_is_ignored(self):
        with TemporaryDirectory() as folder:
            tables = example(folder)
            rows = read_sheet(tables, "Tolerances")
            for row in rows:
                row["scenario.low"] = ""
            write_sheet(tables, "Tolerances", rows)
            self.assertEqual(list(read_plan(tables)[0]["scenarios"]), ["nominal", "high"])


class Guide(unittest.TestCase):
    def test_the_guide_maps_every_survey_family_to_real_geometry_types(self):
        guide = (CASES.parent / "docs" / "guide" / "aircraft-inventory.md").read_text(encoding="utf-8")
        table = guide.split("| Survey `family` |")[1].split("\n\n")[0].splitlines()[2:]
        rows = [line.split("|")[1:-1] for line in table]
        with (CASES / "Feature_Survey.csv").open(newline="", encoding="utf-8-sig") as stream:
            families = {row["family"] for row in csv.DictReader(stream)}
        self.assertEqual({cells[0].strip(" `") for cells in rows}, families)
        named = {name for cells in rows for name in re.findall(r"`(\w+)`", cells[1])}
        self.assertLessEqual(named, set(GEOMETRY))


class Refusals(unittest.TestCase):
    def test_csv_cells_are_refused_by_sheet_row_and_column(self):
        with TemporaryDirectory() as folder:
            tables = example(folder)
            features = read_sheet(tables, "Features")
            features[0]["signed_height_mm"] = "0,6"
            features[0]["length_m"] = "=A1"
            features[1]["zone"] = "tail"
            write_sheet(tables, "Features", features)
            stations = read_sheet(tables, "Stations")
            write_sheet(tables, "Stations", stations + stations[:1])
            write_sheet(tables, "Curves", [dict(assembly="door", id="none", cd_edge="0.1")])
            (tables / "Tolerance.csv").write_text("name\n", encoding="utf-8")
            found = lines(tables)
        for line in ("Features row 2, signed_height_mm: '0,6' is not a number with a decimal point",
                     "Features row 2, length_m: holds a formula; enter the value itself",
                     "Features row 3, zone: differs from an earlier row of assembly door",
                     "Stations row 6, station: barrel is used on an earlier row",
                     "Curves row 2, id: no feature none in assembly door"):
            self.assertIn(line, found)
        self.assertTrue(found[0].startswith("Tolerance: not a sheet of the tables"), found[0])
        self.assertEqual(len(found), 6)   # a cell already refused is not reported again as missing

    def test_plan_rules_name_the_cell(self):
        with TemporaryDirectory() as folder:
            tables = example(folder)
            features = read_sheet(tables, "Features")
            features[0]["signed_height_mm"] = ""
            features[1]["owner"] = ""
            features[2]["action"] = "added"
            write_sheet(tables, "Features", features)
            aircraft = read_sheet(tables, "Aircraft")
            aircraft[7]["value"] = "-1"
            write_sheet(tables, "Aircraft", aircraft)
            found = "\n".join(lines(tables))
        self.assertIn("Features row 2, signed_height_mm: required; a blank is not zero", found)
        self.assertIn("Features row 3: State the owner of a row with action unresolved", found)
        self.assertIn("Features row 4, action: Input should be", found)
        self.assertIn("Aircraft row 9, S_ref_m2: Input should be greater than 0", found)

    def test_each_broken_plan_rule_is_its_own_error(self):
        with TemporaryDirectory() as folder:
            tables = example(folder)
            scope = read_sheet(tables, "Scope")
            write_sheet(tables, "Scope", scope + scope[:1])
            features = read_sheet(tables, "Features")
            next(r for r in features if r["assembly"] == "access_panel")["instances"] = "door_L; door_R"
            write_sheet(tables, "Features", features)
            self.assertEqual(lines(tables), ["Duplicate assembly instance", "Duplicate expected effect"])

    def test_an_empty_folder_names_the_missing_sheets(self):
        with TemporaryDirectory() as folder:
            found = lines(Path(folder))
        for name in ("Aircraft", "Points", "Features", "Scope"):
            self.assertIn(f"{name}: this sheet is missing", found)

    def test_without_openpyxl_a_workbook_is_refused_and_csv_still_reads(self):
        with patch.dict(sys.modules, {"openpyxl": None}):
            with self.assertRaisesRegex(ValueError, r"pip install exdrag\[excel\]"):
                read_plan(Path("plan.xlsx"))
            read_plan(TABLES)


@unittest.skipUnless(EXCEL, "openpyxl is an optional extra")
class Workbook(unittest.TestCase):
    def test_the_same_tables_as_a_workbook(self):
        with TemporaryDirectory() as folder:
            path = as_workbook(TABLES, Path(folder) / "aircraft.xlsx")
            data, hashes = read_plan(path)
            self.assertEqual(hashes, {"aircraft.xlsx": digest(path.read_bytes())})
        self.assertEqual(data, read_plan(TABLES)[0])

    def test_every_geometry_type_from_a_workbook(self):
        with TemporaryDirectory() as folder:
            tables = every_type(folder)
            self.assertEqual(read_plan(as_workbook(tables, Path(folder) / "all.xlsx"))[0], read_plan(tables)[0])

    def test_cells_excel_has_changed_are_refused(self):
        import openpyxl
        with TemporaryDirectory() as folder:
            path = as_workbook(TABLES, Path(folder) / "aircraft.xlsx")
            book = openpyxl.load_workbook(path)
            features = book["Features"]
            features.cell(1, features.max_column + 1, "width_mm")
            column = {cell.value: cell.column for cell in features[1]}
            for row, heading, value in ((2, "length_m", "=1+1"), (2, "signed_height_mm", "0.6"),
                                        (3, "effect", datetime.date(2026, 3, 1)), (4, "id", 7),
                                        (4, "count", 2.5), (5, "matched_profile", 1), (6, "width_mm", 3)):
                features.cell(row, column[heading]).value = value
            features.cell(1, features.max_column + 1, "colour")
            book.create_sheet("Notes")
            book.save(path)
            found = "\n".join(lines(path))
        for line in ("Features row 2, length_m: holds a formula",
                     "Features row 2, signed_height_mm: '0.6' is text where a number is required",
                     "Features row 3, effect: holds a date or time",
                     "Features row 4, id: 7 is a number where text is required",
                     "Features row 4, count: 2.5 is not a whole number",
                     "Features row 5, matched_profile: 1 is not TRUE or FALSE",
                     "Features row 6, width_mm: a sheet_joint row does not use this column",
                     "colour: not a column of this sheet",
                     "Notes: not a sheet of the tables"):
            self.assertIn(line, found)

    def test_a_damaged_workbook_is_refused(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "broken.xlsx"
            path.write_bytes(b"not a workbook")
            with self.assertRaisesRegex(ValueError, "cannot be read as an .xlsx workbook"):
                read_plan(path)

    def test_the_blank_workbook_has_only_known_headings(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "blank.xlsx"
            write_template(path)
            found = lines(path)
            with self.assertRaisesRegex(ValueError, "exists"):
                write_template(path)
        self.assertFalse([line for line in found if "column" in line or "sheet" in line], found)

    def test_the_blank_workbook_keeps_identifiers_as_text(self):
        import openpyxl
        with TemporaryDirectory() as folder:
            path = Path(folder) / "blank.xlsx"
            write_template(path)
            book = openpyxl.load_workbook(path)
        aircraft = {row[0].value: row[1].number_format for row in book["Aircraft"].iter_rows(min_row=2) if row[0].value}
        self.assertEqual(aircraft.pop("S_ref_m2"), "General")
        self.assertEqual(set(aircraft.values()), {"@"}, aircraft)


class Commands(unittest.TestCase):
    def run_command(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main([str(a) for a in args])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_import_writes_a_checked_plan_once(self):
        with TemporaryDirectory() as folder:
            out = Path(folder) / "plan"
            code, printed, _ = self.run_command("import", TABLES, "-o", out)
            self.assertEqual(code, 0, printed)
            self.assertIn("No errors", printed)
            record = json.loads((out / "import.json").read_bytes())
            self.assertEqual(record["plan_sha256"], digest((out / "plan.yaml").read_bytes()))
            self.assertEqual(record["source_sha256"]["Scope.csv"], digest((TABLES / "Scope.csv").read_bytes()))
            self.assertNotIn(b"\r", (out / "plan.yaml").read_bytes())
            self.assertIn(b"  door:\n    zone: fuselage\n    instances:\n", (out / "plan.yaml").read_bytes())
            self.assertEqual(load_inventory(out / "plan.yaml"), load_inventory(CASES / "atr42_inventory.yaml"))
            code, _, err = self.run_command("import", TABLES, "-o", out)
            self.assertEqual(code, 2)
            self.assertIn("exists", err)

    def test_a_plan_that_fails_its_check_is_not_written(self):
        with TemporaryDirectory() as folder:
            tables = example(folder)
            features = read_sheet(tables, "Features")
            features[0]["station"] = "nowhere"
            write_sheet(tables, "Features", features)
            out = Path(folder) / "plan"
            errors, _, _ = import_plan(tables, out)
            self.assertIn("door_L.edge references unknown station nowhere", errors)
            code, printed, _ = self.run_command("import", tables, "-o", out)
            self.assertEqual(code, 1, printed)
            self.assertFalse(out.exists())

    def test_blank_csv_tables_list_every_field(self):
        with TemporaryDirectory() as folder:
            blank = Path(folder) / "blank"
            code, printed, _ = self.run_command("template", "-o", blank)
            self.assertEqual(code, 0, printed)
            types = read_sheet(blank, "Types")
            headings = read_sheet(blank, "Aircraft")
            self.assertEqual([row["field"] for row in headings], list(workbook.AIRCRAFT))
            self.assertEqual({row["type"] for row in types}, set(GEOMETRY))
            columns = (blank / "Features.csv").read_text(encoding="utf-8").strip().split(",")
            for row in types:
                if not row["column"].startswith("Curves:"):
                    self.assertIn(row["column"], columns)
            found = lines(blank)
            self.assertFalse([line for line in found if "column" in line or "sheet" in line], found)
            code, _, err = self.run_command("template", "-o", blank)
            self.assertEqual(code, 2)
            self.assertIn("already holds", err)


if __name__ == "__main__":
    unittest.main()
