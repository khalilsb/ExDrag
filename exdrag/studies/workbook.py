"""Enter an inventory plan as tables: the sheets of an Excel workbook, or a folder of CSV files with the same names.

One description of the columns drives the reader, the blank template and its list of fields. A cell is read as the
plan field it fills requires, and nothing is guessed: a formula, a date, text for a number or a number for text is
refused with its sheet, row and column. A blank cell states nothing; it is never read as zero.
"""
import csv
import re
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
from typing import get_args

import yaml
from pydantic import ValidationError

from ..check import message
from ..conditions import OperatingPoint, Propeller
from ..provenance import digest, serialize
from ..schema import Geometry
from ..tables import NUMBER, read_records
from ..version import __version__
from .check import check_data
from .plan import BuildError, FlowProxy, Inventory, Tolerance

GEOMETRY = {get_args(model.model_fields["type"].annotation)[0]: model for model in get_args(get_args(Geometry)[0])}
# Geometry fields entered in a smaller unit than the SI field they fill: the heading and the decimal shift to SI.
UNITS = {"signed_height_m": ("signed_height_mm", -3), "height_m": ("height_mm", -3), "width_m": ("width_mm", -3),
         "depth_m": ("depth_mm", -3), "diameter_m": ("diameter_mm", -3), "ks_m": ("ks_um", -6),
         "rms_m": ("rms_um", -6), "baseline_ks_m": ("baseline_ks_um", -6),
         "frontal_area_m2": ("frontal_area_mm2", -6), "chord_m": ("chord_mm", -3), "thickness_m": ("thickness_mm", -3),
         "nose_length_m": ("nose_length_mm", -3), "base_diameter_m": ("base_diameter_mm", -3), "clearance_m": ("clearance_mm", -3)}
# Sheets that must be present, then the ones a plan may do without.
REQUIRED = ("Aircraft", "Points", "Features", "Scope")
SHEETS = (*REQUIRED, "Stations", "Tolerances", "Curves")
IGNORED = ("Types",)   # written by the template for reference
AIRCRAFT = {"id": "text", "configuration": "text", "applicability": "text", "geometry_revision": "text",
            "scope_reference": "text", "flow_reference": "text", "baseline_id": "text", "S_ref_m2": "number",
            "transition": "text", "embedded_effects": "list"}
CURVE_FIELDS = ("depth_over_width", "depth_over_diameter", "h_over_delta", "cd_edge")
TRIP_COLUMNS = ("trip_xc", "trip_span_low", "trip_span_high")


def _schema(model):
    """(kind, required, choices) of each field of a model, from its JSON schema."""
    schema = model.model_json_schema()
    required, fields = set(schema.get("required", ())), {}
    for name, stated in schema["properties"].items():
        value = next(v for v in stated.get("anyOf", [stated]) if v.get("type") != "null")
        choices = value.get("enum") or ([value["const"]] if "const" in value else None)
        kind = "text" if choices else value.get("type")
        if kind == "string":
            kind = "text"
        elif kind == "array":
            kind = "list" if value["items"].get("type") == "string" else "curve"
        fields[name] = kind, name in required, choices
    return fields


def _geometry_columns():
    """{heading: (field, kind, decimal shift)} of every geometry field that fits one cell."""
    columns = {}
    for model in GEOMETRY.values():
        for field, (kind, _, _) in _schema(model).items():
            if field != "type" and kind != "curve":
                heading, shift = UNITS.get(field, (field, 0))
                columns[heading] = field, kind, shift
    return columns


GEOMETRY_COLUMNS = _geometry_columns()
FIXED = {   # {sheet: {heading: kind}}
    "Aircraft": {"field": "text", "value": "any"},
    "Points": {"point": "text",
               **{name: kind for name, (kind, _, _) in _schema(OperatingPoint).items() if name != "propellers"}},
    "Stations": {"station": "text", **{name: kind for name, (kind, _, _) in _schema(FlowProxy).items()}},
    "Features": {"assembly": "text", "zone": "text", "instances": "list", "id": "text", "effect": "text",
                 "type": "text", "count": "integer", "station": "text", "action": "text", "owner": "text",
                 "evidence": "text", "covers": "list", "method": "text",
                 **{heading: kind for heading, (_, kind, _) in GEOMETRY_COLUMNS.items()}},
    "Scope": {"effect": "text"},
    "Tolerances": {"name": "text", **{name: kind for name, (kind, _, _) in _schema(Tolerance).items()}},
    "Curves": {"assembly": "text", "id": "text", **{name: "number" for name in (*CURVE_FIELDS, *TRIP_COLUMNS)}},
}
PROPELLER = re.compile(r"propellers\.([^.]+)\.(" + "|".join(Propeller.model_fields) + ")")


