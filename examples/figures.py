"""Regenerate the documentation figures in docs/figures from the package's own functions.

Run `python -m examples.figures` from the repository root. tests/test_docs.py fails when a
committed figure differs from a fresh build, so every curve shows the implemented model.
"""
from html import escape
from math import log10
from pathlib import Path

from exdrag.boundary_layer import flat_plate
from exdrag.conditions import Point
from exdrag.methods.joints import effective_pressure
from exdrag.profiles import inviscid_velocity, reduce_profile
from exdrag.roughness import rough_wall

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures"
PLAN = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"

# Reference palette, light surface. Slots 1-3 validate as a set. Lines are labelled directly.
SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ("#257de0", "#f47230", "#00b894")
FONT = 'font-family="system-ui,-apple-system,Segoe UI,sans-serif"'


def num(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


class Panel:
    """One plot area with linear or log10 axes, hairline grid and selective labels."""

    def __init__(self, left, top, width, height, x, y, *, xlog=False):
        self.box = left, top, width, height
        self.x, self.y, self.xlog = x, y, xlog
        self.items = []

    def sx(self, value):
        left, _, width, _ = self.box
        lo, hi = self.x
        if self.xlog:
            value, lo, hi = log10(value), log10(lo), log10(hi)
        return left + width*(value - lo)/(hi - lo)

    def sy(self, value):
        _, top, _, height = self.box
        lo, hi = self.y
        return top + height*(1 - (value - lo)/(hi - lo))

    def text(self, x, y, label, *, anchor="start", color=INK, size=13, weight=400):
        self.items.append(f'<text x="{num(x)}" y="{num(y)}" text-anchor="{anchor}" fill="{color}" '
                          f'font-size="{size}" font-weight="{weight}">{escape(label)}</text>')

    def axes(self, xticks, yticks, xlabel, ylabel, *, xfmt=str, yfmt=str):
        left, top, width, height = self.box
        for t in yticks:
            y = self.sy(t)
            self.items.append(f'<line x1="{num(left)}" x2="{num(left+width)}" y1="{num(y)}" y2="{num(y)}" '
                              f'stroke="{GRID}" stroke-width="1"/>')
            self.text(left - 8, y + 4, yfmt(t), anchor="end", color=MUTED, size=12)
        for t in xticks:
            x = self.sx(t)
            self.items.append(f'<line x1="{num(x)}" x2="{num(x)}" y1="{num(top+height)}" y2="{num(top+height+4)}" '
                              f'stroke="{AXIS}" stroke-width="1"/>')
            self.text(x, top + height + 19, xfmt(t), anchor="middle", color=MUTED, size=12)
        self.items.append(f'<line x1="{num(left)}" x2="{num(left+width)}" y1="{num(top+height)}" '
                          f'y2="{num(top+height)}" stroke="{AXIS}" stroke-width="1"/>')
        self.text(left + width/2, top + height + 40, xlabel, anchor="middle", color=MUTED)
        self.text(left, top - 12, ylabel, color=MUTED)

    def line(self, points, color, *, label=None, dx=6, dy=4, dash=None):
        path = " ".join(f"{'M' if i == 0 else 'L'}{num(self.sx(x))},{num(self.sy(y))}"
                        for i, (x, y) in enumerate(points))
        style = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2"{style} '
                          'stroke-linejoin="round" stroke-linecap="round"/>')
        if label:
            x, y = points[-1]
            self.text(self.sx(x) + dx, self.sy(y) + dy, label)

    def dot(self, x, y, color, *, label=None, anchor="start", dx=9, dy=4):
        self.items.append(f'<circle cx="{num(self.sx(x))}" cy="{num(self.sy(y))}" r="4.5" fill="{color}" '
                          f'stroke="{SURFACE}" stroke-width="2"/>')
        if label:
            self.text(self.sx(x) + (dx if anchor == "start" else -dx), self.sy(y) + dy, label,
                      anchor=anchor, size=12)


