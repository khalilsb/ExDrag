"""Rebuild an inventory plan as built from measured readings and compare it with the drawing at matched conditions.

The measurement file keeps raw readings. Each record names one primary effect and one dimension, and reduces its
readings to one value by a stated statistic. That value replaces the drawing value in an ordinary case, which
replays like any other. Drag is not linear in a dimension, so each reading is also priced on its own and the
difference from the force at the reduced value is reported beside it.

Readings may be listed in the file or taken from a controlled inspection export: a CSV beside the measurement file,
pinned by its SHA-256. The export is read once, when the file is loaded; the snapshot keeps the readings and the
export's identity, so a study replays without it.
"""
import csv
import re
from html import escape
from io import StringIO
from math import fsum, isclose, sqrt
from pathlib import Path
from statistics import median
from typing import Annotated, Literal

from pydantic import Field, PrivateAttr, field_validator, model_validator

from ..accounting import evaluate, normalize
from ..artifacts import check_manifest, write_csv, write_manifest
from ..io import load_data, verify_results, write_results
from ..methods import Unsupported, calculate
from ..provenance import digest, serialize
from ..records import Key, Nonnegative, Positive, Record
from ..roughness import equivalent_sand_grain
from ..schema import Case
from ..svg import SERIES, bar_chart
from .common import compare
from .plan import CHECKED, Name, dimension_field, load_inventory

TABLES = ("summary", "effects", "records", "readings", "aggregation")
DIMENSIONS = ("signed_height_mm", "height_mm", "length_mm", "ks_um", "texture", "width_mm")
ROLES = ("id", "point", "value", "rms_um", "skewness", "unit", "instrument", "area")
MICRO = {"um", "\u00b5m", "\u03bcm"}
NUMBER = {"point": re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?"),
          "comma": re.compile(r"[+-]?(\d+,?\d*|,\d+)([eE][+-]?\d+)?")}
DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t"}
CODECS = {"utf-8": "utf-8-sig", "utf-16": "utf-16", "windows-1252": "cp1252", "iso-8859-1": "latin-1"}
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
STUDY_FILES = ("inventory.snapshot.json", "measurements.snapshot.json", "as_built.json", "index.html",
               *(f"{table}.csv" for table in TABLES))


class Texture(Record):
    """One areal texture reading. Converted to an equivalent sand-grain height by Flack and Schultz."""
    rms_um: Positive
    skewness: Annotated[float, Field(gt=-1)]

    def ks_m(self):
        return equivalent_sand_grain(rms_m=self.rms_um / 1e6, skewness=self.skewness)


def reduce(values, reduction, areas=None):
    """One value from several readings by the stated statistic. An area-weighted mean weights each reading by the
    relative area it stands for."""
    if reduction == "mean":
        return fsum(values) / len(values)
    if reduction == "area_weighted_mean":
        if len(set(areas)) == 1:
            return fsum(values) / len(values)      # exactly the mean, not the mean to rounding
        return fsum(a * v for a, v in zip(areas, values)) / fsum(areas)
    if reduction == "median":
        return median(values)
    return max(values, key=abs)


def point_mean(repeats):
    """The one reading that the repeat readings of one point give."""
    return fsum(repeats) / len(repeats)


def pooled(groups):
    """The pooled standard deviation of repeat readings within points, and its degrees of freedom: the sum of
    squared deviations from each point's mean over the sum of (readings - 1). None without a repeated point."""
    groups = [g for g in groups if len(g) > 1]
    if not groups:
        return None
    df = sum(len(g) - 1 for g in groups)
    return sqrt(fsum((x - point_mean(g)) ** 2 for g in groups for x in g) / df), df


def _physical(dimension, values):
    """Refuse values no surface can have: a zero or mixed-sign step, a nonpositive size, a negative roughness."""
    if dimension == "signed_height_mm":
        if any(v == 0 for v in values) or len({v > 0 for v in values}) > 1:
            raise ValueError("Signed heights must be nonzero and share one sign")
    elif dimension in ("height_mm", "length_mm", "width_mm") and min(values) <= 0:
        raise ValueError(f"{dimension} readings must be positive")
    elif dimension == "ks_um" and min(values) < 0:
        raise ValueError("Roughness readings may not be negative")


class Bias(Record):
    """A calibrated instrument bias: a reading is the true value plus value (offset) or times value (factor).

    Readings are corrected by value. Limit is the half-width of the bias left after correction. This study only
    corrects; an uncertainty study's gauge source draws the actual bias uniformly over the limit. The units are those
    of the readings, and a factor on a texture acts on rms.
    """
    form: Literal["offset", "factor"]
    value: float
    limit: Nonnegative

    @model_validator(mode="after")
    def positive_factor(self):
        if self.form == "factor" and self.value - self.limit <= 0:
            raise ValueError("A factor bias must stay positive over its limit")
        return self

    def range(self):
        return self.value - self.limit, self.value + self.limit

    def corrects(self):
        """Whether the stated bias changes a reading."""
        return self.value != (0.0 if self.form == "offset" else 1.0)

    def correct(self, reading, actual=None):
        """The true value of one reading, for the stated bias or a given actual one."""
        bias = self.value if actual is None else actual
        return reading - bias if self.form == "offset" else reading / bias

    def redraw(self, corrected, actual):
        """A value corrected for the stated bias, corrected instead for an actual one. Exact for any reduction,
        because an offset or a positive factor commutes with a mean, weighted or not, a median and the
        largest magnitude of one sign."""
        return self.correct(corrected + self.value if self.form == "offset" else corrected * self.value, actual)


