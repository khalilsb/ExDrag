"""Rebuild an inventory plan as built from measured readings and compare it with the drawing at matched conditions.

The measurement file keeps raw readings. Each record names one primary effect and one dimension, and reduces its
readings to one value by a stated statistic. That value replaces the drawing value in an ordinary case, which
replays like any other. Drag is not linear in a dimension, so each reading is also priced on its own and the
difference from the force at the reduced value is reported beside it.
"""
from html import escape
from math import fsum, isclose
from statistics import median
from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..accounting import evaluate, normalize
from ..artifacts import check_manifest, write_csv, write_manifest
from ..io import load_data, verify_results, write_results
from ..methods import Unsupported, calculate
from ..provenance import serialize
from ..records import Key, Positive, Record
from ..roughness import equivalent_sand_grain
from ..schema import Case
from .common import compare
from .plan import Name, dimension_field, load_inventory

TABLES = ("summary", "effects", "records", "readings", "aggregation")
STUDY_FILES = ("inventory.snapshot.json", "measurements.snapshot.json", "as_built.json", "index.html",
               *(f"{table}.csv" for table in TABLES))


class Texture(Record):
    """One areal texture reading. Converted to an equivalent sand-grain height by Flack and Schultz."""
    rms_um: Positive
    skewness: Annotated[float, Field(gt=-1)]

    def ks_m(self):
        return equivalent_sand_grain(rms_m=self.rms_um / 1e6, skewness=self.skewness)


def reduce(values, reduction):
    """One value from several readings by the stated statistic."""
    if reduction == "mean":
        return fsum(values) / len(values)
    if reduction == "median":
        return median(values)
    return max(values, key=abs)


class Measured(Record):
    """Raw readings of one dimension of one primary effect, in plan units, with where they were taken."""
    effect: Key
    dimension: Literal["signed_height_mm", "height_mm", "length_mm", "ks_um", "texture"]
    reduction: Literal["mean", "median", "largest_magnitude"]
    readings: list[float] | list[Texture] = Field(min_length=1)
    drawing_revision: str
    inspection_station: str
    instrument: str

    @model_validator(mode="after")
    def physical(self):
        texture = self.dimension == "texture"
        if any(isinstance(r, Texture) != texture for r in self.readings):
            raise ValueError("Texture readings are {rms_um, skewness}; every other dimension takes numbers")
        if self.dimension == "signed_height_mm":
            if any(r == 0 for r in self.readings) or len({r > 0 for r in self.readings}) > 1:
                raise ValueError("Signed heights must be nonzero and share one sign")
        elif self.dimension in ("height_mm", "length_mm") and min(self.readings) <= 0:
            raise ValueError(f"{self.dimension} readings must be positive")
        elif self.dimension == "ks_um" and min(self.readings) < 0:
            raise ValueError("Roughness readings may not be negative")
        return self

    def limit_dimension(self):
        """The tolerance dimension these readings are checked against."""
        return "ks_um" if self.dimension == "texture" else self.dimension

    def target(self):
        return dimension_field(self.limit_dimension())

    def values(self):
        """Each reading in the plan unit of its limit dimension (µm of ks for texture)."""
        if self.dimension == "texture":
            return [r.ks_m() * 1e6 for r in self.readings]
        return list(self.readings)

    def reduced(self):
        return reduce(self.values(), self.reduction)


class Measurements(Record):
    version: Literal["1"]
    id: Name
    article: str
    date: str
    applicability: str
    records: dict[Name, Measured] = Field(min_length=1)

    @model_validator(mode="after")
    def one_record_per_target(self):
        targets = [(r.effect, r.target()[0]) for r in self.records.values()]
        if len(set(targets)) != len(targets):
            raise ValueError("Two records measure the same dimension of one effect")
        return self


def load_measurements(path):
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
        if row is None or row.action != "add":
            raise ValueError(f"{name}: {r.effect} is not a primary addition in the plan")
        field, scale = r.target()
        drawing = getattr(row.geometry, field, None)
        if drawing is None:
            raise ValueError(f"{name}: {r.effect} has no {field}")
        if r.dimension == "signed_height_mm" and r.readings[0] * drawing < 0:
            raise ValueError(f"{name}: readings on {r.effect} have the opposite sign to the drawing")
        tolerance = _limits(plan, r)
        if tolerance is not None and (tolerance.drawing_revision, tolerance.inspection_station) != (
                r.drawing_revision, r.inspection_station):
            raise ValueError(f"{name}: measured against {r.drawing_revision} / {r.inspection_station}, but the "
                             f"plan limits {r.effect} at {tolerance.drawing_revision} / "
                             f"{tolerance.inspection_station}")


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
        field, scale = r.target()
        value = r.reduced()
        row = features[r.effect]
        row["geometry"][field] = value / scale
        label = "ks_um from texture" if r.dimension == "texture" else r.dimension
        trace = (f"As built {measurements.id} / {name} / {r.drawing_revision} / {r.inspection_station} / "
                 f"{label}={value:g} ({r.reduction} of {len(r.readings)})")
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
    by_reading = normalize(fsum(forces) / len(forces), built.case.q_inf_Pa, built.baseline.S_ref_m2)["counts"]
    return dict(phase=phase, record=name, effect=record.effect, readings=len(forces), reduction=record.reduction,
                reduced_counts=row["counts"], mean_of_readings_counts=by_reading,
                residual_counts=by_reading - row["counts"])