def svg(width, height, title, description, panels, extra=()):
    body = "".join(item for p in panels for item in p.items) + "".join(extra)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d" {FONT}>'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(description)}</desc>'
            f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>{body}</svg>\n')


def heading(text, x=24, y=30):
    return f'<text x="{x}" y="{y}" fill="{INK}" font-size="15" font-weight="600">{escape(text)}</text>'


def immersion():
    """Velocity profile and the two local-pressure laws for an immersed feature."""
    a = Panel(70, 78, 250, 260, (0, 1), (0, 1))
    a.axes([0, .25, .5, .75, 1], [0, .25, .5, .75, 1], "u / Ue", "y / δ", xfmt=num, yfmt=num)
    a.line([((y)**(1/7), y) for y in [i/200 for i in range(201)]], SERIES[0],
           label="u/Ue = (y/δe)^(1/7)", dx=-92, dy=-8)
    h = .2
    a.items.append(f'<rect x="{num(a.sx(0))}" y="{num(a.sy(h))}" width="10" height="{num(a.sy(0)-a.sy(h))}" '
                   f'rx="2" fill="{MUTED}"/>')
    a.dot(h**(1/7), h, SERIES[0], label="u(h) at feature top", anchor="end", dx=10, dy=-10)
    a.text(a.sx(0) + 16, a.sy(h/2) + 4, "feature, height h", color=MUTED, size=12)

    b = Panel(430, 78, 330, 260, (0, 1), (0, 1))
    b.axes([0, .25, .5, .75, 1], [0, .25, .5, .75, 1], "h / δ", "q / qe", xfmt=num, yfmt=num)
    xs = [i/200 for i in range(201)]
    b.line([(x, x**(2/7)) for x in xs], SERIES[0], label="TN 695, q(h)")
    b.line([(x, effective_pressure(1, x)) for x in xs], SERIES[1], label="Hoerner, q_eff")
    b.dot(.06, effective_pressure(1, .06), SERIES[1], label="groove charts, h/δ = 0.06", dy=14)
    return svg(900, 400, "Local dynamic pressure on an immersed feature",
               "Left: one-seventh-power velocity profile with a feature of height h. Right: TN 695 "
               "pressure at the feature top, (h/δe)^(2/7), and the Hoerner effective pressure, "
               "0.75 (h/δ)^(1/3), both as fractions of edge dynamic pressure.",
               [a, b], [heading("a · One-seventh-power profile", 24, 34),
                        heading("b · Pressure acting on the feature", 384, 34)])


def plates():
    """Local friction coefficient of the two flat-plate models over their implemented ranges."""
    p = Panel(80, 70, 660, 280, (1e4, 1e7), (0, 7), xlog=True)
    p.axes([1e4, 1e5, 1e6, 1e7], range(0, 8), "Reynolds number from the effective origin, Reₓ",
           "Local skin friction, Cf × 10³", xfmt=lambda v: "10" + "⁰¹²³⁴⁵⁶⁷⁸⁹"[round(log10(v))], yfmt=str)
    def cf(regime, re):
        return flat_plate(re/1e6, 1e6, 1, 1, regime).cf*1e3
    lam = [10**(4 + i*0.02) for i in range(int(2.5/0.02) + 1)]
    tur = [5e5*20**(i/100) for i in range(101)]
    p.line([(r, cf("laminar", r)) for r in lam], SERIES[0], label="Laminar, Cf = 0.664 / √Reₓ", dx=-20, dy=-14)
    p.line([(r, cf("turbulent", r)) for r in tur], SERIES[1], label="Turbulent, Cf = 0.0592 Reₓ^(−1/5)", dx=-200, dy=-12)
    p.dot(5e5, cf("turbulent", 5e5), SERIES[1], label="turbulent range starts, Reₓ = 5×10⁵", dy=-12)
    return svg(820, 420, "Flat-plate friction models",
               "Local skin-friction coefficient against Reynolds number for the laminar Blasius and "
               "turbulent one-fifth-power plate models, each over the range the code accepts.",
               [p], [heading("Flat-plate friction over the implemented ranges")])