class Repeatability(Record):
    """One standard deviation of repeat readings of one point, absolute in the readings' unit or relative to the
    reading, and the coverage factor that widens a reading by it in the guard band."""
    form: Literal["absolute", "relative"]
    sd: Positive
    coverage_factor: Positive

    @model_validator(mode="after")
    def fraction(self):
        if self.form == "relative" and self.coverage_factor * self.sd >= 1:
            raise ValueError("A relative sd is a fraction of the reading, not a percentage; k times it must stay below 1")
        return self

    def half_width(self, reading):
        return self.coverage_factor * self.sd * (abs(reading) if self.form == "relative" else 1.0)


class Computed(Record):
    """A repeatability computed from the marked repeats in the records' exports, and the coverage factor that widens a
    reading by it in the guard band."""
    coverage_factor: Positive


class Instrument(Record):
    """A named instrument. Records taken with it share its bias and its repeatability, stated from a gauge study or
    computed from repeats."""
    description: str
    calibration: str | None = None
    bias: Bias | None = None
    gauge_study: str | None = None
    repeatability: Repeatability | None = None
    computed_repeatability: Computed | None = None
    _pooled: tuple[float, int] | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def traceable(self):
        if self.bias is not None and self.calibration is None:
            raise ValueError("A stated bias needs the calibration it comes from")
        if self.repeatability is not None and self.gauge_study is None:
            raise ValueError("A stated repeatability needs the gauge study it comes from")
        if self.repeatability is not None and self.computed_repeatability is not None:
            raise ValueError("State a repeatability or compute it from repeats, not both")
        return self

    def used_repeatability(self):
        """The repeatability the guard band uses: the stated one, else the one computed from repeats if asked for."""
        if self.repeatability is not None or self.computed_repeatability is None:
            return self.repeatability
        return Repeatability(form="absolute", sd=self._pooled[0],
                             coverage_factor=self.computed_repeatability.coverage_factor)


class Columns(Record):
    """The headings of an export in its own layout, by role. Only the roles named here are read."""
    id: str
    point: str | None = None
    value: str | None = None
    rms_um: str | None = None
    skewness: str | None = None
    unit: str | None = None
    instrument: str | None = None
    area: str | None = None

    @model_validator(mode="after")
    def one_kind(self):
        if (self.rms_um is None) != (self.skewness is None) or (self.value is None) == (self.rms_um is None):
            raise ValueError("Columns name a value, or an rms_um and a skewness")
        headings = [h for h in self.model_dump().values() if h is not None]
        if len(set(headings)) != len(headings):
            raise ValueError("Two roles name one heading")
        return self


class Export(Record):
    """A controlled inspection export: a delimited text file beside the measurement file, pinned by the SHA-256 of
    its bytes. Without columns, its headings are the role names; with them, only the mapped headings are read."""
    file: Annotated[str, Field(pattern=r"^[^/\\:]+\.(?i:csv|tsv|txt)$")]
    sha256: Hash
    encoding: Literal["utf-8", "utf-16", "windows-1252", "iso-8859-1"] = "utf-8"
    delimiter: Literal["comma", "semicolon", "tab"] = "comma"
    decimal: Literal["point", "comma"] = "point"
    heading_line: Annotated[int, Field(ge=1)] = 1
    last_line: Annotated[int, Field(ge=2)] | None = None
    columns: Columns | None = None

    @model_validator(mode="after")
    def readable(self):
        if self.decimal == "comma" and self.delimiter == "comma":
            raise ValueError("A decimal comma needs a semicolon or tab delimiter")
        if self.last_line is not None and self.last_line <= self.heading_line:
            raise ValueError(f"last_line {self.last_line} must be below heading_line {self.heading_line}")
        return self


class FromExport(Record):
    """Where a record's readings came from: the rows of one export whose id is listed, in file order."""
    export: Name
    ids: list[str] = Field(min_length=1)

    @field_validator("ids")
    @classmethod
    def distinct(cls, ids):
        if len(set(ids)) != len(ids):
            raise ValueError("Export ids must be distinct")
        return ids


