"""Build and compare the expanded ATR-scale study without touching the frozen examples."""
import argparse
import csv
from html import escape
import json
from math import fsum
from pathlib import Path

import yaml

from exdrag import evaluate, verify_results, write_results
from exdrag.inventory import load_inventory
from exdrag.io import load_data
from exdrag.provenance import digest, serialize
from examples.atr42 import compare

INPUT = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"
STUDY_FILES = ("inventory.snapshot.json", "matrix.csv", "effects.csv", "index.html")


def summarize(plan):
    varied = {key for t in plan.tolerances.values() for key in t.effects}
    for phase, point in plan.points.items():
        nominal = plan.build(phase, "nominal")
        for scenario in plan.scenarios:
            case = plan.build(phase, scenario)
            result = evaluate(case)
            changes = list(compare(nominal, case))
            for row in changes:
                if row["effect"] in varied and row["delta_counts"] is None:
                    raise ValueError(f"{case.case.id}: unpriced tolerance target {row['effect']}")
            rows = result["rows"]
            total = result["evaluated_subtotal"]
            summary = dict(
                case_id=case.case.id, phase=phase, scenario=scenario,
                **point.resolved(case.baseline.S_ref_m2),
                subtotal_N=total["force_N"], subtotal_counts=total["counts"],
                change_N=fsum(r["delta_N"] for r in changes if r["delta_N"] is not None),
                change_counts=fsum(r["delta_counts"] for r in changes if r["delta_counts"] is not None),
                evaluated=sum(r["action"] == "add" and r["force_N"] is not None for r in rows),
                included=sum(r["action"] == "included" for r in rows),
                unresolved=len(result["unresolved"]), missing=len(result["missing_effects"]),
                coverage=result["coverage"], input_sha256=result["input_sha256"],
            )
            primary = {r["effect"]: r for r in rows if r["action"] != "comparison"}
            effects = [dict(case_id=case.case.id, reference_id=nominal.case.id,
                            owner=primary[r["effect"]]["owner"], **r) for r in changes]
            yield summary, effects, case, result


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                             else v for k, v in row.items()})