def roughness():
    """Rough-wall friction increase at the cruise cowl station of the ATR-scale example."""
    point = Point(altitude_ft=24000, ktas=289, source="ATR-scale cruise")
    f = point.flow()
    plate = flat_plate(.85, f["speed"], f["rho"], f["mu"], "turbulent")
    nu = f["mu"]/f["rho"]
    def increase(ks_um):
        return 100*(rough_wall(plate.cf, f["speed"], nu, ks_um*1e-6, plate.delta99_m).cf/plate.cf - 1)
    p = Panel(80, 70, 640, 280, (0, 40), (0, 30))
    p.axes([0, 10, 20, 30, 40], [0, 10, 20, 30], "Equivalent sand-grain height ks, µm",
           "Increase in Cf over smooth, %", xfmt=str, yfmt=str)
    p.line([(k/4, increase(k/4)) for k in range(161)], SERIES[0])
    for ks, label in ((5, "low limit 5 µm"), (10, "nominal 10 µm"), (20, "high limit 20 µm")):
        p.dot(ks, increase(ks), SERIES[0], label=f"{label}, +{increase(ks):.1f}%", anchor="start", dx=10, dy=16)
    return svg(800, 420, "Rough-wall friction increase",
               "Percentage increase in local skin friction against equivalent sand-grain height at the "
               "illustrative cowl station: FL240, 289 KTAS, turbulent plate at x = 0.85 m. The three "
               "marked points are the example's assumed manufacturing limits.",
               [p], [heading("Rough-wall screen at the example cowl station, FL240 and 289 KTAS")])


def tornado():
    """Cruise manufacturing ranges from the sensitivity study of the ATR-scale example."""
    from exdrag.studies.inventory import summarize
    from exdrag.studies.plan import load_inventory
    from exdrag.studies.ranking import analyze, expand_plan
    plan = load_inventory(PLAN)
    plan.points = {"cruise": plan.points["cruise"]}
    rankings, _ = analyze(plan, list(summarize(expand_plan(plan))))
    rows = sorted(rankings, key=lambda r: r["rank"])
    top, step, bar = 86, 44, 14
    p = Panel(250, top, 480, step*len(rows), (-.1, .15), (0, 1))
    p.axes([-.1, -.05, 0, .05, .1, .15], [], "Change in drag from nominal, counts", "",
           xfmt=lambda v: f"{v:+.2f}".replace("+0.00", "0"))
    zero = p.sx(0)
    p.items.append(f'<line x1="{num(zero)}" x2="{num(zero)}" y1="{top-6}" y2="{top+step*len(rows)}" '
                   f'stroke="{AXIS}" stroke-width="1"/>')
    for i, r in enumerate(rows):
        y = top + i*step + 6
        p.text(240, y + bar + 2, r["group"].replace("_", " ").capitalize(), anchor="end", size=13)
        for j, level in enumerate(("low", "high")):
            value = r[f"{level}_delta_counts"]
            x0, x1 = sorted((zero, p.sx(value)))
            yy = y + j*(bar + 2)
            # Rounded at the data end, square at the zero baseline.
            path = (f"M{num(x0)},{yy} H{num(x1-4)} Q{num(x1)},{yy} {num(x1)},{yy+4} V{yy+bar-4} "
                    f"Q{num(x1)},{yy+bar} {num(x1-4)},{yy+bar} H{num(x0)} Z" if value >= 0 else
                    f"M{num(x1)},{yy} H{num(x0+4)} Q{num(x0)},{yy} {num(x0)},{yy+4} V{yy+bar-4} "
                    f"Q{num(x0)},{yy+bar} {num(x0+4)},{yy+bar} H{num(x1)} Z")
            p.items.append(f'<path d="{path}" fill="{SERIES[j]}"/>')
        p.text(p.sx(r["high_delta_counts"]) + 8, y + 2*bar - 1, f"range {r['range_counts']:.4f}",
               color=MUTED, size=12)
    legend = (f'<rect x="250" y="48" width="12" height="12" rx="2" fill="{SERIES[0]}"/>'
              f'<text x="268" y="58" fill="{INK}" font-size="13">Low limit</text>'
              f'<rect x="350" y="48" width="12" height="12" rx="2" fill="{SERIES[1]}"/>'
              f'<text x="368" y="58" fill="{INK}" font-size="13">High limit</text>')
    return svg(800, top + step*len(rows) + 60, "Cruise drag change at each manufacturing limit",
               "Change in evaluated drag counts when each tolerance group moves alone to its low or "
               "high limit at the illustrative ATR-scale cruise point, ranked by sampled range.",
               [p], [heading("Cruise drag change at each manufacturing limit, one group at a time"), legend])


