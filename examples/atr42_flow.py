"""Compare manufacturing sensitivities under three local-flow assumptions."""
import argparse
from html import escape
from pathlib import Path

import yaml

from exdrag.inventory import load_inventory
from exdrag.io import load_data
from exdrag.local_flow import load_flow_study
from exdrag.provenance import digest, serialize
from exdrag.sensitivity import analyze, expand_plan
from examples.atr42_inventory import INPUT, publish, summarize, verified_batch, write_csv

FLOW = INPUT.with_name("atr42_flow.yaml")
OUTPUT = Path("results/atr42_flow")
VARIANTS = ("reference", "surface", "powered")
TABLES = ("rankings", "nominal", "effects", "stations")
FILES = ("inventory.snapshot.json", "flow.snapshot.json", "index.html", "comparison.json",
         *(f"{table}.csv" for table in TABLES),
         *(f"{variant}/study.manifest.json" for variant in VARIANTS))


def _ledger(result):
    return {r["effect"]: r for r in result["rows"] if r["action"] != "comparison"}


def _nominal_rows(variant, batch, reference):
    nominal, effects = [], []
    for row, _, case, result in batch:
        if row["scenario"] != "nominal":
            continue
        old_row, _, old_case, old_result = reference[row["phase"]]
        if (case.baseline != old_case.baseline or case.study.operating_point != old_case.study.operating_point
                or case.study.expected_effects != old_case.study.expected_effects
                or [f.model_dump(exclude={"station"}) for f in case.inventory()]
                != [f.model_dump(exclude={"station"}) for f in old_case.inventory()]):
            raise ValueError("Flow comparison changed geometry, baseline, scope or operating point")
        old, new = _ledger(old_result), _ledger(result)
        same_coverage = (result["missing_effects"] == old_result["missing_effects"]
                         and all(old[k]["status"] == new[k]["status"] for k in old))
        base = dict(phase=row["phase"], variant=variant, reference_id=old_row["case_id"],
                    case_id=row["case_id"], input_sha256=row["input_sha256"])
        nominal.append(dict(**base, counts=row["subtotal_counts"], reference_counts=old_row["subtotal_counts"],
                            change_counts=row["subtotal_counts"]-old_row["subtotal_counts"] if same_coverage else None,
                            coverage=row["coverage"], unresolved=row["unresolved"], missing=row["missing"],
                            same_coverage=same_coverage))
        for effect, before in old.items():
            after = new[effect]
            both = before["counts"] is not None and after["counts"] is not None
            effects.append(dict(**base, effect=effect, reference_station=before["station"], station=after["station"],
                                reference_status=before["status"], status=after["status"],
                                reference_counts=before["counts"], counts=after["counts"],
                                change_counts=after["counts"]-before["counts"] if both else None))
    return nominal, effects


def _results(inventory, study, batch_for):
    batches = {}
    tables = {key: [] for key in TABLES}
    by_key = {}
    for variant in VARIANTS:
        plan = inventory
        if variant != "reference":
            plan, stations = study.compile(inventory, variant)
            tables["stations"].extend(stations)
        expanded = expand_plan(plan)
        batch = batch_for(variant, expanded)
        batches[variant] = (expanded, batch)
        if variant == "reference":
            reference = {r[0]["phase"]: r for r in batch if r[0]["scenario"] == "nominal"}
        nominal, effects = _nominal_rows(variant, batch, reference)
        tables["nominal"].extend(nominal)
        tables["effects"].extend(effects)
        ranks, _ = analyze(plan, batch)
        for row in ranks:
            key = row["phase"], row["group"]
            original = by_key.setdefault(key, row)
            tables["rankings"].append(dict(variant=variant, **row, reference_rank=original["rank"],
                                           reference_range_counts=original["range_counts"],
                                           range_change_counts=row["range_counts"]-original["range_counts"]))
    return dict(version="1", **tables), batches


