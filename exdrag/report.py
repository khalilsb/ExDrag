"""Standalone audit summary with charts and signed bars. All values are escaped before rendering."""
from html import escape
from math import fsum

from .svg import SERIES, stacked_chart

# The two bases of a priced row, in the order they are stacked and listed.
BASES = (("supplied", "Supplied", SERIES[1]), ("screening", "Screening", SERIES[0]))
BARS = 10  # Bars in a chart before the smallest are summed, so the printed page stays one page.
PRINTED_OPEN = 8  # Open items listed on the printed page; the screen lists all of them.


def _by(rows, key):
    """(label, counts per basis) per value of key, largest net magnitude first, ties by name; the rest summed."""
    groups = {}
    for r in rows:
        groups.setdefault(r[key] or "none", []).append(r)
    ordered = sorted(groups.items(), key=lambda kv: (-abs(fsum(r["counts"] for r in kv[1])), kv[0]))
    if len(ordered) > BARS:
        rest = ordered[BARS - 1:]
        ordered = ordered[:BARS - 1] + [(f"{len(rest)} others", [r for _, group in rest for r in group])]
    return [(label, tuple(fsum(r["counts"] for r in group if r["status"] == basis)
                          if any(r["status"] == basis for r in group) else None for basis, _, _ in BASES))
            for label, group in ordered]


def charts(active):
    """Where the evaluated drag sits: by zone and by method. Empty when counts are undefined."""
    added = [r for r in active if r["action"] == "add"]
    if not added or any(r["counts"] is None for r in added):
        return ""
    return ('<h2>Where the drag is</h2><div class="charts">' + drag_chart(added, "zone", ("zt", "zd"))
            + drag_chart(added, "method", ("mt", "md")) + "</div>")


def drag_chart(added, key, ids):
    """Priced rows summed by zone or method, supplied and screening stacked."""
    return stacked_chart(_by(added, key), title=f"Evaluated drag by {key}", unit="Counts", ids=ids, width=540,
                         series=[(name, color) for _, name, color in BASES],
                         description=f"Sum of the priced rows of each {key}, supplied and screening stacked, "
                                     "in drag counts on the reference area.")


def split(report, active, fmt):
    """The evaluated subtotal by the basis of its rows."""
    parts = ['<h2>Supplied and screening</h2><div class="scroll"><table><tr><th>Basis</th><th class="r">Rows</th>'
             '<th class="r">Counts</th><th class="r">N</th><th class="r">Drag area m²</th></tr>']
    for basis, name, _ in BASES:
        total = report[basis] or {}
        rows = sum(r["action"] == "add" and r["status"] == basis for r in active)
        parts.append(f'<tr><td>{name}</td><td class="r">{rows}</td><td class="r">{fmt(total.get("counts"))}</td>'
                     f'<td class="r">{fmt(total.get("force_N"))}</td>'
                     f'<td class="r">{fmt(total.get("drag_area_m2"))}</td></tr>')
    parts.append('</table></div>')
    return "".join(parts)


def open_items(report):
    """Unresolved rows and expected effects no row declares: what the subtotal does not yet hold."""
    items = [(r["id"], r["zone"], r["owner"], r["note"]) for r in report["rows"] if r["id"] in report["unresolved"]]
    items += [(effect, None, None, "Expected effect that no feature declares")
              for effect in report.get("missing_effects") or []]
    head = f'<h2>Open items ({len(items)})</h2>'
    if not items:
        return head + '<p>No unresolved or missing effects in the declared scope.</p>'
    parts = [head, '<div class="scroll"><table class="open"><tr><th>Item</th><th>Zone</th><th>Owner</th>'
                   '<th>Why it is open</th></tr>']
    for n, item in enumerate(items):
        row = "".join(f"<td>{escape(str(value or '—'))}</td>" for value in item)
        parts.append(f'<tr class="more">{row}</tr>' if n >= PRINTED_OPEN else f"<tr>{row}</tr>")
    parts.append('</table></div>')
    if len(items) > PRINTED_OPEN:
        parts.append(f'<p class="print-only">{len(items) - PRINTED_OPEN} more open items: see ledger.csv.</p>')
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
    other = [r for r in report["rows"]
             if r["status"] not in ("supplied", "screening") and r["id"] not in report["unresolved"]]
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
footer{margin-top:28px}svg{max-width:100%;height:auto}.cover article{background:#f1f4f6}
.charts{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));align-items:start}
.print-only{display:none}tr{break-inside:avoid}
@page{margin:10mm}
@media print{*{print-color-adjust:exact}body{max-width:none;padding:0;font-size:11px;background:#fff}
header{border-top-width:3px;padding-top:4px}h1{font-size:20px;margin:2px 0}h2{font-size:13px;margin:8px 0 3px}
p{margin:4px 0}small,footer{font-size:9px}section{margin:5px 0;gap:8px}
article{min-width:0;padding:2px 8px;display:flex;justify-content:space-between;align-items:baseline}
strong{font-size:14px}th,td{padding:2px 4px}.open{font-size:9px}.open th,.open td{padding:1px 4px}
aside{padding:2px 8px}footer{margin-top:6px}
.charts{grid-template-columns:1fr 1fr;gap:8px}.charts svg{width:100%}
.detail,.open tr.more{display:none}.print-only{display:block}}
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
    missing = report.get("missing_effects")
    if missing:
        more = len(missing) - PRINTED_OPEN
        parts.append('<aside>Incomplete scope. Missing expected effects — ' + escape(', '.join(missing[:PRINTED_OPEN]))
                     + (f' and {more} more under open items' if more > 0 else '') + '</aside>')
    if report["unresolved"]:
        parts.append(f'<aside>Incomplete scope. Excluded unresolved effects '
                     f'({len(report["unresolved"])}) are listed under open items.</aside>')
    parts.append('<section>')
    for label, key in (("Subtotal in counts", "counts"), ("Force in N", "force_N"),
                       ("Drag area in m²", "drag_area_m2")):
        parts.append(f'<article>{label}<strong>{fmt(total.get(key))}</strong></article>')
    parts.append('</section>' + coverage(report) + 'Only evaluated additions are summed. Screening estimates '
                 'require validation. Supplied values retain their input assumptions.')
    parts.append(split(report, active, fmt) + charts(active) + open_items(report))
    parts.append('<p class="print-only">Summary page. Every row, with its method, source and note, is in ledger.csv.'
                 '</p><div class="detail">')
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
    parts.append('</div>')
    parts.append(f'<footer>ExDrag {escape(report["package_version"])} · '
                 f'Catalog {escape(report["catalog_version"])}<br>One count equals 0.0001 in aircraft drag coefficient. '
                 'A dash indicates an unavailable quantity.<br>Input SHA-256 '
                 + escape(report["input_sha256"]) + '</footer></html>')
    return "".join(parts)