class Measured(Record):
    """Raw readings of one dimension of one primary effect, in plan units, with where and how they were taken."""
    effect: Key
    dimension: Literal[DIMENSIONS]
    reduction: Literal["mean", "area_weighted_mean", "median", "largest_magnitude"]
    readings: list[float] | list[Texture] = Field(min_length=1)
    areas: list[Positive] | None = None
    drawing_revision: str
    inspection_station: str
    instrument: Name
    source: FromExport | None = None
    repeat_readings: list[list[float]] | None = None
    _bias: Bias | None = PrivateAttr(default=None)
    _repeatability: Repeatability | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def physical(self):
        texture = self.dimension == "texture"
        if any(isinstance(r, Texture) != texture for r in self.readings):
            raise ValueError("Texture readings are {rms_um, skewness}; every other dimension takes numbers")
        if not texture:
            _physical(self.dimension, self.readings)
        if (self.areas is None) != (self.reduction != "area_weighted_mean"):
            raise ValueError("An area_weighted_mean needs areas, one per reading, and only it takes them")
        if self.areas is not None and len(self.areas) != len(self.readings):
            raise ValueError(f"{len(self.areas)} areas for {len(self.readings)} readings")
        if self.repeat_readings is not None:
            if self.source is None or texture:
                raise ValueError("Repeat readings come only from the point column of a number export")
            if len(self.repeat_readings) != len(self.readings) or any(
                    not g or point_mean(g) != r for g, r in zip(self.repeat_readings, self.readings)):
                raise ValueError("Each reading must be the mean of its point's repeat readings")
            # Every reading taken must be physical, not only each point's mean.
            _physical(self.dimension, [x for g in self.repeat_readings for x in g])
        return self

    def effective_readings(self):
        """With areas, the number of equally weighted readings that would fix the mean as firmly (Kish): the sum of
        the areas squared over the sum of their squares. None without areas."""
        if self.areas is None:
            return None
        return fsum(self.areas) ** 2 / fsum(a * a for a in self.areas)

    def repeats(self):
        """How many readings were averaged into each reading: one, unless its point was read more than once."""
        return [1] * len(self.readings) if self.repeat_readings is None else [len(g) for g in self.repeat_readings]

    def unit(self):
        """What an instrument must measure to serve this record."""
        return "texture" if self.dimension == "texture" else self.dimension.rsplit("_", 1)[1]

    @property
    def priced(self):
        """False for a dimension that is only checked against its limits, such as a gap width."""
        return self.dimension not in CHECKED

    def limit_dimension(self):
        """The tolerance dimension these readings are checked against."""
        return "ks_um" if self.dimension == "texture" else self.dimension

    def target(self):
        return dimension_field(self.limit_dimension())

    def raw_values(self):
        """Each reading as taken, in the plan unit of its limit dimension (µm of ks for texture)."""
        if self.dimension == "texture":
            return [r.ks_m() * 1e6 for r in self.readings]
        return list(self.readings)

    def values(self, actual=None):
        """Each reading corrected for its instrument's stated bias, or for a given actual bias."""
        if self._bias is None:
            return self.raw_values()
        # A texture bias is a factor on rms; k_s is proportional to rms, so it scales k_s alike.
        return [self._bias.correct(v, actual) for v in self.raw_values()]

    def reduced(self, actual=None):
        return reduce(self.values(actual), self.reduction, self.areas)

    def true_ranges(self):
        """For each reading, the true values its instrument allows: the reading widened by its repeatability at the
        stated coverage, then corrected at both ends of the remaining bias. Noise acts on the reading as taken, so it
        is widened before correction. A reading from an instrument with neither allows only its own value."""
        ranges = []
        for v in self.raw_values():
            half = 0.0 if self._repeatability is None else self._repeatability.half_width(v)
            ends = (v - half, v + half)
            if self._bias is not None:
                ends = [self._bias.correct(e, actual) for e in ends for actual in self._bias.range()]
            ranges.append((min(ends), max(ends)))
        return ranges


class Measurements(Record):
    version: Literal["2"]
    id: Name
    article: str
    date: str
    applicability: str
    instruments: dict[Name, Instrument] = Field(min_length=1)
    exports: dict[Name, Export] = Field(default_factory=dict)
    records: dict[Name, Measured] = Field(min_length=1)

    @model_validator(mode="after")
    def linked(self):
        for name, instrument in self.instruments.items():
            instrument._pooled = pooled([g for r in self.records.values() if r.instrument == name
                                         for g in r.repeat_readings or ()])
            if instrument.computed_repeatability is None:
                continue
            if any(r.instrument == name and r.dimension == "texture" for r in self.records.values()):
                raise ValueError(f"Instrument {name} serves texture records, whose repeats cannot be averaged, so "
                                 "it cannot compute its repeatability from repeats")
            if instrument._pooled is None:
                raise ValueError(f"Instrument {name} computes its repeatability from repeats, but no point it read "
                                 "was read more than once")
            if instrument._pooled[0] == 0:
                raise ValueError(f"Instrument {name}: every point read more than once gave the same readings, so "
                                 "its resolution governs; state its repeatability from a gauge study")
        targets = [(r.effect, r.target()[0]) for r in self.records.values()]
        if len(set(targets)) != len(targets):
            raise ValueError("Two records measure the same dimension of one effect")
        claimed = {}
        for name, r in self.records.items():
            if r.source is None:
                continue
            if r.source.export not in self.exports:
                raise ValueError(f"{name}: no export {r.source.export}")
            for i in r.source.ids:
                other = claimed.setdefault((r.source.export, i), name)
                if other != name:
                    raise ValueError(f"Export {r.source.export} id {i} feeds both {other} and {name}")
        unused = set(self.exports) - {export for export, _ in claimed}
        if unused:
            raise ValueError(f"No record takes readings from export {', '.join(sorted(unused))}")
        units = {}
        for name, r in self.records.items():
            instrument = self.instruments.get(r.instrument)
            if instrument is None:
                raise ValueError(f"{name}: no instrument {r.instrument}")
            if units.setdefault(r.instrument, r.unit()) != r.unit():
                raise ValueError(f"Instrument {r.instrument} serves records in {units[r.instrument]} and {r.unit()}")
            repeatability = instrument.used_repeatability()
            if repeatability is not None and r.dimension == "texture" and repeatability.form != "relative":
                raise ValueError(f"{name}: a texture repeatability must be relative to rms")
            r._repeatability = repeatability
            bias = instrument.bias
            r._bias = bias
            if bias is None:
                continue
            if r.dimension == "texture" and bias.form != "factor":
                raise ValueError(f"{name}: a texture bias must be a factor on rms")
            for actual in (bias.value, *bias.range()):
                try:
                    corrected = r.values(actual)
                    _physical(r.limit_dimension(), corrected)
                    if r.dimension == "signed_height_mm" and corrected[0] * r.readings[0] < 0:
                        raise ValueError("A correction may not change the sign of a step")
                except ValueError as exc:
                    raise ValueError(f"{name}: corrected for a {r.instrument} bias of {actual:g}: {exc}") from None
        return self