def render(rows, plan):
    body = []
    for r in rows:
        body.append(f"""<tr><td>{escape(r['phase'])}</td>
        <td><a href="{escape(r['case_id'])}/summary.html">{escape(r['scenario'])}</a></td>
        <td>{r['altitude_ft']:,.0f}</td><td>{r['ktas']:g}</td><td>{r['mach']:.3f}</td>
        <td>{r['CL']:.3f}</td><td>{r['Re_ref']/1e6:.3f}</td>
        <td>{r['subtotal_N']:.3f}</td><td><b>{r['subtotal_counts']:.6f}</b></td>
        <td>{r['change_counts']:+.6f}</td><td>{r['evaluated']}</td><td>{r['included']}</td>
        <td>{r['unresolved']}</td><td>{r['missing']}</td></tr>""")
    limits = []
    for name, t in plan.tolerances.items():
        limits.append(f"""<tr><td>{escape(name)}</td><td>{escape(t.dimension)}</td>
        <td>{t.low:g}</td><td>{t.nominal:g}</td><td>{t.high:g}</td>
        <td>{escape(t.drawing_revision)}</td><td>{escape(t.inspection_station)}</td>
        <td>{escape(', '.join(t.effects))}</td></tr>""")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ExDrag | ATR 42 inventory</title><style>
    body{font:16px/1.5 system-ui;color:#143347;max-width:1240px;margin:4% auto;padding:0 3%}
    a,b{color:#006961}section{overflow:auto}table{border-collapse:collapse;width:100%;
    font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}
    td,th{text-align:right;padding:10px 7px;border-bottom:1px solid #dae4eb}
    th{background:#12394d;color:white}td:nth-child(-n+2),th:nth-child(-n+2){text-align:left}
    aside{padding:14px;background:#fff4dd;border-left:4px solid #cf8128;margin:20px 0}
    tr:hover{background:#e4f5f0}</style><h1>ATR 42 · Manufacturing sensitivity</h1>
    <aside>Partial screening subtotals. Geometry, limits and local flow are illustrative.
    Open effects have no estimate. Included effects belong to an external owner.</aside>
    <p>Each change uses nominal geometry in the same phase. Select a scenario for its ledger summary.
    Scenarios are deterministic and have no assigned probability.</p>
    <section><table><thead><tr><th>Phase</th><th>Scenario</th><th>ft</th><th>KTAS</th>
    <th>Mach</th><th>C<sub>L</sub></th><th>Re / 10⁶</th><th>N</th><th>Counts</th>
    <th>Δ counts</th><th>Priced</th><th>Included</th><th>Open</th><th>Missing</th>
    </tr></thead><tbody>""" + "".join(body) + """</tbody></table></section>
    <p><a href="matrix.csv">Conditions and subtotals</a> · <a href="effects.csv">Changes by effect</a>
    · <a href="inventory.snapshot.json">Inputs and limits</a></p>
    <h2>Illustrative manufacturing limits</h2>
    <section><table><thead><tr><th>Group</th><th>Dimension</th><th>Low</th><th>Nominal</th>
    <th>High</th><th>Revision</th><th>Inspection station</th><th>Physical effects</th>
    </tr></thead><tbody>""" + "".join(limits) + """</tbody></table></section>
    <p>Lift, trim, power, propeller speed and cooling schedule constrain matching only.
    No powered flow or trim correction is applied.</p></html>"""


def run(out=Path("results/atr42_inventory"), path=INPUT):
    plan = load_inventory(path)
    # Validate every comparison before publishing any part of the batch.
    batch = list(summarize(plan))
    return publish(out, plan, batch)


def publish(out, plan, batch):
    """Save an already evaluated inventory batch using the standard study layout."""
    rows = [summary for summary, *_ in batch]
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / "study.manifest.json"
    manifest.unlink(missing_ok=True)
    files = list(STUDY_FILES)
    for _, _, case, result in batch:
        write_results(case, result, out / case.case.id)
        files.append(f"{case.case.id}/manifest.json")
    # Preserve assembly order so recompiling the snapshot reproduces physical row order.
    (out / "inventory.snapshot.json").write_bytes((json.dumps(plan.model_dump(), indent=2) + "\n").encode())
    write_csv(out / "matrix.csv", rows)
    write_csv(out / "effects.csv", [row for _, effects, _, _ in batch for row in effects])
    (out / "index.html").write_bytes(render(rows, plan).encode())
    manifest.write_bytes(serialize({name: digest((out / name).read_bytes()) for name in files}))
    return rows


def verified_batch(out):
    """Check the batch, nested manifests and replay against the saved study inputs."""
    hashes = load_data(out / "study.manifest.json")
    plan = load_inventory(out / "inventory.snapshot.json")
    ids = [f"{plan.id}.{phase}.{scenario}" for phase in plan.points for scenario in plan.scenarios]
    files = set(STUDY_FILES) | {f"{case_id}/manifest.json" for case_id in ids}
    if not isinstance(hashes, dict) or set(hashes) != files:
        raise ValueError("Unexpected or incomplete study manifest")
    for name in files:
        if digest((out / name).read_bytes()) != hashes[name]:
            raise ValueError(f"Study checksum mismatch for {name}")
    batch = list(summarize(plan))
    for _, _, case, result in batch:
        if verify_results(out / case.case.id) != result:
            raise ValueError(f"Study replay mismatch for {case.case.id}")
    return plan, batch


def verify_study(out):
    _, batch = verified_batch(out)
    return len(batch)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path, help="Verify and replay a saved study")
    args = parser.parse_args()
    try:
        if args.verify:
            if args.input or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify_study(args.verify)} inventory cases in {args.verify}")
        else:
            output = args.output or Path("results/atr42_inventory")
            print(f"Saved {len(run(output, args.input or INPUT))} inventory cases in {output}")
    except (ValueError, OSError, yaml.YAMLError, ArithmeticError, KeyError) as exc:
        parser.error(str(exc))