def _kind(sheet, heading):
    if heading in FIXED[sheet]:
        return FIXED[sheet][heading]
    if sheet == "Points" and PROPELLER.fullmatch(heading):
        return "number"
    if sheet == "Tolerances" and heading.startswith("scenario.") and len(heading) > len("scenario."):
        return "text"
    return None


class _Refused(str):
    """What is wrong with a cell that cannot be read at all."""


def _openpyxl():
    try:
        import openpyxl
    except ImportError:
        raise ValueError("An .xlsx workbook needs openpyxl: pip install exdrag[excel]. "
                         "A folder of CSV tables needs nothing more.") from None
    return openpyxl


def _cell_value(cell):
    if cell.data_type == "f":
        return _Refused("holds a formula; enter the value itself")
    if cell.data_type == "d":
        return _Refused("holds a date or time; Excel may have converted it, so format the cell as text and retype")
    if cell.data_type == "e":
        return _Refused(f"holds the error {cell.value}")
    return cell.value


def _workbook(path):
    """{sheet: [(row number, cells)]} of an .xlsx file and the hash of the bytes read."""
    openpyxl = _openpyxl()
    data = path.read_bytes()
    try:
        book = openpyxl.load_workbook(BytesIO(data), data_only=False)
    except Exception as exc:   # a damaged file raises whatever the zip or XML layer raises
        raise ValueError(f"{path.name} cannot be read as an .xlsx workbook: {exc}") from None
    sheets = {sheet.title: [(n, [_cell_value(c) for c in row]) for n, row in enumerate(sheet.iter_rows(), 1)]
              for sheet in book.worksheets}
    return sheets, {path.name: digest(data)}


def _folder(path):
    """The same from a folder of comma-separated UTF-8 files, one per sheet."""
    sheets, hashes = {}, {}
    for file in sorted(path.iterdir()):
        if file.suffix.lower() != ".csv":
            continue
        data = file.read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError(f"{file.name} is not UTF-8 text") from None
        rows = read_records(csv.reader(StringIO(text, newline="")), file.name, 0)
        sheets[file.stem] = [(n, [_Refused("holds a formula; enter the value itself") if c.startswith("=") else c
                                  for c in cells]) for n, cells in rows]
        hashes[file.name] = digest(data)
    return sheets, hashes


def _blank(value):
    return value is None or (isinstance(value, str) and not isinstance(value, _Refused) and not value.strip())