def _results(plan, measurements):
    _check(plan, measurements)
    first = {f.effect: f for f in plan.build(next(iter(plan.points)), "nominal").features if f.action != "comparison"}
    records, readings = [], []
    outside = 0
    for name, r in measurements.records.items():
        tolerance = _limits(plan, r)
        field, scale = r.target()
        drawing = getattr(first[r.effect].geometry, field) * scale
        values = r.values()
        flags = [_within(v, tolerance) for v in values]
        outside += sum(flag is False for flag in flags)
        records.append(dict(record=name, effect=r.effect, dimension=r.dimension, reduction=r.reduction,
                            readings=len(values), count=first[r.effect].count, drawing_value=drawing, as_built_value=r.reduced(),
                            min_value=min(values), max_value=max(values),
                            tolerance_low=None if tolerance is None else tolerance.low,
                            tolerance_high=None if tolerance is None else tolerance.high,
                            outside_limits=None if tolerance is None else flags.count(False),
                            drawing_revision=r.drawing_revision, inspection_station=r.inspection_station,
                            instrument=r.instrument))
        for i, (value, flag) in enumerate(zip(values, flags), 1):
            texture = r.readings[i - 1] if r.dimension == "texture" else None
            readings.append(dict(record=name, effect=r.effect, reading=i, value=value,
                                 rms_um=None if texture is None else texture.rms_um,
                                 skewness=None if texture is None else texture.skewness, within_limits=flag))
    measured = {r.effect for r in measurements.records.values()}
    summary, effects, aggregation, cases = [], [], [], []
    for phase in plan.points:
        drawing = plan.build(phase, "nominal")
        built = _as_built(plan, phase, measurements)
        before, after = evaluate(drawing), evaluate(built)
        rows = {r["effect"]: r for r in after["rows"] if r["action"] != "comparison"}
        for name, r in measurements.records.items():
            if rows[r.effect]["force_N"] is None:
                raise ValueError(f"{name}: {r.effect} is unresolved as built at {phase}: {rows[r.effect]['note']}")
        changes = list(compare(drawing, built))
        effects += [dict(phase=phase, basis="measured" if c["effect"] in measured else "drawing", **c)
                    for c in changes]
        aggregation += [_aggregation(phase, name, r, built, after) for name, r in measurements.records.items()]
        old, new = before["evaluated_subtotal"]["counts"], after["evaluated_subtotal"]["counts"]
        summary.append(dict(phase=phase, drawing_counts=old, as_built_counts=new, delta_counts=new - old,
                            measured_effects=len(measured),
                            changed_rows=sum(1 for c in changes if c["delta_counts"]),
                            readings_outside_limits=outside))
        cases += [(drawing, before), (built, after)]
    return dict(version="1", summary=summary, effects=effects, records=records, readings=readings,
                aggregation=aggregation), cases


def _number(value, digits=6, sign=False):
    return "—" if value is None else f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"


def render(result, plan, measurements):
    def table(head, rows):
        return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
                + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>"
                                                   for r in rows) + "</tbody></table></div>")

    summary = [[escape(r["phase"]), _number(r["drawing_counts"]), _number(r["as_built_counts"]),
                _number(r["delta_counts"], sign=True), r["changed_rows"]] for r in result["summary"]]
    records = [[escape(r["record"]), escape(r["effect"]), escape(r["dimension"]), f'{r["readings"]} for {r["count"]}',
                f'{r["drawing_value"]:g}', f'{r["as_built_value"]:.4g} ({escape(r["reduction"])})',
                f'{r["min_value"]:.4g} to {r["max_value"]:.4g}',
                "no limit" if r["outside_limits"] is None else f'{r["outside_limits"]} outside',
                escape(f'{r["drawing_revision"]} / {r["inspection_station"]}')] for r in result["records"]]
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
</style><h1>As built</h1>
""" + f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)} · {escape(measurements.article)} · " \
        f"{escape(measurements.id)}, {escape(measurements.date)}</p><aside>{escape(measurements.applicability)}" \
        "</aside>" + """
<p><a href="effects.csv">Every effect</a> · <a href="records.csv">Records</a> · <a href="readings.csv">Readings</a>
· <a href="aggregation.csv">Pricing by reading</a></p>
<h2>Drag counts, drawing and as built</h2>""" + table(
        ["Phase", "Drawing", "As built", "Change", "Rows changed"], summary) + """
<h2>Measured records</h2>
<p>Each record is reduced to one value by its stated statistic, which replaces the drawing value. Unmeasured rows
keep their drawing values. Readings outside the plan's tolerance are priced and flagged.</p>""" + table(
        ["Record", "Effect", "Dimension", "Readings for count", "Drawing", "As built", "Range", "Limits",
         "Drawing / station"], records) + """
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
    result, cases = _results(plan, load_measurements(out / "measurements.snapshot.json"))
    for case, evaluated in cases:
        if verify_results(out / case.case.id) != evaluated:
            raise ValueError(f"As-built replay mismatch for {case.case.id}")
    if load_data(out / "as_built.json") != result:
        raise ValueError("As-built replay mismatch")
    return len(cases)
