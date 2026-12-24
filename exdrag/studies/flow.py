"""Compare manufacturing sensitivities under a reference flow and two prescribed local-flow variants."""
from html import escape
from math import fsum

from ..artifacts import check_manifest, write_csv, write_manifest
from ..io import load_data
from ..matching import require_matched
from ..provenance import serialize
from ..roughness import CRITICAL_ONSET_KS_PLUS
from ..svg import SERIES, bar_chart
from .inventory import publish, summarize, verified_batch
from .local_flow import load_flow_study
from .plan import load_inventory
from .ranking import analyze, expand_plan

TITLES = dict(reference="Freestream reference", surface="Surface speeds", powered="With slipstream",
              coarse="Coarse-mesh lines")
BASE_TABLES = ("rankings", "nominal", "effects", "stations")
MESH_BARS = 12


def table_names(study):
    """Table names. The mesh tables exist only when a line supplies a second mesh."""
    return BASE_TABLES + (("meshes", "mesh_totals") if "coarse" in study.variants() else ())


def files(study):
    return ("inventory.snapshot.json", "flow.snapshot.json", "index.html", "comparison.json",
            *(f"{table}.csv" for table in table_names(study)),
            *(f"{variant}/study.manifest.json" for variant in study.variants()))


def _ledger(result):
    return {r["effect"]: r for r in result["rows"] if r["action"] != "comparison"}


def _nominal_rows(variant, batch, reference):
    nominal, effects = [], []
    for row, _, case, result in batch:
        if row["scenario"] != "nominal":
            continue
        old_row, _, old_case, old_result = reference[row["phase"]]
        # Local flow is the subject of this comparison. Everything else must agree.
        require_matched(old_case, case, ("operating_point", "expected_effects"), flow=False)
        if ([f.model_dump(exclude={"station"}) for f in case.inventory()]
                != [f.model_dump(exclude={"station"}) for f in old_case.inventory()]):
            raise ValueError("Flow comparison changed the feature inventory")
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


def _mesh_rows(study, surface, coarse):
    """Force change between the fine and coarse lines, for effects on stations that carry both."""
    watched = study.coarse_stations()
    rows, totals = [], []
    for (a, _, a_case, a_result), (b, _, b_case, b_result) in zip(surface, coarse):
        phase = a["phase"]
        if a["scenario"] != "nominal":
            continue
        old, new = _ledger(a_result), _ledger(b_result)
        # Both lines can pass and a method still refuse one of them. Totals of different scope are no drag change.
        moved = [k for k in old if old[k]["status"] != new[k]["status"]]
        if moved:
            raise ValueError(f"Mesh dependent: {phase} changes coverage on the coarse mesh for {', '.join(moved)}")
        for effect, before in old.items():
            if before["station"] not in watched[phase]:
                continue
            after = new[effect]
            both = before["counts"] is not None and after["counts"] is not None
            rows.append(dict(phase=phase, effect=effect, station=before["station"],
                             fine_status=before["status"], coarse_status=after["status"],
                             fine_counts=before["counts"], coarse_counts=after["counts"],
                             change_counts=after["counts"]-before["counts"] if both else None))
        totals.append(dict(phase=phase, fine_counts=a["subtotal_counts"], coarse_counts=b["subtotal_counts"],
                           change_counts=b["subtotal_counts"]-a["subtotal_counts"],
                           limit_counts=study.max_mesh_force_change_counts))
    if not rows:
        raise ValueError("No effect is assigned to a station with a coarse line")
    return rows, totals


def _check_mesh_limit(study, totals):
    limit = study.max_mesh_force_change_counts
    if limit is None:
        return
    for row in totals:
        if abs(row["change_counts"]) > limit:
            raise ValueError(f"Mesh dependent: {row['phase']} changes by {row['change_counts']:+.6f} counts "
                             f"on the coarse mesh, limit {limit:g}")


def _results(inventory, study, batch_for):
    batches = {}
    variants = study.variants()
    tables = {key: [] for key in table_names(study)}
    by_key = {}
    for variant in variants:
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
    if "coarse" in batches:
        tables["meshes"], tables["mesh_totals"] = _mesh_rows(study, batches["surface"][1], batches["coarse"][1])
        _check_mesh_limit(study, tables["mesh_totals"])
    return dict(version="1", **tables), batches


