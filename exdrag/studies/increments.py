"""Tabulate an inventory plan's drag increment over a grid of flight conditions, for a performance model.

The table is format-neutral. Altitude, speed and ISA offset are the only declared fields that reach a method, so
they are the continuous axes. Each plan phase is a categorical axis: its mass, attitude, flap, power and cooling
schedule are carried as labels and change no increment. A grid point whose priced effects differ from its phase's
own condition is left blank rather than reported with a hidden change of scope.
"""
from html import escape
from math import fsum
from typing import Literal

from pydantic import Field, model_validator

from ..accounting import evaluate
from ..artifacts import check_manifest, write_csv, write_manifest
from ..conditions import OperatingPoint, Point
from ..io import load_data
from ..provenance import digest, serialize
from ..records import Record
from ..svg import line_chart
from .plan import Name, load_inventory

AXES = ("altitude_ft", "ktas", "isa_offset_K")
# Inputs supplied at one condition. They are evaluated at every grid point but do not follow it.
HELD = ("step_curve", "groove_curve", "cavity_curve", "finish_patch", "cooling_stream", "installed_area")
TABLES = ("increments", "effects", "phases")
FILES = ("inventory.snapshot.json", "grid.snapshot.json", "increments.json", "index.html",
         *(f"{table}.csv" for table in TABLES))


def _ascending(values, name):
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError(f"{name} must be strictly increasing")


class Grid(Record):
    version: Literal["1"]
    id: Name
    applicability: str
    phases: list[Name] = Field(min_length=1)
    altitude_ft: list[float] = Field(min_length=1)
    ktas: list[float] | None = Field(default=None, min_length=1)
    mach: list[float] | None = Field(default=None, min_length=1)
    isa_offset_K: list[float] = Field(min_length=1)

    @model_validator(mode="after")
    def axes(self):
        if (self.ktas is None) == (self.mach is None):
            raise ValueError("Give the speed axis as either ktas or mach")
        speeds = self.ktas if self.mach is None else self.mach
        if min(speeds) <= 0:
            raise ValueError("Speeds must be positive; a drag table has no ground state")
        for name, values in (("altitude_ft", self.altitude_ft), ("speed", speeds),
                             ("isa_offset_K", self.isa_offset_K)):
            _ascending(values, name)
        if len(set(self.phases)) != len(self.phases):
            raise ValueError("Duplicate phase")
        return self

    def speed_axis(self):
        return ("ktas", self.ktas) if self.mach is None else ("mach", self.mach)


def load_grid(path):
    return Grid.model_validate(load_data(path))


def _ktas(altitude_ft, isa_offset_K, mach):
    """True airspeed for a Mach number at the offset temperature, through the same flow state the methods use."""
    unit = Point(altitude_ft=altitude_ft, ktas=1.0, isa_offset_K=isa_offset_K, source="grid").flow()["mach"]
    return mach / unit


def _check(plan, grid):
    for phase in grid.phases:
        if phase not in plan.points:
            raise ValueError(f"Unknown phase {phase}")
        if phase in plan.phase_stations:
            raise ValueError(f"Phase {phase} has fixed station overrides bound to its own condition; "
                             "they cannot follow the grid")


def _scope(result):
    return {r["effect"]: r["status"] for r in result["rows"] if r["action"] != "comparison"}, \
        tuple(result["missing_effects"])


def _scope_note(reference, result):
    (old, missing_old), (new, missing_new) = reference, _scope(result)
    notes = [f"{key} {old.get(key)} -> {new.get(key)}" for key in sorted(old.keys() | new.keys())
             if old.get(key) != new.get(key)]
    if missing_old != missing_new:
        notes.append("missing effects changed")
    return "; ".join(notes)


def _evaluate(plan, phase, altitude_ft, speed_axis, speed, isa_offset_K):
    """True airspeed, flight state and evaluated nominal case at one grid point, or why the model refuses it."""
    ktas, state = None, None
    try:
        ktas = speed if speed_axis == "ktas" else _ktas(altitude_ft, isa_offset_K, speed)
        data = plan.points[phase].model_dump()
        data.update(altitude_ft=altitude_ft, ktas=ktas, isa_offset_K=isa_offset_K)
        point = OperatingPoint.model_validate(data)
        state = point.derived(plan.baseline.S_ref_m2)
        result = evaluate(plan.model_copy(update={"points": {**plan.points, phase: point}}).build(phase, "nominal"))
    except ValueError as exc:
        errors = exc.errors()[0] if hasattr(exc, "errors") else None
        if errors is None:
            reason = str(exc)
        else:
            field = ".".join(str(part) for part in errors["loc"])
            reason = (f"{field}: " if field else "") + errors["msg"].removeprefix("Value error, ")
        return ktas, state, None, f"Refused: {reason}"
    return ktas, state, result, ""


