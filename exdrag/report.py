"""Standalone audit summary with charts and signed bars. All values are escaped before rendering."""
from html import escape

from .svg import bar_chart


def _by(rows, key):
    """Counts summed per value of key, largest magnitude first, ties by name."""
    totals = {}
    for r in rows:
        totals[r[key] or "none"] = totals.get(r[key] or "none", 0.0) + r["counts"]
    return sorted(totals.items(), key=lambda kv: (-abs(kv[1]), kv[0]))


def charts(report, active):
    """Where the evaluated drag sits: by zone and by method. Empty when counts are undefined."""
    added = [r for r in active if r["action"] == "add"]
    if not added or any(r["counts"] is None for r in added):
        return ""
    parts = ['<h2>Where the drag is</h2><div class="charts">']
    zones = sorted(((z, t["counts"]) for z, t in report["zones"].items() if t), key=lambda kv: (-abs(kv[1]), kv[0]))
    parts.append(bar_chart([(z, (c,)) for z, c in zones], title="Evaluated drag by zone", unit="Counts",
                           description="Sum of the priced rows in each zone, in drag counts on the reference area.",
                           ids=("zt", "zd")))
    parts.append(bar_chart([(m, (c,)) for m, c in _by(added, "method")], title="Evaluated drag by method",
                           unit="Counts", ids=("mt", "md"),
                           description="Sum of the priced rows priced by each method, in drag counts."))
    parts.append("</div>")
    return "".join(parts)


def coverage(report):
    rows = report["rows"]
    tiles = (("Priced rows", sum(r["action"] == "add" and r["status"] in ("supplied", "screening") for r in rows)),
             ("Held elsewhere", sum(r["action"] == "included" for r in rows)),
             ("Unresolved", len(report["unresolved"])),
             ("Missing", len(report.get("missing_effects") or [])))
    return ('<section class="cover">' + "".join(f"<article>{label}<strong>{n}</strong></article>" for label, n in tiles)
            + "</section>")


def render(report):
    def fmt(number, digits=5):
        return "—" if number is None else f"{number:,.{digits}f}"

    active = [r for r in report["rows"] if r["status"] in ("supplied", "screening")]
    other = [r for r in report["rows"] if r["status"] not in ("supplied", "screening")]
    active.sort(key=lambda r: abs(r["force_N"]), reverse=True)
    maximum = max((abs(r["force_N"]) for r in active), default=0) or 1
    total = report["evaluated_subtotal"] or {}
    parts = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Incremental drag summary</title>
