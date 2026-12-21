"""Rank one-group-at-a-time manufacturing changes and check combined scenarios against them."""
from html import escape
import json

from ..artifacts import check_manifest, write_csv, write_manifest
from ..io import load_data
from ..provenance import serialize
from ..roughness import CRITICAL_ONSET_KS_PLUS
from ..svg import SERIES, bar_chart
from .inventory import publish, summarize, verified_batch
from .plan import load_inventory
from .ranking import analyze, expand_plan

FILES = ("plan.snapshot.json", "runs/study.manifest.json", "sensitivity.json",
         "rankings.csv", "index.html")


def _link(case_id, label):
    return f'<a href="runs/{escape(case_id)}/summary.html">{escape(label)}</a>'


def _tornado(phase, rows):
    return bar_chart([(r["group"].replace("_", " ").capitalize(), (r["low_delta_counts"], r["high_delta_counts"]))
                      for r in rows], title=f"{phase.capitalize()}: change from nominal at each limit",
                     unit="Change in drag, counts", ids=(f"{phase}-t", f"{phase}-d"),
                     series=[("Low limit", SERIES[0]), ("High limit", SERIES[1])], fmt=lambda v: f"{v:+.4f}",
                     description="Change in evaluated drag counts when each tolerance group moves alone to its "
                                 "low or high limit, ranked by range.")


def _alternative(row):
    if row["critical_onset_range_counts"] is None:
        return "Not available"
    rank = "" if row["critical_onset_rank"] is None else f" ({row['critical_onset_rank']})"
    return f"{row['critical_onset_range_counts']:.6f}{rank}"


def _panel(summary, rows, checks):
    lines = []
    for r in rows:
        label = escape(r["group"].replace("_", " ").capitalize())
        unit = "µm" if r["unit"] == "um" else "mm"
        limits = " / ".join(f"{r[k]:g}" for k in ("low", "nominal", "high"))
        low = _link(r["low_case_id"], f"{r['low_delta_counts']:+.6f}")
        high = _link(r["high_case_id"], f"{r['high_delta_counts']:+.6f}")
        lines.append(f"""<tr><td>{r['rank']}</td><td><details><summary>{label}</summary>
        <small>{escape(r['dimension'])} · {escape(r['drawing_revision'])}<br>
        {escape(r['inspection_station'])}<br>{escape(r['effects'].replace('|', ', '))}</small>
        </details></td><td>{limits} {unit}</td>
        <td>{low}</td><td>{high}</td><td><strong>{r['range_counts']:.6f}</strong></td>
        <td>{_alternative(r)}</td></tr>""")
    check_rows = []
    for c in checks:
        link = _link(c["case_id"], c["scenario"])
        check_rows.append(f"""<tr><td>{link}</td><td>{c['combined_counts']:+.6f}</td>
        <td>{c['isolated_sum_counts']:+.6f}</td><td>{c['residual_counts']:+.2e}</td>
        <td>{c['status']}</td></tr>""")
    phase = escape(summary["phase"])
    def named(state):
        return ", ".join(escape(r["group"].replace("_", " ")) for r in rows if r["regime_dependent"] is state)
    regime = (f"Regime-dependent: {named(True) or 'none'}." if not named(None) else
              f"Critical onset not available above onset for: {named(None)}. No alternative rank.")
    regime = ("<p>Critical onset is a comparison only: every rough wall is hydraulically smooth below "
              f"ks+ {CRITICAL_ONSET_KS_PLUS:g}. The priced rank uses gradual onset. {regime}</p>")
    nominal = _link(summary["case_id"], f"{summary['subtotal_counts']:.6f} counts")
    reconciliation = ""
    if checks:
        reconciliation = """<h3>Combined scenarios</h3>
        <div class="scroll"><table><thead><tr><th>Scenario</th><th>Combined Δ</th>
        <th>Sum of isolated Δ</th><th>Residual</th><th>Result</th></tr></thead>
        <tbody>""" + "".join(check_rows) + """</tbody></table></div>
        <p>Residual in counts equals the combined change minus the isolated sum.
        An interaction means the isolated changes alone do not reproduce this scenario.</p>"""
    return f"""<section id="phase-{phase}">
    <h2>{phase.capitalize()} <span> · {summary['altitude_ft']:,.0f} ft · {summary['ktas']:g} KTAS
    · Mach {summary['mach']:.3f}</span></h2>
    <p>Nominal subtotal {nominal} · {summary['evaluated']} evaluated · {summary['included']} included
    · {summary['unresolved']} unresolved · {summary['missing']} missing</p>
    {_tornado(summary['phase'], rows)}
    <div class="scroll"><table><thead><tr><th>Rank</th><th>Group</th>
    <th>Low / nominal / high</th><th>Low Δ</th>
    <th>High Δ</th><th>Range</th><th>Critical onset range (rank)</th></tr></thead>
    <tbody>{''.join(lines)}</tbody></table></div>
    {regime}{reconciliation}</section>"""