class _Reader:
    """Typed rows of the sheets, with every unreadable cell collected."""
    def __init__(self, sheets, text_only):
        self.text_only, self.errors, self.bad, self.rows, self.headings = text_only, [], set(), {}, {}
        for name in sheets.keys() - {*SHEETS, *IGNORED}:
            self.errors.append(f"{name}: not a sheet of the tables; they are {', '.join(SHEETS)}")
        for name in REQUIRED:
            if name not in sheets:
                self.errors.append(f"{name}: this sheet is missing")
        for name in SHEETS:
            self.rows[name] = list(self._table(name, sheets.get(name, [])))

    def _table(self, sheet, rows):
        if not rows:
            return
        head = [None if _blank(h) else str(h).strip() for h in rows[0][1]]
        self.headings[sheet] = head
        for column, heading in enumerate(head):
            if heading is None:
                continue
            if _kind(sheet, heading) is None:
                self.errors.append(f"{sheet} row 1, {heading}: not a column of this sheet")
            elif head.index(heading) != column:
                self.errors.append(f"{sheet} row 1, {heading}: this heading appears twice")
        for number, cells in rows[1:]:
            values = {}
            for column, value in enumerate(cells):
                if _blank(value):
                    continue
                heading = head[column] if column < len(head) else None
                if heading is None:
                    self.errors.append(f"{sheet} row {number}: column {column + 1} holds a value and has no heading")
                elif _kind(sheet, heading) is not None:
                    values.setdefault(heading, value)
            if values:
                yield number, values

    def fail(self, sheet, row, column, reason):
        self.errors.append(f"{sheet} row {row}, {column}: {reason}")
        self.bad.add((sheet, row, column))

    def value(self, sheet, row, column, raw, kind, shift=0):
        """One cell as its field requires, or None with the reason recorded."""
        try:
            if isinstance(raw, _Refused):
                raise ValueError(str(raw))
            if kind in ("number", "integer"):
                if isinstance(raw, str):
                    if not self.text_only:
                        raise ValueError(f"{raw!r} is text where a number is required")
                    if not NUMBER["point"].fullmatch(raw.strip()):
                        raise ValueError(f"{raw!r} is not a number with a decimal point")
                    number = Decimal(raw.strip())
                elif isinstance(raw, bool):
                    raise ValueError(f"{str(raw).upper()} is not a number")
                else:
                    number = Decimal(repr(raw))
                if kind == "integer":
                    if number != number.to_integral_value():
                        raise ValueError(f"{raw} is not a whole number")
                    return int(number)
                # Moving the decimal point is exact. Dividing by 1000 is not: 2.1/1000 differs from 0.0021.
                return float(number.scaleb(shift))
            if kind == "boolean":
                if isinstance(raw, bool):
                    return raw
                if str(raw).strip().lower() in ("true", "false"):
                    return str(raw).strip().lower() == "true"
                raise ValueError(f"{raw!r} is not TRUE or FALSE")
            if not isinstance(raw, str):
                what = "TRUE or FALSE" if isinstance(raw, bool) else "a number"
                raise ValueError(f"{raw} is {what} where text is required; format the cell as text")
            if kind == "list":
                return [part.strip() for part in raw.split(";") if part.strip()]
            return raw.strip()
        except ValueError as exc:
            self.fail(sheet, row, column, str(exc))
            return None

    def typed(self, sheet, row, cells):
        """The readable cells of a row by heading."""
        values = {h: self.value(sheet, row, h, raw, _kind(sheet, h), GEOMETRY_COLUMNS.get(h, (0, 0, 0))[2]
                                if sheet == "Features" else 0) for h, raw in cells.items()}
        return {h: v for h, v in values.items() if v is not None}

    def named(self, sheet, key, target, where, path):
        """Rows of a sheet keyed by their name column."""
        for row, cells in self.rows[sheet]:
            values = self.typed(sheet, row, cells)
            name = values.pop(key, None)
            if name is None:
                if (sheet, row, key) not in self.bad:
                    self.fail(sheet, row, key, "a name is required")
            elif name in target:
                self.fail(sheet, row, key, f"{name} is used on an earlier row")
            else:
                where[(*path, name)] = sheet, row, None
                yield row, name, values


def _aircraft(reader, data, where):
    baseline, seen = {}, set()
    for row, cells in reader.rows["Aircraft"]:
        field = reader.value("Aircraft", row, "field", cells.get("field", ""), "text")
        if field is None:
            continue
        if field not in AIRCRAFT or field in seen:
            reader.fail("Aircraft", row, "field",
                        f"{field} is stated twice" if field in seen else f"{field!r} is not one of {', '.join(AIRCRAFT)}")
            continue
        seen.add(field)
        key = "id" if field == "baseline_id" else field
        in_baseline = field in ("baseline_id", "S_ref_m2", "transition", "embedded_effects")
        where[("baseline", key) if in_baseline else (key,)] = "Aircraft", row, field
        if "value" not in cells:
            continue
        value = reader.value("Aircraft", row, field, cells["value"], AIRCRAFT[field])
        if value is not None:
            (baseline if in_baseline else data)[key] = value
    data["baseline"] = baseline