def _onset_cell(row):
    if row["critical_onset_range_counts"] is None:
        return "not available"
    rank = "" if row["critical_onset_rank"] is None else f' ({row["critical_onset_rank"]})'
    return f'{row["critical_onset_range_counts"]:.6f}{rank}'


def _onset_note(rows):
    """Name the groups whose rank depends on the onset regime, and where no alternative exists."""
    def label(group):
        return escape(group.replace("_", " "))
    dependent = dict.fromkeys(r["group"] for r in rows if r["regime_dependent"])
    missing = [f'{r["phase"]}, {TITLES[r["variant"]].lower()} ({label(r["group"])})'
               for r in rows if r["critical_onset_range_counts"] is None]
    note = (f"<p>Critical onset is a comparison only: every rough wall is hydraulically smooth below "
            f"ks+ {CRITICAL_ONSET_KS_PLUS:g}. The priced ranks above use gradual onset. "
            f"Regime-dependent: {', '.join(map(label, dependent)) or 'none'}.")
    if missing:
        note += (f" Above onset no alternative exists, so that phase has no onset rank: {'; '.join(missing)}.")
    return note + "</p>"


def _mesh_chart(rows, phases):
    """Coarse minus fine counts of each watched effect, the largest first and the smallest summed."""
    changes = {}
    for r in rows:
        changes.setdefault(r["effect"], {})[r["phase"]] = r["change_counts"]
    largest = lambda item: max((abs(v) for v in item[1].values() if v is not None), default=0)
    ordered = sorted(changes.items(), key=lambda item: (-largest(item), item[0]))
    if len(ordered) > MESH_BARS:
        rest = [by_phase for _, by_phase in ordered[MESH_BARS - 1:]]
        others = {p: fsum(v[p] for v in rest if v.get(p) is not None) for p in phases}
        ordered = ordered[:MESH_BARS - 1] + [(f"{len(rest)} others", others)]
    return bar_chart([(effect, tuple(by_phase.get(p) for p in phases)) for effect, by_phase in ordered],
                     title="Coarse minus fine mesh, by effect", unit="Change in counts", ids=("mt", "md"),
                     series=[(p.capitalize(), SERIES[k % len(SERIES)]) for k, p in enumerate(phases)],
                     fmt=lambda v: f"{v:+.6f}",
                     description="Change in the drag counts of each effect on a station with two extracted lines, "
                                 "from the fine mesh to the coarse one.")


def render(result, plan, study):
    titles = ["Operating point", "Flow assumption", "Nominal counts", "Δ counts from reference", "Open effects"]
    nominal = []
    for r in result["nominal"]:
        change = "—" if r["change_counts"] is None else f"{r['change_counts']:+.6f}"
        case = f'<a href="{r["variant"]}/{escape(r["case_id"])}/summary.html">{r["counts"]:.6f}</a>'
        nominal.append([r["phase"], r["variant"], case, change, str(r["unresolved"])])
    leading, onset = [], []
    samples = {(r["phase"], r["group"], r["variant"]): r for r in result["rankings"]}
    for phase in plan.points:
        groups = [r["group"] for r in result["rankings"] if r["phase"] == phase and r["variant"] == "reference"]
        for group in groups:
            values = [samples[phase, group, variant] for variant in study.variants()]
            leading.append([phase, escape(group.replace("_", " ")),
                            *(f'{r["range_counts"]:.6f} ({r["rank"]})' for r in values)])
            onset.append([phase, escape(group.replace("_", " ")), *map(_onset_cell, values)])

    def table(head, rows):
        return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{cell}</th>" for cell in head)
                + "</tr></thead><tbody>" + "".join(
                    "<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
                + "</tbody></table></div>")

    variants = study.variants()
    value = {(r["phase"], r["variant"]): r["counts"] for r in result["nominal"]}
    chart = bar_chart([(p, tuple(value.get((p, v)) for v in variants)) for p in plan.points],
                      title="Nominal drag under each flow assumption", unit="Counts", ids=("ft", "fd"),
                      series=[(TITLES[v], SERIES[k % len(SERIES)]) for k, v in enumerate(variants)],
                      description="Evaluated drag counts of the nominal geometry at each phase, under each "
                                  "local-flow assumption.")
    meshes = ""
    if "mesh_totals" in result:
        rows = [[r["phase"], f'{r["fine_counts"]:.6f}', f'{r["coarse_counts"]:.6f}',
                 f'{r["change_counts"]:+.6f}', "none" if r["limit_counts"] is None else f'{r["limit_counts"]:g}'] for r in result["mesh_totals"]]
        meshes = ("""<h2>Mesh dependence</h2>
<p>Nominal counts with each extracted line taken from its fine and its coarse mesh. See <a href="meshes.csv">effects</a>.</p>"""
                  + _mesh_chart(result["meshes"], list(plan.points))
                  + table(["Operating point", "Fine mesh", "Coarse mesh", "Change", "Limit"], rows))

    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ExDrag | Local-flow sensitivity</title><style>
