"""First v0.5 development study, using the unchanged v0.4 solver."""
import csv
from html import escape
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import Field
from exdrag import Case, evaluate, load_case, write_results
from exdrag.io import UniqueLoader
from exdrag.schema import Positive, Record
from examples.atr42 import compare

CASES = Path(__file__).resolve().parents[1] / "cases"
Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")]


class Point(Record):
    altitude_ft: Annotated[float, Field(ge=0, le=11000/0.3048)]
    ktas: Positive
    source: str

    def flow(self):
        """ISA troposphere and Sutherland viscosity."""
        speed = self.ktas*1852/3600
        t = 288.15 - 0.0065*self.altitude_ft*0.3048
        p = 101325*(t/288.15)**(9.80665/(0.0065*287.05287))
        rho = p/(287.05287*t)
        return dict(speed=speed, rho=rho, mu=1.458e-6*t**1.5/(t+110.4),
                    mach=speed/(1.4*287.05287*t)**0.5, q=0.5*rho*speed**2)


class Scenario(Record):
    ring_mm: Positive
    cowl_ks_um: Annotated[float, Field(ge=0)]


class Matrix(Record):
    version: Literal["1"]
    points: dict[Name, Point] = Field(min_length=1)
    scenarios: dict[Name, Scenario] = Field(min_length=1)


def load_matrix(path=CASES/"atr42_matrix.yaml"):
    config = Matrix.model_validate(yaml.load(Path(path).read_text(encoding="utf-8-sig"),
                                            Loader=UniqueLoader))
    if "nominal" not in config.scenarios:
        raise ValueError("A nominal scenario is required for matched comparisons")
    return config


def make_case(base, config, phase, variant):
    """Update every plate input together. The fixed barrel thickness is a stated assumption."""
    point = config.points[phase]
    dims = config.scenarios[variant]
    flow = point.flow()
    model = base.model_copy(deep=True)
    model.study.operating_point = f"{phase} ISA {point.altitude_ft:g} ft {point.ktas:g} KTAS. {point.source}"
    model.study.geometry_revision = f"matrix-{variant}"
    model.study.purpose = "Screen ring thickness and cowl roughness at one flight condition"
    model.case.id = f"atr42.{phase}.{variant}"
    model.case.q_inf_Pa = flow["q"]
    model.case.V_inf_m_s = flow["speed"]
    for station in model.case.local_flow.values():
        station.q_edge_Pa = flow["q"]
        if station.flat_plate:
            plate = station.flat_plate
            plate.rho_kg_m3 = flow["rho"]
            plate.mu_Pa_s = flow["mu"]
            plate.Ue_m_s = flow["speed"]
    rings = next(row for row in model.features if row.effect == "fuselage_seams")
    cowls = next(c for c in model.components if c.id == "cowls")
    finish = next(row for row in cowls.features if row.effect == "finish")
    rings.geometry.signed_height_m = dims.ring_mm/1000
    finish.geometry.ks_m = dims.cowl_ks_um/1e6
    return Case.model_validate(model.model_dump())


def summarize(config, base):
    for phase, point in config.points.items():
        nominal = make_case(base, config, phase, "nominal")
        for variant, dims in config.scenarios.items():
            case = make_case(base, config, phase, variant)
            result = evaluate(case)
            changes = list(compare(nominal, case))
            if any(r["effect"] in {"fuselage_seams", "cowls.finish"} and
                   r["delta_counts"] is None for r in changes):
                raise ValueError("A varied effect is outside the model domain")
            partial = result["evaluated_subtotal"]
            record = dict(phase=phase, scenario=variant, altitude_ft=point.altitude_ft,
                          ktas=point.ktas, mach=point.flow()["mach"], q_Pa=case.case.q_inf_Pa,
                          **dims.model_dump(), subtotal_N=partial["force_N"],
                          subtotal_counts=partial["counts"],
                          change_counts=sum(r["delta_counts"] for r in changes if r["delta_counts"] is not None),
                          unresolved=len(result["unresolved"]), coverage=result["coverage"],
                          case_id=case.case.id, input_sha256=result["input_sha256"])
            yield record, case, result


def render(rows):
    body = []
    for r in rows:
        body.append(f"""<tr><td>{escape(r['phase'])}</td><td>{escape(r['scenario'])}</td>
        <td>{r['altitude_ft']:,.0f}</td><td>{r['ktas']:g}</td><td>{r['mach']:.3f}</td>
        <td>{r['ring_mm']:g}</td><td>{r['cowl_ks_um']:g}</td><td>{r['subtotal_N']:.2f}</td>
        <td><b>{r['subtotal_counts']:.4f}</b></td><td>{r['change_counts']:+.4f}</td>
        <td>{r['unresolved']}</td></tr>""")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>ExDrag | ATR 42-600 screening study</title><style>
    body{font:16px/1.5 system-ui;background:#f2f6f8;color:#163244;margin:4% auto;padding:0 3%;max-width:1150px}
    h1{line-height:1.2;margin:.25em 0}small,b{color:#006961}section{overflow:auto;background:white}
    table{border-collapse:collapse;white-space:nowrap;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
    td,th{text-align:right;padding:12px 9px;border-bottom:1px solid #dae4eb}
    th{background:#12394d;color:white}td:nth-child(-n+2),th:nth-child(-n+2){text-align:left}
    aside{padding:15px;background:#fff4dd;border-left:4px solid #cf8128;margin:20px 0}
    tr:hover{background:#e4f5f0}</style><small>EXDRAG &nbsp; / &nbsp; ENGINEERING STUDY</small>
    <h1>ATR 42-600 &nbsp;·&nbsp; Surface sensitivity</h1>
    <p>Each change is measured against the nominal geometry in the same flight phase.
    The two inputs are ring thickness and equivalent sand-grain roughness on the cowls.</p>
    <aside>Partial inventory only. Dimensions and local flow are assumed. Unresolved effects are excluded.
    The results do not establish ATR performance or production tolerances.</aside>
    <section><table><thead><tr><th>Phase</th><th>Scenario</th><th>ft</th><th>KTAS</th><th>Mach</th>
    <th>Ring mm</th><th>kₛ μm</th><th>Force N</th><th>Counts</th><th>Δ counts</th><th>Open</th>
    </tr></thead><tbody>""" + "".join(body) + """</tbody></table></section>
    <p>One count equals 0.0001 of drag coefficient. The default cruise point uses the 2022 ATR data sheet.
    Climb and descent are illustrative. The barrel thickness is held fixed and each plate station uses freestream speed.
    No power, propwash or trim correction is applied.</p></html>"""


def run(out=Path("results/atr42_matrix")):
    cases = list(summarize(load_matrix(), load_case(CASES/"atr42_600.yaml")))
    rows = []
    for row, case, result in cases:
        write_results(case, result, out/case.case.id)
        rows.append(row)
    with (out/"matrix.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out/"index.html").write_text(render(rows), encoding="utf-8")
    print(f"Saved {len(rows)} screening cases in {out}")
    return rows


if __name__ == "__main__":
    run()