def render(plan, batch, rankings, checks):
    summary = {s["phase"]: s for s, *_ in batch if s["scenario"] == "nominal"}
    panels, links = [], []
    for phase in plan.points:
        links.append(f'<a href="#phase-{phase}">{phase.capitalize()}</a>')
        panels.append(_panel(summary[phase], [r for r in rankings if r["phase"] == phase],
                             [c for c in checks if c["phase"] == phase]))
    if checks:
        links.append('<a href="reconciliation.csv">Combined checks</a>')
    return """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ExDrag | Manufacturing sensitivity</title><style>
    *{box-sizing:border-box}body{font:16px/1.5 system-ui;color:#163449;background:#f3f7f8;
    max-width:1200px;margin:3% auto;padding:0 2%}h1,h2,h3{line-height:1.2;margin:12px 0}
    header{border-top:5px solid #087568;padding-top:15px}header strong{letter-spacing:2px}
    a,strong{color:#00675d}nav{display:flex;gap:18px;flex-wrap:wrap}
    section{background:white;padding:18px 24px;margin:22px 0;border:1px solid #dae4eb;border-radius:10px}
    section:target{border-color:#168c7d}span,small{font-size:14px;font-weight:400;color:#466479}
    .scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;
    font-variant-numeric:tabular-nums}th,td{white-space:nowrap;text-align:right;padding:12px 9px;
    border-bottom:1px solid #dbe4ea}th{background:#15394f;color:white;font-weight:550}
    th:first-child,td:first-child,summary,details{text-align:left}summary{cursor:pointer;font-weight:600}
    details small{display:block;white-space:normal;width:220px}tr:hover{background:#f1f8f7}
    aside{border-left:4px solid #cb8127;background:#fff4dc;padding:14px;margin:18px 0}
    h3{margin-top:25px}svg{max-width:100%;height:auto;display:block;margin:12px 0}
    </style><header><strong>EXDRAG / MANUFACTURING</strong><h1>Tolerance sensitivity</h1>""" + (
        f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)}</p></header>"
        + "<nav>" + "".join(links) + """<a href="rankings.csv">Rankings and slopes</a>
        <a href="runs/effects.csv">Physical effects</a><a href="runs/index.html">All cases</a></nav>
        <aside>Partial screening estimates. Assumed limits have no assigned probability.
        Unpriced effects are excluded. Rankings depend on the selected ranges.</aside>
        <p>Each group moves alone. Range spans the smallest to largest of the three sampled drag values.
        Expand a group for inspection details or select a delta to review the case.</p>
        <p>In each chart, left of zero reduces drag and right increases it.</p>""" + "".join(panels)
        + '<footer><a href="plan.snapshot.json">Source plan</a> · '
          '<a href="sensitivity.json">Numerical results</a></footer></html>')


def _files(plan):
    return (*FILES, "reconciliation.csv") if len(plan.scenarios) > 1 else FILES


def run(out, path):
    """Expand the plan at path to isolated limits, evaluate, rank and save in out."""
    plan = load_inventory(path)
    expanded = expand_plan(plan)
    batch = list(summarize(expanded))
    rankings, checks = analyze(plan, batch)
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / "sensitivity.manifest.json"
    manifest.unlink(missing_ok=True)
    publish(out / "runs", expanded, batch)
    (out / "plan.snapshot.json").write_bytes((json.dumps(plan.model_dump(), indent=2) + "\n").encode())
    result = dict(version="1", rankings=rankings, reconciliation=checks)
    (out / "sensitivity.json").write_bytes(serialize(result))
    write_csv(out / "rankings.csv", rankings)
    if checks:
        write_csv(out / "reconciliation.csv", checks)
    (out / "index.html").write_bytes(render(plan, batch, rankings, checks).encode())
    write_manifest(manifest, out, _files(plan))
    return result


def verify(out):
    """Return the number of cases after checking hashes and replaying the batch and rankings."""
    hashes = load_data(out / "sensitivity.manifest.json")
    plan = load_inventory(out / "plan.snapshot.json")
    files = _files(plan)
    check_manifest(out, hashes, files, "sensitivity")
    expanded, batch = verified_batch(out / "runs")
    if expanded != expand_plan(plan):
        raise ValueError("Expanded scenarios do not match source plan")
    rankings, checks = analyze(plan, batch)
    if load_data(out / "sensitivity.json") != dict(version="1", rankings=rankings, reconciliation=checks):
        raise ValueError("Sensitivity replay mismatch")
    return len(batch)