body{font:16px/1.55 system-ui;color:#173547;background:#f8fafb;max-width:1000px;margin:4% auto;padding:0 3%}
h1,h2{line-height:1.2}a{color:#00685c}.scroll{overflow:auto}table{width:100%;border-collapse:collapse}
th,td{padding:9px 12px;border-bottom:1px solid #dce6ec;text-align:left;white-space:nowrap}
td:nth-child(n+3),th:nth-child(n+3){text-align:right;font-variant-numeric:tabular-nums}
th{background:#173547;color:white}aside{padding:12px;background:#fff4df;border-left:4px solid #b67425}
svg{max-width:100%;height:auto;display:block;margin:12px 0}</style><h1>Local-flow sensitivity</h1>
""" + f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)}</p>" + """
<aside>Illustrative flow states and manufacturing limits. All totals apply to the evaluated scope.</aside>
<p><a href="stations.csv">Station conditions</a> · <a href="effects.csv">Nominal effects</a> ·
<a href="rankings.csv">Tolerance ranges</a> · <a href="comparison.json">Full results</a></p>
<h2>Nominal geometry</h2>
<p>Changes reflect different flow assumptions at the same aircraft operating point.</p>""" + chart + table(titles, nominal) + """
<h2>Manufacturing ranges by phase</h2>
<p>Each range is in drag counts. Parentheses show the rank within that phase and assumption.</p>""" + table(
        ["Phase", "Group", *(TITLES[v] for v in study.variants())], leading) + """
<h2>Ranges under critical onset</h2>""" + _onset_note(result["rankings"]) + table(
        ["Phase", "Group", *(TITLES[v] for v in study.variants())], onset) + meshes + "</html>"


def run(out, inventory_path, flow_path):
    """Evaluate the inventory under each flow variant and save a fresh study in out."""
    inventory, study = load_inventory(inventory_path), load_flow_study(flow_path)
    result, batches = _results(inventory, study, lambda _, plan: list(summarize(plan)))
    # Validate all variants before publication and reserve a fresh destination.
    out.mkdir(parents=True, exist_ok=False)
    for variant, (plan, batch) in batches.items():
        publish(out / variant, plan, batch)
    manifest_files = files(study)
    for filename, model in (("inventory.snapshot.json", inventory), ("flow.snapshot.json", study)):
        # Keep model insertion order for reproducible case and report ordering.
        (out / filename).write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
    for table in table_names(study):
        write_csv(out / f"{table}.csv", result[table])
    (out / "comparison.json").write_bytes(serialize(result))
    (out / "index.html").write_bytes(render(result, inventory, study).encode())
    write_manifest(out / "flow.manifest.json", out, manifest_files)
    return result


def verify(out):
    """Return the number of cases after checking hashes and replaying every variant."""
    study = load_flow_study(out / "flow.snapshot.json")
    check_manifest(out, load_data(out / "flow.manifest.json"), files(study), "flow")
    inventory = load_inventory(out / "inventory.snapshot.json")

    def replay(variant, expected):
        plan, batch = verified_batch(out / variant)
        if plan != expected:
            raise ValueError(f"Saved {variant} inventory does not match the flow study")
        return batch

    result, batches = _results(inventory, study, replay)
    if load_data(out / "comparison.json") != result:
        raise ValueError("Flow comparison replay mismatch")
    return sum(len(batch) for _, batch in batches.values())