def _points(reader, data, where):
    for row, name, values in reader.named("Points", "point", data["points"], where, ("points",)):
        propellers = {}
        for heading in [h for h in values if PROPELLER.fullmatch(h)]:
            position, field = PROPELLER.fullmatch(heading).groups()
            propellers.setdefault(position, {})[field] = values.pop(heading)
        if propellers:
            values["propellers"] = propellers
        data["points"][name] = values


def _tolerances(reader, data, where):
    scenarios = {h.removeprefix("scenario."): {} for h in reader.headings.get("Tolerances", ())
                 if h and _kind("Tolerances", h) and h.startswith("scenario.")}
    for row, name, values in reader.named("Tolerances", "name", data["tolerances"], where, ("tolerances",)):
        for heading in [h for h in values if h.startswith("scenario.")]:
            scenario = heading.removeprefix("scenario.")
            scenarios[scenario][name] = values.pop(heading)
            where[("scenarios", scenario, name)] = "Tolerances", row, heading
        data["tolerances"][name] = values
    # A column that selects nothing is no scenario. The nominal column only places the nominal one among the others.
    scenarios = {name: chosen for name, chosen in scenarios.items() if chosen or name == "nominal"}
    if scenarios.keys() - {"nominal"}:
        data["scenarios"] = scenarios if "nominal" in scenarios else {"nominal": {}, **scenarios}


def _curves(reader):
    """Curve points and transition trips, as long rows by (assembly, feature id)."""
    curves = {}
    for row, cells in reader.rows["Curves"]:
        values = reader.typed("Curves", row, cells)
        key = values.pop("assembly", None), values.pop("id", None)
        if None in key:
            if not {("Curves", row, "assembly"), ("Curves", row, "id")} & reader.bad:
                reader.fail("Curves", row, "assembly and id", "both are required")
            continue
        curves.setdefault(key, []).append((row, values))
    return curves


def _geometry(reader, row, values, points, path, where):
    """The geometry of a feature row from its own cells and its curve rows."""
    kind = values.pop("type", None)
    if kind is None and "reason" in values:
        kind = "unmodeled"
    given = {h: values.pop(h) for h in [*values] if h in GEOMETRY_COLUMNS}
    if kind not in GEOMETRY:
        if ("Features", row, "type") not in reader.bad:
            reader.fail("Features", row, "type", f"{kind!r} is not one of {', '.join(GEOMETRY)}" if kind else
                        "required; a row that only states a reason is unmodeled")
        return None
    fields = _schema(GEOMETRY[kind])
    geometry = {"type": kind}
    for heading, value in given.items():
        field = GEOMETRY_COLUMNS[heading][0]
        if field in fields:
            geometry[field] = value
        else:
            reader.fail("Features", row, heading, f"a {kind} row does not use this column")
    curve_fields = [f for f in CURVE_FIELDS if f in fields]
    used = [*curve_fields, *(TRIP_COLUMNS if "trips" in fields else ())]
    if "trips" in fields:
        geometry["trips"] = []
    for number, cells in points:
        for heading in cells.keys() - set(used):
            reader.fail("Curves", number, heading, f"a {kind} row does not use this column")
        missing = [h for h in used if h not in cells and ("Curves", number, h) not in reader.bad]
        for heading in missing:
            reader.fail("Curves", number, heading, f"required on every curve row of a {kind}; a blank is not zero")
        if missing or any(h not in cells for h in used):
            continue
        if "trips" in fields:
            where[(*path, "geometry", "trips", len(geometry["trips"]))] = "Curves", number, None
            geometry["trips"].append(dict(xc=cells["trip_xc"], span=[cells["trip_span_low"], cells["trip_span_high"]]))
        for field in curve_fields:
            where[(*path, "geometry", field, len(geometry.get(field, [])))] = "Curves", number, field
            geometry.setdefault(field, []).append(cells[field])
    return geometry


