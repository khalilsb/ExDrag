"""Run or verify the one-group-at-a-time manufacturing sensitivity study."""
import argparse
from html import escape
import json
from pathlib import Path

import yaml

from exdrag.inventory import load_inventory
from exdrag.io import load_data
from exdrag.provenance import digest, serialize
from exdrag.sensitivity import analyze, expand_plan
from examples.atr42_inventory import INPUT, publish, summarize, verified_batch, write_csv

OUTPUT = Path("results/atr42_sensitivity")
FILES = ("plan.snapshot.json", "runs/study.manifest.json", "sensitivity.json",
         "rankings.csv", "index.html")
LABELS = {"rings": "Fuselage rings", "covers": "Wing access covers", "doors": "Door edges",
          "cowl_finish": "Cowl finish", "tail_panels": "Tail panels", "cowl_joints": "Cowl joints"}


def _link(case_id, label):
    return f'<a href="runs/{escape(case_id)}/summary.html">{escape(label)}</a>'


def _bars(row, scale):
    bars = []
    for level in ("low", "high"):
        delta = row[f"{level}_delta_counts"]
        width = abs(delta) / scale * 50
        left = 50 - width if delta < 0 else 50
        bars.append(f'<i class="{level}" style="left:{left:.5f}%;width:{width:.5f}%"></i>')
    return '<div class="bars" aria-hidden="true">' + "".join(bars) + '</div>'


def _panel(summary, rows, checks, scale):
    lines = []
    for r in rows:
        label = escape(LABELS.get(r["group"], r["group"]))
        unit = "µm" if r["unit"] == "um" else "mm"
        limits = " / ".join(f"{r[k]:g}" for k in ("low", "nominal", "high"))
        low = _link(r["low_case_id"], f"{r['low_delta_counts']:+.6f}")
        high = _link(r["high_case_id"], f"{r['high_delta_counts']:+.6f}")
        lines.append(f"""<tr><td>{r['rank']}</td><td><details><summary>{label}</summary>
        <small>{escape(r['dimension'])} · {escape(r['drawing_revision'])}<br>
        {escape(r['inspection_station'])}<br>{escape(r['effects'].replace('|', ', '))}</small>
        </details></td><td>{limits} {unit}</td><td>{_bars(r, scale)}</td>
        <td>{low}</td><td>{high}</td><td><strong>{r['range_counts']:.6f}</strong></td></tr>""")
    check_rows = []
    for c in checks:
        link = _link(c["case_id"], c["scenario"])
        check_rows.append(f"""<tr><td>{link}</td><td>{c['combined_counts']:+.6f}</td>
        <td>{c['isolated_sum_counts']:+.6f}</td><td>{c['residual_counts']:+.2e}</td>
        <td>{c['status']}</td></tr>""")
    phase = escape(summary["phase"])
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
    <div class="scroll"><table><thead><tr><th>Rank</th><th>Group</th>
    <th>Low / nominal / high</th><th>Δ counts from nominal</th><th>Low Δ</th>
    <th>High Δ</th><th>Range</th></tr></thead><tbody>{''.join(lines)}</tbody></table></div>
    {reconciliation}</section>"""


def render(plan, batch, rankings, checks):
    summary = {s["phase"]: s for s, *_ in batch if s["scenario"] == "nominal"}
    scale = max(abs(r[f"{k}_delta_counts"]) for r in rankings for k in ("low", "high"))
    panels, links = [], []
    for phase in plan.points:
        links.append(f'<a href="#phase-{phase}">{phase.capitalize()}</a>')
        panels.append(_panel(summary[phase], [r for r in rankings if r["phase"] == phase],
                             [c for c in checks if c["phase"] == phase], scale or 1))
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
    .bars{position:relative;min-width:200px;height:26px;background:linear-gradient(to right,
    #f0f5f7 49.7%,#71889a 49.7%,#71889a 50.3%,#f0f5f7 50.3%)}i{display:inline-block;
    width:14px;height:10px;border-radius:2px}.bars i{position:absolute}.low{background:#007c70;top:2px}
    .high{background:#c76921;bottom:2px}h3{margin-top:25px}
    </style><header><strong>EXDRAG / MANUFACTURING</strong><h1>Tolerance sensitivity</h1>""" + (
        f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)}</p></header>"
        + "<nav>" + "".join(links) + """<a href="rankings.csv">Rankings and slopes</a>
        <a href="runs/effects.csv">Physical effects</a><a href="runs/index.html">All cases</a></nav>
        <aside>Partial screening estimates. Assumed limits have no assigned probability.
        Unpriced effects are excluded. Rankings depend on the selected ranges.</aside>
        <p>Each group moves alone. Range spans the smallest to largest of the three sampled drag values.
        Expand a group for inspection details or select a delta to review the case.</p>
        <p><i class="low"></i> Low limit &nbsp; <i class="high"></i> High limit &nbsp; · &nbsp;
        Left reduces drag, right increases drag. All plots share a scale of ±"""
        + f"{scale:.6f} counts.</p>" + "".join(panels)
        + '<footer><a href="plan.snapshot.json">Source plan</a> · '
          '<a href="sensitivity.json">Numerical results</a></footer></html>')


def _files(plan):
    return (*FILES, "reconciliation.csv") if len(plan.scenarios) > 1 else FILES


def run(out=OUTPUT, path=INPUT):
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
    manifest.write_bytes(serialize({f: digest((out / f).read_bytes()) for f in _files(plan)}))
    return result


def verify(out):
    hashes = load_data(out / "sensitivity.manifest.json")
    plan = load_inventory(out / "plan.snapshot.json")
    files = _files(plan)
    if not isinstance(hashes, dict) or set(hashes) != set(files):
        raise ValueError("Unexpected or incomplete sensitivity manifest")
    for name in files:
        if digest((out / name).read_bytes()) != hashes[name]:
            raise ValueError(f"Sensitivity checksum mismatch for {name}")
    expanded, batch = verified_batch(out / "runs")
    if expanded != expand_plan(plan):
        raise ValueError("Expanded scenarios do not match source plan")
    rankings, checks = analyze(plan, batch)
    if load_data(out / "sensitivity.json") != dict(version="1", rankings=rankings, reconciliation=checks):
        raise ValueError("Sensitivity replay mismatch")
    return len(batch)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path, help="Check and replay the batch and rankings")
    args = parser.parse_args()
    try:
        if args.verify:
            if args.input or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} cases and their sensitivity results")
        else:
            destination = args.output or OUTPUT
            result = run(destination, args.input or INPUT)
            print(f"Saved {len(result['rankings'])} tolerance rankings in {destination}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