def edge():
    """Edge detection on a line whose outer speed rises with height, as over a curved surface."""
    delta_e, Ue, rho, P0 = .01, 150.0, .6, 40000.0
    y = [3*delta_e*(k/300)**2 for k in range(301)]
    outer = [Ue*(1 + 12*yi) for yi in y]
    p = [P0 - .5*rho*o*o for o in outer]
    u = [o*min(1.0, yi/delta_e)**(1/7) for o, yi in zip(outer, y)]
    r = reduce_profile(y, u, p=p, rho=[rho])
    ui = inviscid_velocity(u, p, [0.0]*len(y), [rho])
    d, U = r.delta99_m, r.Ue_m_s
    panel = Panel(90, 70, 560, 300, (0, 1.4), (0, 3.5))
    panel.axes([0, .2, .4, .6, .8, 1, 1.2, 1.4], [0, 1, 2, 3], "Tangential velocity / Ue", "Height / δ99",
               xfmt=num, yfmt=str)
    panel.line([(a/U, yi/d) for a, yi in zip(u, y)], SERIES[0])
    panel.line([(a/U, yi/d) for a, yi in zip(ui, y)], SERIES[1], dash="6 5")
    panel.text(panel.sx(.78), panel.sy(.55), "u, extracted", anchor="end")
    panel.text(panel.sx(.95), panel.sy(.22), "U_I, from static pressure")
    panel.text(panel.sx(1.08), panel.sy(2.3), "u = U_I outside the layer", anchor="end", color=MUTED, size=12)
    panel.dot(.99, 1, SERIES[0], label="δ99: u = 0.99 U_I", anchor="end", dx=12, dy=4)
    outer_y = r.outer_delta99_m
    k = next(i for i, yi in enumerate(y) if yi > outer_y)
    panel.dot(u[k]/U, outer_y/d, SERIES[0],
              label=f"outer-velocity edge, {outer_y/d:.2f} δ99", anchor="end", dx=12, dy=4)
    return svg(700, 440, "Boundary-layer edge on a profile with a wall-normal pressure gradient",
               "Extracted tangential velocity and the inviscid velocity reconstructed from static pressure, "
               "against height. The edge is where u reaches 0.99 of the reconstructed velocity. The "
               "outer-velocity edge, which assumes a uniform outer flow, lands well above it.",
               [panel], [heading("Edge from the reconstructed inviscid velocity")])


FIGURES = {"immersion.svg": immersion, "flat_plate.svg": plates,
           "rough_wall.svg": roughness, "tolerance_ranges.svg": tornado, "profile_edge.svg": edge}


def build(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    for name, make in FIGURES.items():
        (out / name).write_bytes(make().encode())
    return sorted(FIGURES)


if __name__ == "__main__":
    print("Wrote", ", ".join(build()), "in", OUT)