def _features(reader, data, where):
    curves, seen = _curves(reader), set()
    for row, cells in reader.rows["Features"]:
        values = reader.typed("Features", row, cells)
        name = values.pop("assembly", None)
        if name is None:
            if ("Features", row, "assembly") not in reader.bad:
                reader.fail("Features", row, "assembly", "a name is required")
            continue
        where.setdefault(("assemblies", name), ("Features", row, None))
        assembly = data["assemblies"].setdefault(name, {"features": []})
        for field in ("zone", "instances"):
            stated = values.pop(field, None)
            if stated is not None and assembly.setdefault(field, stated) != stated:
                reader.fail("Features", row, field, f"differs from an earlier row of assembly {name}")
        key = name, values.get("id")
        seen.add(key)
        path = ("assemblies", name, "features", len(assembly["features"]))
        where[path] = "Features", row, None
        geometry = _geometry(reader, row, values, curves.get(key, []), path, where)
        if geometry is not None:
            values["geometry"] = geometry
        assembly["features"].append(values)
    for key, points in curves.items():
        if key not in seen:
            reader.fail("Curves", points[0][0], "id", f"no feature {key[1]} in assembly {key[0]}")


def _translate(reader, error, where):
    """A plan error as one line naming the cell it came from. None where the cell is already reported."""
    loc = list(error["loc"])
    # Pydantic puts the geometry type into the path. It is not a field of the input.
    loc = [p for k, p in enumerate(loc) if not (k and loc[k - 1] == "geometry" and p in GEOMETRY)]
    for length in range(len(loc), 0, -1):
        found = where.get(tuple(loc[:length]))
        if found:
            break
    else:
        length, found = 0, None
    rest = [p for p in loc[length:] if p not in ("geometry", "[key]")]
    text = message(error)
    if found is None:
        if not loc:
            return text
        sheet = {"points": "Points", "stations": "Stations", "tolerances": "Tolerances",
                 "expected_effects": "Scope", "assemblies": "Features"}.get(loc[0], "Aircraft")
        field = "baseline_id" if loc == ["baseline", "id"] else loc[-1]
        return f"{sheet}{f', {field}' if sheet == 'Aircraft' else ''}: {text}"
    sheet, row, column = found
    if column is None and rest:
        field = str(rest[0])
        column = UNITS.get(field, (field,))[0] if sheet == "Features" else ".".join(map(str, rest))
    if (sheet, row, column) in reader.bad:
        return None
    if error["type"] == "missing" and sheet == "Features":
        if column in (*CURVE_FIELDS, "trips"):
            return f"Features row {row}, {column}: needs rows in the Curves sheet"
        text = "required; a blank is not zero"
    return f"{sheet} row {row}{f', {column}' if column else ''}: {text}"


def read_plan(source):
    """(plan as its YAML would state it, {file: SHA-256}) of a workbook or a CSV folder. Raises BuildError with
    every unreadable cell and every plan rule broken, each named by sheet, row and column."""
    source = Path(source)
    if source.is_dir():
        sheets, hashes = _folder(source)
    elif source.suffix.lower() == ".xlsx":
        sheets, hashes = _workbook(source)
    else:
        raise ValueError(f"{source} is neither an .xlsx workbook nor a folder of CSV tables")
    reader = _Reader(sheets, text_only=source.is_dir())
    data = {key: None for key in ("version", "id", "configuration", "applicability", "geometry_revision",
                                  "scope_reference", "flow_reference", "baseline", "expected_effects", "stations",
                                  "points", "scenarios", "tolerances", "assemblies")}
    data.update(version="2", stations={}, points={}, tolerances={}, assemblies={})
    where = {}
    _aircraft(reader, data, where)
    data["expected_effects"] = []
    for row, cells in reader.rows["Scope"]:
        value = reader.typed("Scope", row, cells).get("effect")
        if value is not None:
            where[("expected_effects", len(data["expected_effects"]))] = "Scope", row, "effect"
            data["expected_effects"].append(value)
    for _, name, values in reader.named("Stations", "station", data["stations"], where, ("stations",)):
        data["stations"][name] = values
    _points(reader, data, where)
    _tolerances(reader, data, where)
    _features(reader, data, where)
    # Zone and instances first, as a plan is written by hand, though the rows are collected before them.
    data["assemblies"] = {name: {key: group[key] for key in ("zone", "instances", "features") if key in group}
                          for name, group in data["assemblies"].items()}
    data = {key: value for key, value in data.items() if value is not None and (key != "tolerances" or value)}
    try:
        Inventory.model_validate(data)
    except ValidationError as exc:
        for error in exc.errors():
            # The plan-wide rules arrive as one message, a line each.
            reader.errors += (_translate(reader, error, where) or "").splitlines()
    if reader.errors:
        raise BuildError(list(dict.fromkeys(reader.errors)))
    return data, hashes


