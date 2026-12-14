"""Generate the standalone chart review and CSV directly from the packaged catalog."""
import csv
from html import escape
from pathlib import Path

from exdrag.empirical import catalog, hoerner_points, hoerner_rows
from .atr42 import cruise, run

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f9;color:#132c40;font:16px/1.52 system-ui,sans-serif}
main{max-width:1140px;margin:auto;padding:24px}header{padding:32px;background:#102f45;color:#fff;border-radius:14px}
h1,h2,h3,p{margin:0 0 .6em}h1{font-size:clamp(26px,4vw,44px);line-height:1.15}h2{margin-top:32px}
header p{max-width:74ch;color:#d6e9f3}header small{color:#95ebdb}small{font-weight:650;letter-spacing:.07em}
a{color:#09645f}header a{color:white;margin-right:18px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(410px,100%),1fr));gap:16px}
article,details,.block{background:white;border:1px solid #d8e0e4;padding:18px;border-radius:10px;overflow:auto}
article p,details p{font-size:14px;color:#456175}details{margin:8px 0}summary{cursor:pointer;font-weight:bold}
svg{width:100%;display:block}text{font:12px system-ui;fill:#365569}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:8px;border-bottom:1px solid #dbe4ea;white-space:nowrap}th:first-child,td:first-child{text-align:left}
tr:last-child{font-weight:650}.warn{border-left:4px solid #d68b31;padding:8px 14px;background:#fff5e7;margin:18px 0}
@media print{article,details,.block,header{break-inside:avoid}body,main{background:white;padding:0}header{background:#fff;color:#102f45}header p,header a,header small{color:#153849}}
"""


def table(headings, data):
    head = "".join(f"<th>{escape(str(h))}</th>" for h in headings)
    body = "".join("<tr>"+"".join(f"<td>{escape(str(v))}</td>" for v in row)+"</tr>" for row in data)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def chart(h, keys, bounds):
    first = h[keys[0]]
    lo, hi, bottom, top = bounds
    def x(u):
        return 65+392*(u-lo)/(hi-lo)
    def y(v):
        return 214-190*(v-bottom)/(top-bottom)
    def fmt(v):
        return f"{v:.4g}" if abs(v)>1e-12 else "0"
    out = [f'<article><small>FIG. {first["figure"]} &nbsp; / &nbsp; P. {first["printed_page"]}</small>',
           f'<h3>{escape(first["title"])}</h3><svg viewBox="0 0 482 263" role="img" aria-label="{escape(first["title"])}">']
    for i in range(5):
        u = lo+(hi-lo)*i/4
        v = bottom+(top-bottom)*i/4
        out.append(f'<path d="M{x(u)} 24V214 M65 {y(v)}H457" stroke="#d6e1e7" fill="none"/>'
                   f'<text x="{x(u)}" y="232" text-anchor="middle">{fmt(u)}</text>'
                   f'<text x="58" y="{y(v)+4}" text-anchor="end">{fmt(v)}</text>')
    out.append(f'<text x="65" y="13">{first["y"]}</text><text x="261" y="254" text-anchor="middle">{first["x"]}</text>')
    for key in keys:
        pts = hoerner_points(key)
        if h[key]["reading"] == "trace":
            coords = " ".join(f"{x(u):.2f},{y(v):.2f}" for u,v in pts)
            out.append(f'<polyline points="{coords}" stroke="#cc6527" fill="none" stroke-width="2.3"/>')
        else:
            for u,v in pts:
                out.append(f'<circle cx="{x(u)}" cy="{y(v)}" r="3.6" fill="#087d75" stroke="white"><title>{u:g}, {v:g}</title></circle>')
    out.append(f'</svg><p>{escape(first["basis"])} · {escape(first["conditions"])}</p>'
               f'<a href="{first["url"]}">Inspect source page</a></article>')
    return "".join(out)


def make(out=Path("results/hoerner")):
    out.mkdir(exist_ok=True,parents=True)
    runs = run(out/"atr42")
    db = catalog()
    h = db["hoerner"]
    rows = list(hoerner_rows())
    with (out/"Hoerner_Data.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    parts = [f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hoerner data review and ATR 42-600 case</title><style>{STYLE}</style><main><header>
<small>EXDRAG &nbsp; / &nbsp; CATALOG {db["version"]} &nbsp; / &nbsp; CHAPTER V</small>
<h1>Surface imperfections and drag</h1>
<p>{len(rows)} selected readings from {len(set(r["figure"] for r in rows))} figures and associated text in S. F. Hoerner, <i>Fluid-Dynamic Drag</i> (1965).
The two groove charts share a physical geometry but use different normalizations.</p>
<nav><a href="#charts">Chart readings</a> <a href="#case">ATR 42-600 example</a> <a href="#data">Data tables</a></nav></header>
<h2 id="charts">Chart readings</h2>
<p><b style="color:#087d75">Teal dots</b> represent manually located symbols.
<b style="color:#b44a13">Orange lines</b> connect separate readings of the author's drawn curves. Hover over a marker for its coordinates.
All axes are linear. Fractions are dimensionless. See the tables for native definitions.</p>
<section>"""]
    for keys, bounds in [
        (["groove_width_trace","groove_width_marker"],(0,3,0,.008)),
        (["groove_depth_trace","groove_depth_marker"],(0,8,0,.1)),
        (["flat_rivet"],(-.05,.05,0,.01)), (["spheres"],(0,1,0,4)),
        (["round_low"],(0,.6,0,.16)), (["round_high"],(0,.6,0,.16)),
        (["control_points"],(0,.08,0,.002)), (["tail"],(-.2,.08,.006,.016))]:
        parts.append(chart(h,keys,bounds))
    ref = cruise()
    parts.append(f"""</section><div class="warn">These are approximate readings of selected symbols and traces. A second independent reading remains open.
The case below uses only printed Fig. 10 coefficients from this extraction.</div>
<h2 id="case">ATR 42-600 &nbsp; / &nbsp; Joint treatment study</h2>
<p>At 289 KTAS, ISA FL240 and 54.5 m², q∞ = {ref['q']:.0f} Pa and one count equals {ref['N_per_count']:.2f} N.
The aircraft supplies the reference scale. Every joint, head, texture and local flow is assumed.</p>
<div class="block"><h3>Evaluated subtotal in counts</h3>""")
    comparison = []
    for group in zip(*(v["rows"] for v in runs.values())):
        if group[0]["force_N"] is not None:
            comparison.append([group[0]["effect"],*(f'{r["counts"]:.5f}' for r in group)])
    for field,label in [("counts","Subtotal, counts"),("force_N","Subtotal, N")]:
        comparison.append([label,*(f'{v["evaluated_subtotal"][field]:.5f}' for v in runs.values())])
    parts.append(table(["Effect","Sharp (c)","60° bevel (d)","Rounded (e)"],comparison))
    parts.append("""<p>Only the three joint profiles change. Effective pressure is 0.75 q<sub>edge</sub> (h/δ)<sup>1/3</sup>.
The three printed factors are 0.40, 0.11 and 0.04. Their reference area is sheet thickness times span.</p></div>
<div class="warn"><b>Partial coverage.</b> Seal leakage, window recesses, loaded control gaps and cooling are unpriced.
Smooth nacelle shape belongs to the baseline. These results cannot establish aircraft drag or fuel savings.</div>
<p>Public references &nbsp; <a href="https://www.atr-aircraft.com/wp-content/uploads/2020/07/Factsheets_-_ATR_42-600.pdf">ATR dimensions</a> ·
<a href="https://www.atr-aircraft.com/wp-content/uploads/2022/06/ATR_Fiche42-600-3.pdf">ATR cruise point</a></p>
<h2 id="data">Data tables</h2><p>Open each series for the numerical pairs. Use the accompanying CSV for calibration coordinates.
Uppercase CD uses outer or freestream pressure as specified. Lowercase cD uses effective pressure.</p>""")
    for key, series in h.items():
        pts = hoerner_points(key)
        opened = " open" if key == "joints" else ""
        parts.append(f'<details{opened}><summary>Fig. {series["figure"]} · {escape(series["title"])} · {series["reading"]} ({len(pts)})</summary>'
                     f'<p>{escape(series["basis"])}. {escape(series["conditions"])} <a href="{series["url"]}">Source</a></p>'
                     +table([series["x"],series["y"]],pts)+'</details>')
    parts.append('</main></html>')
    (out/"Hoerner_Review.html").write_text("\n".join(parts),encoding="utf-8")


if __name__ == "__main__":
    make()
