"""Compare verified run ledgers by physical effect, keeping coverage separate from drag."""
from html import escape
from math import fsum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from .accounting import normalize
from .artifacts import check_manifest, write_csv, write_manifest
from .io import load_case, load_data, verify_results
from .matching import DATUM, require_matched
from .provenance import digest, serialize
from .records import Record
from .svg import waterfall

Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
FILES = ("comparison.json", "effects.csv", "comparison.html")


class BaselineBridge(Record):
    """Signed baseline counts on the common area, bound to these two input snapshots."""
    version: Literal["1"]
    before_input_sha256: Hash
    after_input_sha256: Hash
    before_counts: float
    after_counts: float
    evidence: str


def _read(folder):
    report = verify_results(folder)
    model = load_case(Path(folder) / "case.snapshot.json")
    if digest(serialize(model.model_dump(mode="json"))) != report["input_sha256"]:
        raise ValueError("Snapshot changed or is incompatible with this case reader")
    if not model.study:
        raise ValueError("Both runs require a study with operating point and expected effects")
    return model, report


def _match(a, b, left, right):
    require_matched(a, b, ("configuration", "operating_point", "flow_reference"), baseline=DATUM)
    if a.case.q_inf_Pa <= 0:
        raise ValueError("Comparing drag counts requires positive dynamic pressure")
    for field in ("package_version", "catalog_sha256"):
        if left[field] != right[field]:
            raise ValueError(f"Different {field}. Replay both configurations with one solver.")


def _index(model, report):
    # A combined estimate has exactly one numerical row, even if it covers many keys.
    primary = {}
    for row in report["rows"]:
        if row["action"] == "comparison":
            continue
        for key in (row["effect"], *filter(None, row["covers"].split("|"))):
            if key in primary:
                raise ValueError(f"Duplicate physical key {key}")
            primary[key] = row
    for key in model.baseline.embedded_effects:
        if key not in primary or primary[key]["action"] != "included":
            raise ValueError(f"Missing included row for embedded effect {key}")
    return primary


def _classify(key, old, new, was_embedded, now_embedded):
    if old is None or new is None:
        if old is None and new is None:
            return "missing"
        return "added" if new else "removed"
    if old["effect"] != new["effect"] or set(old["covers"].split("|")) != set(new["covers"].split("|")):
        return "regrouped"
    if any(old[f] != new[f] for f in ("zone", "count")):
        return "installation_changed"
    if was_embedded != now_embedded:
        active, included = (new, old) if was_embedded else (old, new)
        if active["action"] == "add" and active["force_N"] is not None and included["action"] == "included":
            return "baseline_transfer"
        return "reclassified"
    if old["status"] == "unresolved" and new["force_N"] is not None:
        return "newly_resolved"
    if new["status"] == "unresolved" and old["force_N"] is not None:
        return "newly_unresolved"
    if old["owner"] != new["owner"]:
        return "owner_changed"
    if any(old[f] != new[f] for f in ("action", "status", "geometry", "station")):
        return "reclassified"
    # Fig. 10 embeds the physical sketch in the method ID. A different profile
    # is the intended geometry comparison in the archived sharp/bevel/round study.
    if old["method"] != new["method"] and old["geometry"] != "sheet_joint":
        return "reclassified"
    if key != old["effect"]:
        return "covered"
    if old["force_N"] is None:
        return old["status"]
    return "changed" if old["force_N"] != new["force_N"] else "unchanged"


def _side(key, row, expected, embedded):
    data = dict(expected=key in expected, embedded=key in embedded)
    for field in ("id", "effect", "status", "owner", "action", "method", "count", "zone",
                  "station", "evidence", "note", "force_N", "counts"):
        data[field] = row[field] if row else None
    if row and row["effect"] != key:
        data.update(force_N=None, counts=None)
    return data


def _identity(report):
    return {k: report[k] for k in ("case", "baseline", "input_sha256", "package_version",
                                    "catalog_sha256", "coverage", "unresolved", "missing_effects",
                                    "evaluated_subtotal", "study")}