def _cell(where, row, role, headings, decimal):
    text = row[role]
    if not NUMBER[decimal].fullmatch(text):
        raise ValueError(f"{where}: {headings[role]} {text!r} is not a number with a decimal {decimal}")
    return float(text.replace(",", "."))


def _headings(file, head, columns):
    """Each role read and the heading it is read from, with whether the export holds texture readings."""
    if columns is None:
        if len(set(head)) != len(head):
            raise ValueError(f"{file}: a column is named twice")
        texture = {"rms_um", "skewness"} <= set(head)
        if "id" not in head or texture == ("value" in head):
            raise ValueError(f"{file}: needs an id column and either value or rms_um and skewness")
        return texture, {role: role for role in ROLES if role in head}
    headings = {role: heading for role, heading in columns.model_dump().items() if heading is not None}
    for role, heading in headings.items():
        if head.count(heading) != 1:
            raise ValueError(f"{file}: the {role} heading {heading!r} appears {head.count(heading)} times, not once")
    return columns.value is None, headings


def _records(reader, file, offset):
    """Each record of an export with its line number in the file. A record must sit on one line: an unbalanced quote
    would otherwise join the lines after it into one cell and hide their rows. Parser errors name the line."""
    last = 0
    while True:
        try:
            cells = next(reader)
        except StopIteration:
            return
        except csv.Error as exc:
            raise ValueError(f"{file} line {reader.line_num + offset}: {exc}") from None
        if reader.line_num != last + 1:
            raise ValueError(f"{file} line {last + 1 + offset}: a quoted cell runs on to line {reader.line_num + offset}; "
                             "an unbalanced quote would hide the rows after it")
        last = reader.line_num
        yield reader.line_num + offset, cells