def import_plan(source, out):
    """Read the tables and, when the plan checks clean, write plan.yaml and import.json into out. Returns
    (errors, open items, feature rows) as a plan check does; nothing is written where there are errors."""
    out = Path(out)
    for name in ("plan.yaml", "import.json"):
        if (out / name).exists():
            raise ValueError(f"{out / name} exists; choose a new folder or remove it")
    try:
        data, hashes = read_plan(source)
    except BuildError as exc:
        return exc.lines, [], 0
    errors, open_items, rows = check_data(data)
    if not errors:
        text = (f"# Imported by ExDrag from {Path(source).name}. import.json records the SHA-256 of the tables.\n"
                + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120))
        out.mkdir(parents=True, exist_ok=True)
        (out / "plan.yaml").write_bytes(text.encode())
        (out / "import.json").write_bytes(serialize(dict(
            exdrag_version=__version__, plan_sha256=digest(text.encode()), source_sha256=hashes)))
    return errors, open_items, rows


def _template_rows():
    """{sheet: rows} of the blank tables. The first row of each holds its headings."""
    sheets = {name: [list(columns)] for name, columns in FIXED.items()}
    sheets["Aircraft"] += [[field, None] for field in AIRCRAFT]
    sheets["Points"][0] += [f"propellers.{side}.{field}" for side in ("left", "right")
                            for field in Propeller.model_fields]
    sheets["Tolerances"][0] += ["scenario.low", "scenario.nominal", "scenario.high"]
    types = [["type", "column", "required", "choices"]]
    for kind, model in GEOMETRY.items():
        for field, (shape, required, choices) in _schema(model).items():
            if field == "type":
                continue
            if field == "trips":
                column = f"Curves: {', '.join(TRIP_COLUMNS)}"
            elif shape == "curve":
                column = f"Curves: {field}"
            else:
                column = UNITS.get(field, (field,))[0]
            types.append([kind, column, "yes" if required else "no", "; ".join(map(str, choices or ()))])
    return {**{name: sheets[name] for name in SHEETS}, "Types": types}


def write_template(out):
    """Blank tables: a workbook for a name ending .xlsx, otherwise a folder of CSV files."""
    out, sheets = Path(out), _template_rows()
    if out.suffix.lower() != ".xlsx":
        out.mkdir(parents=True, exist_ok=True)
        present = [name for name in sheets if (out / f"{name}.csv").exists()]
        if present:
            raise ValueError(f"{out} already holds {present[0]}.csv; choose an empty folder")
        for name, rows in sheets.items():
            with (out / f"{name}.csv").open("x", newline="", encoding="utf-8") as stream:
                csv.writer(stream, lineterminator="\n").writerows(rows)
        return
    openpyxl = _openpyxl()
    if out.exists():
        raise ValueError(f"{out} exists; choose a new name")
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
        sheet.freeze_panes = "A2"
        for column, heading in enumerate(rows[0], 1):
            letter = openpyxl.utils.get_column_letter(column)
            sheet.column_dimensions[letter].width = max(12, len(heading) + 2)
            # Text columns are formatted as text, so that Excel keeps a name such as 1-2 and does not make it a date.
            if _kind_is_text(name, heading):
                for number in range(2, 501):
                    sheet.cell(number, column).number_format = "@"
        if name == "Aircraft":   # its value column holds text and numbers, so it is formatted cell by cell
            for number, (field, _) in enumerate(rows[1:], 2):
                if AIRCRAFT[field] != "number":
                    sheet.cell(number, 2).number_format = "@"
    out.parent.mkdir(parents=True, exist_ok=True)
    book.save(out)


def _kind_is_text(sheet, heading):
    return sheet in FIXED and _kind(sheet, heading) in ("text", "list")