def _snapshot(model):
    return (model.model_dump_json(indent=2) + "\n").encode()


def _held(plan):
    """Stations whose thickness stays fixed, and rows supplied at one condition, by phase-independent key."""
    case = plan.build(next(iter(plan.points)), "nominal")
    stations = {name: proxy.historical_edge_m for name, proxy in plan.stations.items()
                if proxy.historical_edge_m is not None}
    rows = {f.effect: f.geometry.type for f in case.features if f.action == "add" and f.geometry.type in HELD}
    return stations, rows


def _labels(plan, phase):
    """Declared fields that enter no method, as one row per phase."""
    point = plan.points[phase]
    derived = point.derived(plan.baseline.S_ref_m2)
    return dict(phase=phase, **{k: v for k, v in point.resolved(plan.baseline.S_ref_m2).items()
                                if k not in derived and k not in AXES and k != "source"})


def _results(plan, grid):
    _check(plan, grid)
    stations, held_rows = _held(plan)
    speed_name, speeds = grid.speed_axis()
    increments, effects, methods = [], [], {}
    identity = None
    for phase in grid.phases:
        reference = evaluate(plan.build(phase, "nominal"))
        scope = _scope(reference)
        for altitude in grid.altitude_ft:
            for speed in speeds:
                for offset in grid.isa_offset_K:
                    ktas, state, result, note = _evaluate(plan, phase, altitude, speed_name, speed, offset)
                    where = dict(phase=phase, altitude_ft=altitude, grid_speed=speed, isa_offset_K=offset)
                    state = state or {}
                    added = []
                    if result is not None:
                        identity = identity or {k: result[k] for k in ("package_version", "catalog_version",
                                                                       "catalog_sha256")}
                        note = _scope_note(scope, result)
                        added = [r for r in result["rows"] if r["action"] == "add"]
                    total = result["evaluated_subtotal"] if not note else dict.fromkeys(
                        ("force_N", "drag_area_m2", "delta_cd", "counts"))
                    held = [r["counts"] for r in added if r["effect"] in held_rows and r["counts"] is not None]
                    increments.append(dict(
                        **where, ktas=ktas, mach=state.get("mach"), speed_m_s=state.get("speed_m_s"), q_Pa=state.get("q_Pa"),
                        rho_kg_m3=state.get("rho_kg_m3"), Re_ref=state.get("Re_ref"), CL=state.get("CL"),
                        in_scope=not note, force_N=total["force_N"], drag_area_m2=total["drag_area_m2"],
                        delta_cd=total["delta_cd"], counts=total["counts"], held_counts=None if note else fsum(held),
                        priced_rows=None if result is None else sum(r["force_N"] is not None for r in added),
                        unresolved_rows=None if result is None else len(result["unresolved"]),
                        coverage=None if result is None else result["coverage"], scope_note=note))
                    for r in added:
                        effects.append(dict(**where, effect=r["effect"], zone=r["zone"], method=r["method"],
                                            status=r["status"], counts=r["counts"]))
                    if not note:
                        for r in added:
                            if r["force_N"] is not None:
                                methods[r["method"]] = methods.get(r["method"], 0) + 1
    if identity is None:
        raise ValueError("The model refuses every point of the grid")
    metadata = dict(**identity, plan_sha256=digest(_snapshot(plan)), grid_sha256=digest(_snapshot(grid)),
                    grid=grid.id, applicability=grid.applicability, plan=plan.id,
                    geometry_revision=plan.geometry_revision, scope_reference=plan.scope_reference,
                    flow_reference=plan.flow_reference, scenario="nominal", speed_axis=speed_name,
                    axes=list(AXES), not_in_any_method=sorted(k for k in _labels(plan, grid.phases[0]) if k != "phase"),
                    fixed_thickness_stations=stations, held_rows=held_rows,
                    methods=dict(sorted(methods.items())))
    return dict(version="1", metadata=metadata, increments=increments, effects=effects,
                phases=[_labels(plan, phase) for phase in grid.phases])


def _number(value, digits=6):
    return "—" if value is None else f"{value:.{digits}f}"