def _read_export(folder, name, export):
    """The kind of an export (number or texture), the headings read, its rows by role with their line numbers, and
    each line below a stated last line with its id cell, once its bytes match. Lines below the last line are not
    parsed, so a stray quote there cannot reach a row; only their id cell is taken, by a plain split, for the check
    that no record loses a row to the cut."""
    try:
        data = (folder / export.file).read_bytes()
    except OSError as exc:
        raise ValueError(f"Export {name}: cannot read {export.file}: {exc.strerror}") from None
    if digest(data) != export.sha256:
        raise ValueError(f"Export {name}: {export.file} has SHA-256 {digest(data)}, not the stated {export.sha256}")
    if export.encoding == "utf-16" and data[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        raise ValueError(f"Export {name}: {export.file} has no UTF-16 byte-order mark, so its byte order is unknown")
    try:
        text = data.decode(CODECS[export.encoding])
    except UnicodeDecodeError:
        raise ValueError(f"Export {name}: {export.file} is not {export.encoding.upper()} text") from None
    if "\x00" in text:
        raise ValueError(f"Export {name}: {export.file} contains a NUL character")
    lines = StringIO(text, newline="").readlines()
    if len(lines) < export.heading_line - 1:
        raise ValueError(f"{export.file} ends before its heading line {export.heading_line}")
    if export.last_line is not None and len(lines) < export.last_line:
        raise ValueError(f"{export.file} ends at line {len(lines)}, before its last line {export.last_line}")
    offset = export.heading_line - 1
    records = _records(csv.reader(iter(lines[offset:export.last_line]), delimiter=DELIMITERS[export.delimiter]),
                       export.file, offset)
    head = [h.strip() for h in next(records, (0, []))[1]]
    texture, headings = _headings(export.file, head, export.columns)
    index = {role: head.index(heading) for role, heading in headings.items()}
    rows = []
    for line, cells in records:
        if not cells:
            continue
        if len(cells) != len(head):
            raise ValueError(f"{export.file} line {line}: {len(cells)} cells for {len(head)} columns")
        rows.append((line, {role: cells[i].strip() for role, i in index.items()}))
    below = []
    if export.last_line is not None:
        for line, text in enumerate(lines[export.last_line:], export.last_line + 1):
            cells = text.rstrip("\r\n").split(DELIMITERS[export.delimiter])
            if index["id"] < len(cells):
                below.append((line, cells[index["id"]].strip().strip('"').strip()))
    return texture, headings, rows, below


def _from_export(name, record, source, export, texture, headings, rows, below):
    """The readings an export gives one record, refusing a row whose unit or instrument disagrees with it, with the
    repeat readings behind each where a point was read more than once. Rows with one id and one point are repeats
    of that point and give one reading, their mean, where the first of them stands."""
    if record.get("dimension") not in DIMENSIONS:
        raise ValueError(f"{name}: dimension must be one of {', '.join(DIMENSIONS)}")
    if texture != (record["dimension"] == "texture"):
        raise ValueError(f"{name}: {export.file} holds {'texture' if texture else 'number'} readings, "
                         f"not {record.get('dimension')}")
    unit = "um" if texture or record["dimension"] == "ks_um" else record["dimension"].rsplit("_", 1)[1]
    weighted, stated = record.get("reduction") == "area_weighted_mean", record.get("areas")
    if stated is not None:
        if not isinstance(stated, dict):
            raise ValueError(f"{name}: give the areas of export readings by id, {{id: area}}, or in the export's "
                             "area column")
        if not weighted:
            raise ValueError(f"{name}: areas are for an area_weighted_mean only")
        if "area" in headings:
            raise ValueError(f"{name}: areas are given both by id and in the area column of {export.file}")
        if set(stated) != set(source.ids):
            raise ValueError(f"{name}: areas by id must name exactly the ids the record takes")
    elif weighted and "area" not in headings:
        raise ValueError(f"{name}: an area_weighted_mean takes its areas from an area column, and {export.file} "
                         "has none; or give them by id")
    wanted, found, points, areas = set(source.ids), set(), {}, {}
    for line, row in rows:
        if row["id"] not in wanted:
            continue
        found.add(row["id"])
        where = f"{export.file} line {line}"
        if "unit" in row and row["unit"] not in (MICRO if unit == "um" else {unit}):
            raise ValueError(f"{where}: {headings['unit']} {row['unit']!r}, but {name} is read in {unit}")
        if "instrument" in row and row["instrument"] != record.get("instrument"):
            raise ValueError(f"{where}: {headings['instrument']} {row['instrument']!r}, "
                             f"but {name} names {record.get('instrument')}")
        if "point" in row and not row["point"]:
            raise ValueError(f"{where}: {headings['point']} is blank")
        key = (row["id"], row.get("point", line))
        if weighted and stated is None:
            area = _cell(where, row, "area", headings, export.decimal)
            if area <= 0:
                raise ValueError(f"{where}: {headings['area']} must be positive")
            if areas.setdefault(key, area) != area:
                raise ValueError(f"{where}: {headings['area']} {area:g} differs from {areas[key]:g} for the same "
                                 "point; repeats of one point share its area")
        repeats = points.setdefault(key, [])
        if repeats and texture:
            raise ValueError(f"{where}: {headings['point']} {row['point']!r} of {row['id']} is read again; repeats "
                             "of a texture patch cannot be averaged")
        repeats.append(dict(rms_um=_cell(where, row, "rms_um", headings, export.decimal),
                            skewness=_cell(where, row, "skewness", headings, export.decimal))
                       if texture else _cell(where, row, "value", headings, export.decimal))
    for line, cell in below:
        if cell in wanted:
            raise ValueError(f"{export.file} line {line}, below its last line {export.last_line}, has the id "
                             f"{cell} that {name} takes; a row cut off would be lost")
    missing = [i for i in source.ids if i not in found]
    if missing:
        raise ValueError(f"{name}: {export.file} has no rows with id {', '.join(missing)}")
    if stated is not None:
        ids = [i for i, _ in points]
        several = sorted({i for i in ids if ids.count(i) > 1})
        if several:
            raise ValueError(f"{name}: {', '.join(several)} give more than one reading in {export.file}, so an area "
                             "by id is ambiguous; give each point's area in an area column")
        areas = {key: stated[key[0]] for key in points}
    groups, weights = list(points.values()), list(areas.values()) if weighted else None
    if all(len(g) == 1 for g in groups):
        return [g[0] for g in groups], None, weights
    return [point_mean(g) for g in groups], groups, weights


def load_measurements(path):
    """Read a measurement file. A record whose readings are {export, ids} takes them from that export's CSV, which
    must sit beside the file and match its stated SHA-256."""
    path = Path(path)
    data = load_data(path)
    if not isinstance(data, dict):
        return Measurements.model_validate(data)
    records, exports = data.get("records"), data.get("exports") or {}
    if not isinstance(records, dict) or not isinstance(exports, dict):
        return Measurements.model_validate(data)
    read = {}
    for name, record in records.items():
        if not isinstance(record, dict):
            continue
        if record.get("source") is not None:
            if isinstance(record.get("readings"), list):
                raise ValueError(f"{name}: these readings were taken from an export whose hash cannot be checked "
                                 "here; rerun from the measurement file beside its export")
            raise ValueError(f"{name}: source is written on import; give readings: {{export: <name>, ids: [...]}}")
        if record.get("repeat_readings") is not None:
            raise ValueError(f"{name}: repeat_readings are written on import; mark repeats in the export's point "
                             "column")
        if not isinstance(record.get("readings"), dict):
            continue
        source = FromExport.model_validate(record["readings"])
        if source.export not in exports:
            raise ValueError(f"{name}: no export {source.export}")
        export = Export.model_validate(exports[source.export])
        if source.export not in read:
            read[source.export] = _read_export(path.parent, source.export, export)
        readings, repeats, areas = _from_export(name, record, source, export, *read[source.export])
        records[name] = {**record, "readings": readings, "source": source.model_dump(), "repeat_readings": repeats,
                         "areas": areas}
    return Measurements.model_validate(data)


def load_snapshot(path):
    """Read the measurements a study saved, with every reading already in place."""
    return Measurements.model_validate(load_data(path))


def _limits(plan, record):
    for tolerance in plan.tolerances.values():
        if record.effect in tolerance.effects and tolerance.dimension == record.limit_dimension():
            return tolerance
    return None


def _check(plan, measurements):
    """Refuse a record that the plan cannot use as stated, before anything is priced."""
    case = plan.build(next(iter(plan.points)), "nominal")
    primary = {f.effect: f for f in case.features if f.action != "comparison"}
    for name, r in measurements.records.items():
        row = primary.get(r.effect)
        tolerance = _limits(plan, r)
        if not r.priced:
            if row is None:
                raise ValueError(f"{name}: {r.effect} is not a primary effect in the plan")
            if tolerance is None:
                raise ValueError(f"{name}: no {r.dimension} limit in the plan for {r.effect}. A {r.dimension} "
                                 "record is checked against its limits and never priced")
        else:
            if row is None or row.action != "add":
                raise ValueError(f"{name}: {r.effect} is not a primary addition in the plan")
            field, scale = r.target()
            drawing = getattr(row.geometry, field, None)
            if drawing is None:
                raise ValueError(f"{name}: {r.effect} has no {field}")
            if r.dimension == "signed_height_mm" and r.values()[0] * drawing < 0:
                raise ValueError(f"{name}: readings on {r.effect} have the opposite sign to the drawing")
        if tolerance is not None and (tolerance.drawing_revision, tolerance.inspection_station) != (
                r.drawing_revision, r.inspection_station):
            raise ValueError(f"{name}: measured against {r.drawing_revision} / {r.inspection_station}, but the "
                             f"plan limits {r.effect} at {tolerance.drawing_revision} / "
                             f"{tolerance.inspection_station}")


def _conformance(true_range, tolerance):
    """Conforming only if every true value the instrument allows is inside the limits, nonconforming only if every
    one is outside; otherwise the reading cannot decide. Guard-banded in the manner of ISO 14253-1, with the
    instrument's remaining bias and its stated repeatability as the uncertainty."""
    if tolerance is None:
        return None
    low, high = true_range
    if _within(low, tolerance) and _within(high, tolerance):
        return "conforming"
    if high < tolerance.low and not isclose(high, tolerance.low) or low > tolerance.high and not isclose(
            low, tolerance.high):
        return "nonconforming"
    return "indeterminate"


def _within(value, tolerance):
    if tolerance is None:
        return None
    return (tolerance.low <= value <= tolerance.high or isclose(value, tolerance.low)
            or isclose(value, tolerance.high))


def _as_built(plan, phase, measurements):
    data = plan.build(phase, "nominal").model_dump()
    data["case"]["id"] = f"{plan.id}.{phase}.as_built"
    data["study"].update(geometry_revision=f"{plan.geometry_revision}.as_built.{measurements.id}",
                         purpose="Compare a measured article with its drawing at a matched condition")
    features = {f["effect"]: f for f in data["features"] if f["action"] != "comparison"}
    for name, r in measurements.records.items():
        if not r.priced:
            # Checked against its limits only. The row stays as drawn, evidence included: an unresolved row's note
            # is its evidence when it has one, and the open reason must stay in the ledger.
            continue
        field, scale = r.target()
        value = r.reduced()
        row = features[r.effect]
        row["geometry"][field] = value / scale
        label = "ks_um from texture" if r.dimension == "texture" else r.dimension
        of = f"{len(r.readings)}" if r.repeat_readings is None else (
            f"{len(r.readings)} points from {sum(r.repeats())} readings")
        trace = (f"As built {measurements.id} / {name} / {r.drawing_revision} / {r.inspection_station} / "
                 f"{label}={value:g} ({r.reduction} of {of})")
        bias = measurements.instruments[r.instrument].bias
        if bias is not None and bias.corrects():
            trace += f", corrected for {r.instrument} {bias.form} bias {bias.value:g}"
        row["evidence"] = f"{row['evidence']}. {trace}" if row["evidence"] else trace
    return Case.model_validate(data)


def _aggregation(phase, name, record, built, result):
    """Mean of the forces priced at each reading, against the force at the reduced value."""
    feature = next(f for f in built.features if f.effect == record.effect and f.action != "comparison")
    row = next(r for r in result["rows"] if r["effect"] == record.effect and r["action"] != "comparison")
    field, scale = record.target()
    forces = []
    for i, value in enumerate(record.values(), 1):
        geometry = feature.geometry.model_copy(update={field: value / scale})
        try:
            estimate = calculate(built, feature.model_copy(update={"geometry": geometry}))
        except Unsupported as exc:
            raise ValueError(f"{name}: reading {i} of {record.effect} cannot be priced at {phase}: {exc}") from None
        forces.append(estimate.force_N * feature.count)
    # Weighted as the reduction is, so the residual is the curvature alone.
    mean = reduce(forces, "mean" if record.areas is None else "area_weighted_mean", record.areas)
    by_reading = normalize(mean, built.case.q_inf_Pa, built.baseline.S_ref_m2)["counts"]
    return dict(phase=phase, record=name, effect=record.effect, readings=len(forces), reduction=record.reduction,
                reduced_counts=row["counts"], mean_of_readings_counts=by_reading,
                residual_counts=by_reading - row["counts"])


def _results(plan, measurements):
    _check(plan, measurements)
    first = {f.effect: f for f in plan.build(next(iter(plan.points)), "nominal").features if f.action != "comparison"}
    records, readings = [], []
    outside = nonconforming = indeterminate = 0
    for name, r in measurements.records.items():
        tolerance = _limits(plan, r)
        field, scale = r.target()
        drawing = getattr(first[r.effect].geometry, field) * scale if r.priced else tolerance.nominal
        values = r.values()
        flags = [_within(v, tolerance) for v in values]
        ranges = r.true_ranges()
        decisions = [_conformance(band, tolerance) for band in ranges]
        outside += sum(flag is False for flag in flags)
        nonconforming += decisions.count("nonconforming")
        indeterminate += decisions.count("indeterminate")
        instrument = measurements.instruments[r.instrument]
        bias, repeat, computed = instrument.bias, r._repeatability, instrument._pooled
        records.append(dict(record=name, effect=r.effect, dimension=r.dimension, priced=r.priced,
                            reduction=r.reduction,
                            readings=len(values), readings_taken=sum(r.repeats()),
                            effective_readings=r.effective_readings(), count=first[r.effect].count, drawing_value=drawing, as_built_value=r.reduced(),
                            min_value=min(values), max_value=max(values),
                            tolerance_low=None if tolerance is None else tolerance.low,
                            tolerance_high=None if tolerance is None else tolerance.high,
                            outside_limits=None if tolerance is None else flags.count(False),
                            nonconforming=None if tolerance is None else decisions.count("nonconforming"),
                            indeterminate=None if tolerance is None else decisions.count("indeterminate"),
                            drawing_revision=r.drawing_revision, inspection_station=r.inspection_station,
                            instrument=r.instrument, bias_form=None if bias is None else bias.form,
                            bias_value=None if bias is None else bias.value,
                            bias_limit=None if bias is None else bias.limit, calibration=instrument.calibration,
                            repeatability_form=None if repeat is None else repeat.form,
                            repeatability_sd=None if repeat is None else repeat.sd,
                            coverage_factor=None if repeat is None else repeat.coverage_factor,
                            gauge_study=instrument.gauge_study,
                            repeatability_basis=None if repeat is None else (
                                "stated" if instrument.repeatability is not None else "computed"),
                            computed_sd=None if computed is None else computed[0],
                            computed_df=None if computed is None else computed[1],
                            export=None if r.source is None else r.source.export,
                            export_file=None if r.source is None else measurements.exports[r.source.export].file,
                            export_sha256=None if r.source is None else measurements.exports[r.source.export].sha256))
        for i, (raw, value, flag, band, decision, repeats) in enumerate(
                zip(r.raw_values(), values, flags, ranges, decisions, r.repeats()), 1):
            texture = r.readings[i - 1] if r.dimension == "texture" else None
            readings.append(dict(record=name, effect=r.effect, reading=i, repeats=repeats,
                                 area=None if r.areas is None else r.areas[i - 1], raw_value=raw, value=value,
                                 rms_um=None if texture is None else texture.rms_um,
                                 skewness=None if texture is None else texture.skewness, within_limits=flag,
                                 true_low=band[0], true_high=band[1], conformance=decision))
    priced = {name: r for name, r in measurements.records.items() if r.priced}
    measured = {r.effect for r in priced.values()}
    summary, effects, aggregation, cases = [], [], [], []
    for phase in plan.points:
        drawing = plan.build(phase, "nominal")
        built = _as_built(plan, phase, measurements)
        before, after = evaluate(drawing), evaluate(built)
        rows = {r["effect"]: r for r in after["rows"] if r["action"] != "comparison"}
        for name, r in priced.items():
            if rows[r.effect]["force_N"] is None:
                raise ValueError(f"{name}: {r.effect} is unresolved as built at {phase}: {rows[r.effect]['note']}")
        changes = list(compare(drawing, built))
        effects += [dict(phase=phase, basis="measured" if c["effect"] in measured else "drawing", **c)
                    for c in changes]
        aggregation += [_aggregation(phase, name, r, built, after) for name, r in priced.items()]
        old, new = before["evaluated_subtotal"]["counts"], after["evaluated_subtotal"]["counts"]
        summary.append(dict(phase=phase, drawing_counts=old, as_built_counts=new, delta_counts=new - old,
                            measured_effects=len(measured),
                            changed_rows=sum(1 for c in changes if c["delta_counts"]),
                            readings_outside_limits=outside, readings_nonconforming=nonconforming,
                            readings_indeterminate=indeterminate))
        cases += [(drawing, before), (built, after)]
    return dict(version="4", summary=summary, effects=effects, records=records, readings=readings,
                aggregation=aggregation), cases


def record_counts(result):
    """The records of a result for a message: how many priced, and how many only checked against their limits."""
    checked = sum(not r["priced"] for r in result["records"])
    text = f"{len(result['records']) - checked} measured records"
    return text + (f", {checked} checked against limits only," if checked else "")

def _number(value, digits=6, sign=False):
    return "—" if value is None else f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"


def _limit_text(r):
    if r["outside_limits"] is None:
        return "no limit"
    if r["bias_limit"] is None and r["repeatability_sd"] is None:
        return f'{r["outside_limits"]} outside, no guard band'
    return (f'{r["outside_limits"]} outside; with the gauge {r["nonconforming"]} nonconforming, '
            f'{r["indeterminate"]} indeterminate')


def _instrument(r):
    parts = [r["instrument"]]
    if r["bias_form"] is not None:
        parts.append(f'{r["bias_form"]} bias {r["bias_value"]:g} ± {r["bias_limit"]:g}')
    if r["repeatability_sd"] is not None:
        sd = f'{r["repeatability_sd"]:g}' + (" of the reading" if r["repeatability_form"] == "relative" else "")
        basis = f' from repeats, {r["computed_df"]} df' if r["repeatability_basis"] == "computed" else ""
        parts.append(f'repeatability SD {sd}{basis}, k = {r["coverage_factor"]:g}')
    if r["computed_sd"] is not None and r["repeatability_basis"] != "computed":
        parts.append(f'repeats give SD {r["computed_sd"]:.3g}, {r["computed_df"]} df'
                     + ("" if r["repeatability_basis"] else ", not used"))
    return escape(", ".join(parts))


def _export(r):
    if r["export"] is None:
        return "this file"
    return escape(f'{r["export_file"]}, SHA-256 {r["export_sha256"][:12]}…')


def render(result, plan, measurements):
    def table(head, rows):
        return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
                + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>"
                                                   for r in rows) + "</tbody></table></div>")

    chart = bar_chart([(r["phase"], (r["drawing_counts"], r["as_built_counts"])) for r in result["summary"]],
                      title="Drag counts, drawing and as built", unit="Counts", ids=("at", "ad"),
                      series=[("Drawing", SERIES[0]), ("As built", SERIES[1])],
                      description="Evaluated drag counts of the drawing geometry and of the measured article, "
                                  "by phase.")
    summary = [[escape(r["phase"]), _number(r["drawing_counts"]), _number(r["as_built_counts"]),
                _number(r["delta_counts"], sign=True), r["changed_rows"]] for r in result["summary"]]
    records = [[escape(r["record"]), escape(r["effect"]), escape(r["dimension"]), f'{r["readings"]}'
                + (f' ({r["readings_taken"]} taken)' if r["readings_taken"] != r["readings"] else "")
                + f' for {r["count"]}',
                f'{r["drawing_value"]:g}', f'{r["as_built_value"]:.4g} ({escape(r["reduction"])})'
                + ("" if r["priced"] else ", not priced"),
                f'{r["min_value"]:.4g} to {r["max_value"]:.4g}',
                _limit_text(r),
                escape(f'{r["drawing_revision"]} / {r["inspection_station"]}'), _instrument(r), _export(r)]
               for r in result["records"]]
    rows = [[escape(r["phase"]), escape(r["effect"]), _number(r["reduced_counts"]),
             _number(r["mean_of_readings_counts"]), _number(r["residual_counts"], sign=True)]
            for r in result["aggregation"]]
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ExDrag | As built</title><style>
body{font:16px/1.55 system-ui;color:#173547;background:#f8fafb;max-width:1100px;margin:4% auto;padding:0 3%}
h1,h2{line-height:1.2}a{color:#00685c}.scroll{overflow:auto}table{width:100%;border-collapse:collapse}
th,td{padding:9px 12px;border-bottom:1px solid #dce6ec;text-align:left;white-space:nowrap}
th{background:#173547;color:white}aside{padding:12px;background:#fff4df;border-left:4px solid #b67425}
svg{max-width:100%;height:auto;display:block;margin:12px 0}</style><h1>As built</h1>
""" + f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)} · {escape(measurements.article)} · " \
        f"{escape(measurements.id)}, {escape(measurements.date)}</p><aside>{escape(measurements.applicability)}" \
        "</aside>" + """
<p><a href="effects.csv">Every effect</a> · <a href="records.csv">Records</a> · <a href="readings.csv">Readings</a>
· <a href="aggregation.csv">Pricing by reading</a></p>
<h2>Drag counts, drawing and as built</h2>""" + chart + table(
        ["Phase", "Drawing", "As built", "Change", "Rows changed"], summary) + """
<h2>Measured records</h2>
<p>Each record is reduced to one value by its stated statistic, which replaces the drawing value. A gap width is
the exception: it is checked against its limits and not priced, so its row keeps the drawing. Readings are
first corrected for their instrument's stated bias. Unmeasured rows keep their drawing values. Readings outside the
plan's tolerance are priced and flagged. Where the instrument states its remaining bias or its repeatability, a
reading is nonconforming only if every true value it allows is outside the limits, and indeterminate if they straddle
a limit. Repeatability widens the reading by k standard deviations before the bias correction. Repeat readings of
one point are averaged into one reading; where the instrument asks for it, their pooled spread is its
repeatability.</p>""" + table(
        ["Record", "Effect", "Dimension", "Readings for count", "Drawing", "As built", "Range", "Limits",
         "Drawing / station", "Instrument", "Readings from"], records) + """
<h2>Pricing by reading</h2>
<p>The as-built counts use the reduced value. Drag is not linear in a dimension, so the mean of the counts
priced at each reading differs; the residual is that difference.</p>""" + table(
        ["Phase", "Effect", "At reduced value", "Mean of readings", "Residual"], rows) + "</html>"


def run(out, inventory_path, measurements_path):
    plan, measurements = load_inventory(inventory_path), load_measurements(measurements_path)
    result, cases = _results(plan, measurements)
    out.mkdir(parents=True, exist_ok=False)
    files = list(STUDY_FILES)
    for case, evaluated in cases:
        write_results(case, evaluated, out / case.case.id)
        files.append(f"{case.case.id}/manifest.json")
    for filename, model in (("inventory.snapshot.json", plan), ("measurements.snapshot.json", measurements)):
        (out / filename).write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
    for table in TABLES:
        write_csv(out / f"{table}.csv", result[table])
    (out / "as_built.json").write_bytes(serialize(result))
    (out / "index.html").write_bytes(render(result, plan, measurements).encode())
    write_manifest(out / "as_built.manifest.json", out, files)
    return result


def _case_ids(plan):
    return [f"{plan.id}.{phase}.{kind}" for phase in plan.points for kind in ("nominal", "as_built")]


def verify(out):
    """Check hashes, rebuild every case from the saved inputs and require the same results. Returns the case count."""
    hashes = load_data(out / "as_built.manifest.json")
    plan = load_inventory(out / "inventory.snapshot.json")
    files = set(STUDY_FILES) | {f"{case_id}/manifest.json" for case_id in _case_ids(plan)}
    check_manifest(out, hashes, files, "as-built")
    result, cases = _results(plan, load_snapshot(out / "measurements.snapshot.json"))
    for case, evaluated in cases:
        if verify_results(out / case.case.id) != evaluated:
            raise ValueError(f"As-built replay mismatch for {case.case.id}")
    if load_data(out / "as_built.json") != result:
        raise ValueError("As-built replay mismatch")
    return len(cases)
