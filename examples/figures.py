"""Regenerate the documentation figures in docs/figures from the package's own functions.

Run `python -m examples.figures` from the repository root. tests/test_docs.py fails when a
committed figure differs from a fresh build, so every curve shows the implemented model.
"""
from math import log10
from pathlib import Path

from exdrag.boundary_layer import flat_plate
from exdrag.conditions import Point
from exdrag.methods.joints import effective_pressure
from exdrag.profiles import inviscid_velocity, reduce_profile
from exdrag.roughness import rough_wall
from exdrag.svg import AXIS, INK, MUTED, SERIES, Panel, bar_chart, heading, line_chart, num, svg

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures"
PLAN = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"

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


CASES = PLAN.parent


def _plan():
    from exdrag.studies.plan import load_inventory
    return load_inventory(PLAN)


def zones():
    """Cruise nominal drag of the ATR-scale inventory by zone; zones with no priced row are left out."""
    from exdrag import evaluate
    result = evaluate(_plan().build("cruise", "nominal"))
    rows = sorted(((z.capitalize(), (t["counts"],)) for z, t in result["zones"].items() if t),
                  key=lambda r: (-abs(r[1][0]), r[0]))
    return bar_chart(rows, ids=("t", "d"), title="Cruise drag by zone, nominal", unit="Drag counts", fmt=lambda v: f"{v:.6f}",
                     description="Evaluated drag counts of the priced rows in each zone of the ATR-scale inventory "
                                 "at nominal cruise. Zones whose rows are all unresolved are not shown.")


def joints():
    """The fixed-condition joint comparison: one case per Fig. 10 profile."""
    from exdrag import evaluate, load_case
    from examples.atr42 import joint_variant
    case = load_case(CASES / "atr42_600.yaml")
    rows = [(label, (evaluate(model)["evaluated_subtotal"]["counts"],)) for label, model in
            (("c, sharp", case), ("d, bevel", joint_variant(case, "d")), ("e, rounded", joint_variant(case, "e")))]
    return bar_chart(rows, ids=("t", "d"), title="Cruise drag with each Fig. 10 joint profile", unit="Drag counts",
                     fmt=lambda v: f"{v:.5f}",
                     description="Evaluated drag counts of the ATR 42-600 joint example with the sheet joints drawn "
                                 "as Hoerner Fig. 10 profiles c, d and e at unchanged thickness and span.")


def local_flow():
    """Nominal subtotal per phase under each flow assumption of the local-flow example."""
    from exdrag import evaluate
    from exdrag.studies.flow import load_flow_study
    plan, study = _plan(), load_flow_study(CASES / "atr42_flow.yaml")
    names = {"reference": "Reference", "surface": "Surface speeds", "powered": "With slipstream"}
    variants = study.variants()
    plans = {v: plan if v == "reference" else study.compile(plan, v)[0] for v in variants}
    rows = [(phase.capitalize(), tuple(evaluate(plans[v].build(phase, "nominal"))["evaluated_subtotal"]["counts"]
                                       for v in variants)) for phase in plan.points]
    return bar_chart(rows, ids=("t", "d"), title="Nominal drag under each flow assumption", unit="Drag counts",
                     series=[(names.get(v, v), SERIES[i]) for i, v in enumerate(variants)],
                     description="Evaluated drag counts at nominal geometry for each phase, with freestream "
                                 "reference stations, surface speeds and surface speeds with slipstream.")


def as_built():
    """Cruise counts of the three measured rows, drawing against as built."""
    from exdrag.studies.as_built import _results, load_measurements
    result, _ = _results(_plan(), load_measurements(CASES / "atr42_wing_measurements.yaml"))
    rows = [(f"{e['effect']}", (e["before_counts"], e["after_counts"])) for e in result["effects"]
            if e["phase"] == "cruise" and e["basis"] == "measured"]
    return bar_chart(rows, ids=("t", "d"), title="Cruise drag of the measured rows", unit="Drag counts",
                     series=[("Drawing", SERIES[0]), ("As built", SERIES[1])], fmt=lambda v: f"{v:.6f}",
                     description="Drag counts of the three measured rows at cruise, priced at the drawing value and "
                                 "at the value reduced from the readings.")


def increments():
    """Cruise increment against Mach, one line per altitude, ISA."""
    from exdrag.studies.increments import _results, load_grid
    result = _results(_plan(), load_grid(CASES / "atr42_increments.yaml"))
    points = [r for r in result["increments"] if r["phase"] == "cruise" and r["isa_offset_K"] == 0]
    series = [(f"{alt:,.0f} ft", [(r["grid_speed"], r["counts"] if r["in_scope"] else None)
                               for r in points if r["altitude_ft"] == alt])
              for alt in sorted({r["altitude_ft"] for r in points})]
    return line_chart(series, ids=("t", "d"), title="Cruise increment against Mach, ISA", xlabel="Mach", ylabel="Drag counts",
                      description="Evaluated drag counts of the ATR-scale inventory at cruise for each grid altitude. "
                                  "A line stops where the turbulent plate leaves its Reynolds-number range.")


def lap_trade():
    """Drag of the example's aft-facing lap against step height: the manufacturing trade."""
    from exdrag import load_case
    from exdrag.study import sweep
    rows = sweep(load_case(CASES / "example_case.yaml"), "panel_01_aft", "signed_height_m",
                 [-i/10000 for i in range(1, 11)])
    return line_chart(ids=("t", "d"), series=[("panel_01_aft", [(-1000*r["value"], r["feature_counts"]) for r in rows])],
                      title="Lap drag against step height", xlabel="Aft-facing step height, mm",
                      ylabel="Drag counts",
                      description="Drag counts of the example case's aft-facing lap, panel_01_aft, swept from "
                                  "0.1 to 1.0 mm at fixed local flow. The case's own height is 0.6 mm.")


FIGURES = {"immersion.svg": immersion, "flat_plate.svg": plates,
           "rough_wall.svg": roughness, "tolerance_ranges.svg": tornado, "profile_edge.svg": edge,
           "inventory_zones.svg": zones, "joint_profiles.svg": joints, "local_flow.svg": local_flow,
           "as_built.svg": as_built, "increments.svg": increments, "lap_trade.svg": lap_trade}


def build(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    for name, make in FIGURES.items():
        (out / name).write_bytes(make().encode())
    return sorted(FIGURES)


if __name__ == "__main__":
    print("Wrote", ", ".join(build()), "in", OUT)