def render(result, phases):
    titles = ["Operating point", "Flow assumption", "Nominal counts", "Δ counts from reference", "Open effects"]
    nominal = []
    for r in result["nominal"]:
        change = "—" if r["change_counts"] is None else f"{r['change_counts']:+.6f}"
        case = f'<a href="{r["variant"]}/{escape(r["case_id"])}/summary.html">{r["counts"]:.6f}</a>'
        nominal.append([r["phase"], r["variant"], case, change, str(r["unresolved"])])
    leading = []
    samples = {(r["phase"], r["group"], r["variant"]): r for r in result["rankings"]}
    for phase in phases:
        groups = [r["group"] for r in result["rankings"] if r["phase"] == phase and r["variant"] == "reference"]
        for group in groups:
            values = [samples[phase, group, variant] for variant in VARIANTS]
            leading.append([phase, escape(group.replace("_", " ")),
                            *(f'{r["range_counts"]:.6f} ({r["rank"]})' for r in values)])

    def table(head, rows):
        return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{cell}</th>" for cell in head)
                + "</tr></thead><tbody>" + "".join(
                    "<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
                + "</tbody></table></div>")

    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ATR 42 local-flow sensitivity</title><style>
body{font:16px/1.55 system-ui;color:#173547;background:#f8fafb;max-width:1000px;margin:4% auto;padding:0 3%}
h1,h2{line-height:1.2}a{color:#00685c}.scroll{overflow:auto}table{width:100%;border-collapse:collapse}
th,td{padding:9px 12px;border-bottom:1px solid #dce6ec;text-align:left;white-space:nowrap}
td:nth-child(n+3),th:nth-child(n+3){text-align:right;font-variant-numeric:tabular-nums}
th{background:#173547;color:white}aside{padding:12px;background:#fff4df;border-left:4px solid #b67425}
</style><h1>ATR 42 local-flow sensitivity</h1>
<aside>Illustrative flow states and manufacturing limits. All totals apply to the evaluated scope.</aside>
<p><a href="stations.csv">Station conditions</a> · <a href="effects.csv">Nominal effects</a> ·
<a href="rankings.csv">Tolerance ranges</a> · <a href="comparison.json">Full results</a></p>
<h2>Nominal geometry</h2>
<p>Changes reflect different flow assumptions at the same aircraft operating point.</p>""" + table(titles, nominal) + """
<h2>Manufacturing ranges by phase</h2>
<p>Each range is in drag counts. Parentheses show the rank within that phase and assumption.</p>""" + table(
        ["Phase", "Group", "Freestream reference", "Surface speeds", "With slipstream"], leading) + "</html>"


def run(out=OUTPUT, inventory_path=INPUT, flow_path=FLOW):
    inventory, study = load_inventory(inventory_path), load_flow_study(flow_path)
    result, batches = _results(inventory, study, lambda _, plan: list(summarize(plan)))
    # Validate all variants before publication and reserve a fresh destination.
    out.mkdir(parents=True, exist_ok=False)
    for variant, (plan, batch) in batches.items():
        publish(out / variant, plan, batch)
    for filename, model in (("inventory.snapshot.json", inventory), ("flow.snapshot.json", study)):
        # Keep model insertion order for reproducible case and report ordering.
        (out / filename).write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
    for table in TABLES:
        write_csv(out / f"{table}.csv", result[table])
    (out / "comparison.json").write_bytes(serialize(result))
    (out / "index.html").write_bytes(render(result, inventory.points).encode())
    (out / "flow.manifest.json").write_bytes(serialize({name: digest((out / name).read_bytes()) for name in FILES}))
    return result


def verify(out):
    hashes = load_data(out / "flow.manifest.json")
    if not isinstance(hashes, dict) or set(hashes) != set(FILES):
        raise ValueError("Unexpected or incomplete flow manifest")
    for name in FILES:
        if digest((out / name).read_bytes()) != hashes[name]:
            raise ValueError(f"Flow checksum mismatch for {name}")
    inventory = load_inventory(out / "inventory.snapshot.json")
    study = load_flow_study(out / "flow.snapshot.json")

    def replay(variant, expected):
        plan, batch = verified_batch(out / variant)
        if plan != expected:
            raise ValueError(f"Saved {variant} inventory does not match the flow study")
        return batch

    result, batches = _results(inventory, study, replay)
    if load_data(out / "comparison.json") != result:
        raise ValueError("Flow comparison replay mismatch")
    return sum(len(batch) for _, batch in batches.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--flow", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            if args.inventory or args.flow or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} local-flow study cases")
        else:
            out = args.output or OUTPUT
            result = run(out, args.inventory or INPUT, args.flow or FLOW)
            print(f"Saved {len(result['rankings'])} tolerance rankings and local-flow diagnostics in {out}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