def compare_saved(before, after, *, bridge=None):
    """Return after minus before. Only matched, priced primary rows get individual deltas."""
    a, left = _read(before)
    b, right = _read(after)
    _match(a, b, left, right)
    old, new = _index(a, left), _index(b, right)
    expected_a, expected_b = set(a.study.expected_effects), set(b.study.expected_effects)
    embedded_a, embedded_b = set(a.baseline.embedded_effects), set(b.baseline.embedded_effects)
    if bridge is not None:
        bridge = BaselineBridge.model_validate(bridge)
        if (bridge.before_input_sha256, bridge.after_input_sha256) != (
                left["input_sha256"], right["input_sha256"]):
            raise ValueError("Baseline bridge does not match the ordered input hashes")

    blockers = []
    if a.study.scope_reference != b.study.scope_reference or expected_a != expected_b:
        blockers.append("Declared scope changed")
    if left["missing_effects"] or right["missing_effects"]:
        blockers.append("Missing expected effects")
    if not bridge and (a.baseline.id != b.baseline.id or embedded_a != embedded_b):
        blockers.append("Baseline change requires an evidenced bridge")

    rows, forces = [], []
    for key in sorted(old.keys() | new.keys() | expected_a | expected_b):
        r, s = old.get(key), new.get(key)
        change = _classify(key, r, s, key in embedded_a, key in embedded_b)
        row = dict(effect=key, change=change, delta_N=None, delta_counts=None)
        for prefix, data in (("before", _side(key, r, expected_a, embedded_a)),
                             ("after", _side(key, s, expected_b, embedded_b))):
            row.update({f"{prefix}_{k}": v for k, v in data.items()})
        if change in ("unchanged", "changed"):
            row.update(delta_N=s["force_N"]-r["force_N"], delta_counts=s["counts"]-r["counts"])
            forces.append(row["delta_N"])
        elif change not in ("included", "unresolved", "covered", "baseline_transfer"):
            blockers.append(f"{key}: {change}")
        rows.append(row)

    q, area = a.case.q_inf_Pa, a.baseline.S_ref_m2
    matched = normalize(fsum(forces), q, area) if forces else None
    reconstructed = None
    if not blockers and bridge:
        # Sum actual ledger terms. An empty set of additions contributes no terms.
        # Never assign an individual zero to an included or unresolved effect.
        terms = [bridge.after_counts, -bridge.before_counts]
        for sign, report in ((-1, left), (1, right)):
            terms.extend(sign*r["counts"] for r in report["rows"]
                         if r["action"] == "add" and r["counts"] is not None)
        reconstructed = normalize(fsum(terms)*q*area/1e4, q, area)
    return dict(version="2", undeclared_conditions=left["undeclared_conditions"], before=_identity(left), after=_identity(right),
                S_ref_m2=area, q_inf_Pa=q, rows=rows, blockers=blockers,
                matched_effect_delta=matched, fixed_scope_delta=matched if not blockers and not bridge else None,
                bridge=bridge.model_dump() if bridge else None, reconstructed_delta=reconstructed)


def render_comparison(report):
    """A readable page: the priced changes as a waterfall, then everything that has no individual delta."""
    def fmt(v):
        return "—" if v is None else f"{v:+.6f}"
    priced = sorted((r for r in report["rows"] if r["delta_counts"] is not None and r["delta_counts"] != 0),
                    key=lambda r: (-abs(r["delta_counts"]), r["effect"]))
    other = [r for r in report["rows"] if r["delta_counts"] is None]
    same = sum(r["delta_counts"] == 0 for r in report["rows"] if r["delta_counts"] is not None)
    chart = "" if not priced else waterfall(
        [(r["effect"], r["delta_counts"]) for r in priced], title="Change in drag by physical effect",
        unit="Change in drag, counts", ids=("ct", "cd"), total="Matched-effect total",
        description="Each priced effect that changed, from after minus before, accumulated to the matched total.")
    totals = "".join(f"<tr><td>{label}</td><td>{fmt(None if d is None else d['counts'])}</td></tr>" for label, d in (
        ("Matched-effect delta", report["matched_effect_delta"]), ("Fixed-scope delta", report["fixed_scope_delta"]),
        ("Reconstructed delta", report["reconstructed_delta"])))
    blockers = "".join(f"<li>{escape(b)}</li>" for b in report["blockers"])
    rows = "".join(f"<tr><td>{escape(r['effect'])}</td><td>{escape(r['change'])}</td>"
                   f"<td>{escape(str(r['before_status']))}</td><td>{escape(str(r['after_status']))}</td></tr>"
                   for r in other)
    return ("""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ExDrag | Comparison</title><style>
body{font:16px/1.55 system-ui;color:#173547;background:#f8fafb;max-width:1000px;margin:4% auto;padding:0 3%}
table{border-collapse:collapse;width:100%}th,td{padding:8px 10px;border-bottom:1px solid #dce6ec;text-align:left}
th{background:#173547;color:white}aside{padding:12px;background:#fff4df;border-left:4px solid #b67425}
svg{max-width:100%;height:auto;display:block;margin:12px 0}</style><h1>Comparison, after minus before</h1>"""
            f"<p>Before: {escape(report['before']['case'])} · after: {escape(report['after']['case'])}</p>"
            + (f"<aside>Blocked: no fixed-scope delta.<ul>{blockers}</ul></aside>" if blockers else "")
            + f"<table><tr><th>Total</th><th>Counts</th></tr>{totals}</table>" + chart
            + f"<p>{same} priced effects unchanged.</p>"
            + ("" if not other else "<h2>Effects with no individual delta</h2><table><tr><th>Effect</th><th>Change"
               f"</th><th>Before</th><th>After</th></tr>{rows}</table>")
            + '<p><a href="effects.csv">Every effect</a> · <a href="comparison.json">Full result</a></p></html>')


def write_comparison(report, directory):
    """Publish a comparison to a fresh directory, preserving both input bundles."""
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=False)
    (out / "comparison.json").write_bytes(serialize(report))
    write_csv(out / "effects.csv", report["rows"])
    (out / "comparison.html").write_bytes(render_comparison(report).encode())
    write_manifest(out / "comparison.manifest.json", out, FILES)


def verify_comparison(directory, *, runs=None):
    """Check the export and optionally repeat the comparison from its two run folders."""
    out = Path(directory)
    check_manifest(out, load_data(out / "comparison.manifest.json"), FILES, "comparison")
    saved = load_data(out / "comparison.json")
    if runs is not None and compare_saved(*runs, bridge=saved["bridge"]) != saved:
        raise ValueError("Comparison does not match supplied runs")
    return saved