<style>
*{box-sizing:border-box} body{max-width:1080px;margin:auto;padding:4% 3%;
font:15px/1.5 system-ui,sans-serif;color:#173345;background:#fafbf9}
header{border-top:5px solid #087363;padding-top:18px;color:#067566;letter-spacing:.1em}
h1{font-size:32px;letter-spacing:-.03em;margin:8px 0} h2{font-size:19px;margin:30px 0 8px}
small,footer{display:block;color:#526775;font-size:13px;overflow-wrap:anywhere}
section{display:flex;gap:16px;flex-wrap:wrap;margin:20px 0}
article{min-width:160px;flex:1;background:#e8f3f0;padding:14px}
strong{font-size:24px;display:block;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse} th,td{border-bottom:1px solid #cad6d9;text-align:left;
padding:10px 5px;vertical-align:top}td.r,th.r{text-align:right;font-variant-numeric:tabular-nums}
div.scroll{overflow:auto}.plot{width:19%;min-width:110px;vertical-align:middle}
.bar{position:relative;height:14px;background:linear-gradient(90deg,#e4edee 49.6%,#69838d 49.6% 50.4%,#e4edee 50.4%)}
i{position:absolute;height:100%;background:#087363}.neg{background:#505e9a}
aside{padding:12px;border-left:4px solid #ae6115;background:#fff1d9}
footer{margin-top:28px}svg{max-width:100%;height:auto}.charts{display:grid;gap:12px}
.cover article{background:#f1f4f6}tr{break-inside:avoid}@media print{body{padding:0;font-size:12px}*{print-color-adjust:exact}}
</style><header>EXDRAG &nbsp; / &nbsp; INCREMENTAL DRAG</header>"""]
    parts.append(f'<h1>{escape(report["case"])}</h1>Baseline {escape(report["baseline"])}'
                 f' &nbsp; · &nbsp; S<sub>ref</sub> {report["S_ref_m2"]:g} m²'
                 f' &nbsp; · &nbsp; q<sub>∞</sub> {report["q_inf_Pa"]:g} Pa')
    study = report.get("study")
    if study:
        point, state = study["operating_point"], report["flight_state"]
        parts.append(f'<p>{escape(study["configuration"])} · {escape(study["geometry_revision"])}</p>')
        offset = f' {point["isa_offset_K"]:+g} K' if point["isa_offset_K"] else ''
        line = [f'{point["altitude_ft"]:,.0f} ft ISA{offset}', f'{point["ktas"]:g} KTAS', f'Mach {state["mach"]:.3f}']
        for value, text in ((state["CL"], "C<sub>L</sub> {:.3f}"), (point["alpha_deg"], "α {:g}°"),
                            (point["beta_deg"], "β {:g}°"), (point["cg_percent_mac"], "CG {:g}% MAC"),
                            (point["flap_deg"], "Flap {:g}°"), (point["elevator_deg"], "Elevator {:g}°")):
            if value is not None:
                line.append(text.format(value))
        for position, prop in (point["propellers"] or {}).items():
            line.append(f'{escape(position)} {prop["power_W"]:,.0f} W at {prop["rpm"]:,.0f} rpm')
        for key in ("angle_reference", "trim_reference", "cooling_schedule"):
            if point[key]:
                line.append(escape(point[key]))
        parts.append('<p>' + ' · '.join(line) + f'<small>{escape(point["source"])}</small></p>')
        if report["undeclared_conditions"]:
            parts.append('<small>Undeclared flight conditions — '
                         + escape(', '.join(report["undeclared_conditions"])) + '</small>')
    if report.get("missing_effects"):
        parts.append('<aside>Incomplete scope. Missing expected effects — '
                     + escape(', '.join(report["missing_effects"])) + '</aside>')
    if report["unresolved"]:
        parts.append(f'<aside>Incomplete scope. Excluded unresolved effects '
                     f'({len(report["unresolved"])}) appear below.</aside>')
    parts.append('<section>')
    for label, key in (("Subtotal in counts", "counts"), ("Force in N", "force_N"),
                       ("Drag area in m²", "drag_area_m2")):
        parts.append(f'<article>{label}<strong>{fmt(total.get(key))}</strong></article>')
    parts.append('</section>' + coverage(report) + 'Only evaluated additions are summed. Screening estimates '
                 'require validation. Supplied values retain their input assumptions.')
    parts.append(charts(report, active))
    parts.append('<h2>Contributions by absolute force</h2><div class="scroll"><table>'
                 '<tr><th>Feature and zone</th><th>Method and source</th><th>Signed force</th>'
                 '<th class="r">N</th><th class="r">Counts</th></tr>')
    for r in active:
        force = r["force_N"]
        pos = 'left:50%' if force >= 0 else 'right:50%'
        color = '' if force >= 0 else 'neg'
        parts.append(f'<tr><td>{escape(r["id"])}<small>{escape(r["zone"])} × {r["count"]}'
                     f' · {r["status"]}</small></td><td>{escape(r["method"])}'
                     f'<small>{escape(r["source"])}<br>{escape(r["note"])}</small></td>'
                     f'<td class="plot"><div class="bar"><i class="{color}" style="{pos};'
                     f'width:{50*abs(force)/maximum:.5f}%"></i></div></td>'
                     f'<td class="r">{fmt(force,4)}</td><td class="r">{fmt(r["counts"])}</td></tr>')
    parts.append('</table></div>')
    if other:
        parts.append('<h2>Excluded from the subtotal</h2><div class="scroll"><table>'
                     '<tr><th>Feature</th><th>Status</th><th>Reason or reference</th></tr>')
        for r in other:
            parts.append(f'<tr><td>{escape(r["id"])}</td><td>{r["status"]}</td>'
                         f'<td>{escape(r["note"] or "")}</td></tr>')
        parts.append('</table></div>')
    parts.append(f'<footer>ExDrag {escape(report["package_version"])} · '
                 f'Catalog {escape(report["catalog_version"])}<br>One count equals 0.0001 in aircraft drag coefficient. '
                 'A dash indicates an unavailable quantity.<br>Input SHA-256 '
                 + escape(report["input_sha256"]) + '</footer></html>')
    return "".join(parts)