def render(result, plan, grid):
    speed_name, speeds = grid.speed_axis()
    meta = result["metadata"]
    sections = []
    for phase in grid.phases:
        for offset in grid.isa_offset_K:
            rows = [r for r in result["increments"] if r["phase"] == phase and r["isa_offset_K"] == offset]
            head = "".join(f"<th>{speed:g}</th>" for speed in speeds)
            body = "".join(
                f"<tr><th>{altitude:g}</th>" + "".join(
                    f"<td>{_number(r['counts'], 4)}</td>" for r in rows if r["altitude_ft"] == altitude) + "</tr>"
                for altitude in grid.altitude_ft)
            lines = [(f"{altitude:,.0f} ft", [(r["grid_speed"], r["counts"]) for r in rows
                                               if r["altitude_ft"] == altitude]) for altitude in grid.altitude_ft]
            chart = "" if all(y is None for _, pts in lines for _, y in pts) else line_chart(
                lines, title=f"{phase.capitalize()}, ISA {offset:+g} K", ylabel="Drag counts",
                xlabel="Mach" if speed_name == "mach" else "KTAS", ids=(f"{phase}{offset:+g}-t", f"{phase}{offset:+g}-d"),
                description="Evaluated drag counts against speed, one line per altitude. A gap is a blank point.")
            sections.append(f"<h3>{escape(phase)}, ISA {offset:+g} K</h3>{chart}<div class=\"scroll\"><table><thead><tr>"
                            f"<th>Altitude ft \\ {speed_name}</th>{head}</tr></thead><tbody>{body}</tbody></table></div>")
    blank = sum(not r["in_scope"] for r in result["increments"])
    held = ", ".join(f"{escape(k)} ({escape(v)})" for k, v in meta["held_rows"].items()) or "none"
    fixed = ", ".join(f"{escape(k)} ({v * 1e3:g} mm)" for k, v in meta["fixed_thickness_stations"].items()) or "none"
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ExDrag | Increment table</title><style>
body{font:16px/1.55 system-ui;color:#173547;background:#f8fafb;max-width:1100px;margin:4% auto;padding:0 3%}
h1,h2{line-height:1.2}a{color:#00685c}.scroll{overflow:auto}table{border-collapse:collapse}
th,td{padding:6px 10px;border-bottom:1px solid #dce6ec;text-align:right;white-space:nowrap}
thead th{background:#173547;color:white}aside{padding:12px;background:#fff4df;border-left:4px solid #b67425}
svg{max-width:100%;height:auto;display:block;margin:12px 0}</style><h1>Drag increment table</h1>
""" + (f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)} · ExDrag {escape(meta['package_version'])}"
       f" · catalog {escape(meta['catalog_version'])}</p><aside>{escape(grid.applicability)}</aside>"
       "<p><a href=\"increments.csv\">Increments</a> · <a href=\"effects.csv\">By effect</a> · "
       "<a href=\"phases.csv\">Phase labels</a> · <a href=\"increments.json\">Everything</a></p>"
       "<h2>Drag counts</h2><p>Evaluated subtotal of the nominal scenario. Mass, attitude, flap, power and "
       "cooling are labels of each phase; they enter no method, so the increment does not depend on them or "
       f"on C<sub>L</sub>. A dash is a point whose priced effects differ from its phase's own condition "
       f"({blank} of {len(result['increments'])}).</p>" + "".join(sections) +
       f"<h2>Held fixed across the grid</h2><p>Stations of fixed thickness: {fixed}.</p>"
       f"<p>Rows supplied at one condition: {held}. Their counts are in <code>held_counts</code>.</p></html>")


def run(out, inventory_path, grid_path):
    plan, grid = load_inventory(inventory_path), load_grid(grid_path)
    result = _results(plan, grid)
    out.mkdir(parents=True, exist_ok=False)
    for filename, model in (("inventory.snapshot.json", plan), ("grid.snapshot.json", grid)):
        (out / filename).write_bytes(_snapshot(model))
    for table in TABLES:
        write_csv(out / f"{table}.csv", result[table])
    (out / "increments.json").write_bytes(serialize(result))
    (out / "index.html").write_bytes(render(result, plan, grid).encode())
    write_manifest(out / "increments.manifest.json", out, FILES)
    return result


def verify(out):
    """Check hashes, then recompute every grid point from the saved inputs. Returns the number of points."""
    check_manifest(out, load_data(out / "increments.manifest.json"), FILES, "increments")
    result = _results(load_inventory(out / "inventory.snapshot.json"), load_grid(out / "grid.snapshot.json"))
    if load_data(out / "increments.json") != result:
        raise ValueError("Increment table replay mismatch")
    return len(result["increments"])
