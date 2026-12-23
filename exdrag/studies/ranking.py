"""Rank deterministic manufacturing ranges within each prescribed operating point."""
from math import fsum, isclose

from ..provenance import digest
from .plan import Inventory


def _isolated_id(group, level):
    name = f"only_{group}_{level}"
    # Study scenario keys are limited to 31 characters.
    return name if len(name) <= 31 else f"only_{digest(group.encode())[:16]}_{level}"


def expand_plan(plan: Inventory) -> Inventory:
    """Preserve original scenarios and add two isolated limits per tolerance group."""
    if not any(t.priced for t in plan.tolerances.values()):
        raise ValueError("Ranking needs at least one priced tolerance in the plan")
    data = plan.model_dump()
    for group, tolerance in plan.tolerances.items():
        if not tolerance.priced:
            continue
        for level in ("low", "high"):
            name = _isolated_id(group, level)
            selected = {group: level}
            if name in data["scenarios"] and data["scenarios"][name] != selected:
                raise ValueError(f"Conflicting isolated scenario {name}")
            data["scenarios"][name] = selected
    return Inventory.model_validate(data)


def _response(group, tolerance, phase, runs):
    nominal, _ = runs[phase, "nominal"]
    row = dict(phase=phase, group=group, dimension=tolerance.dimension,
               unit=tolerance.dimension.rsplit("_", 1)[1], nominal=tolerance.nominal,
               reference_id=nominal["case_id"], reference_sha256=nominal["input_sha256"],
               coverage=nominal["coverage"], unresolved=nominal["unresolved"],
               missing=nominal["missing"], drawing_revision=tolerance.drawing_revision,
               inspection_station=tolerance.inspection_station, effects="|".join(tolerance.effects))
    for level in ("low", "high"):
        sample, changes = runs[phase, _isolated_id(group, level)]
        priced = {c["effect"] for c in changes if c["delta_counts"] is not None}
        if not priced.issuperset(tolerance.effects):
            raise ValueError(f"Unpriced or missing targets in {sample['case_id']}")
        for change in changes:
            if change["effect"] not in tolerance.effects and change["delta_N"] not in (None, 0):
                raise ValueError(f"Unexpected change to {change['effect']} in {sample['case_id']}")
        value = getattr(tolerance, level)
        step = value - tolerance.nominal
        row[level] = value
        row[f"{level}_case_id"] = sample["case_id"]
        row[f"{level}_sha256"] = sample["input_sha256"]
        row[f"{level}_delta_N"] = sample["change_N"]
        row[f"{level}_delta_counts"] = sample["change_counts"]
        row[f"{level}_counts_per_unit"] = sample["change_counts"]/step if step else None
        row[f"{level}_critical_onset_delta_counts"] = sample["critical_onset_change_counts"]

    # Low/high describe the input. Drag need not be monotonic or positive.
    for unit in ("counts", "N"):
        values = (0.0, row[f"low_delta_{unit}"], row[f"high_delta_{unit}"])
        row[f"range_{unit}"] = max(values) - min(values)
    # Comparison only: the same range with rough walls under the critical-onset closure.
    alternative = (0.0, row["low_critical_onset_delta_counts"], row["high_critical_onset_delta_counts"])
    row["critical_onset_range_counts"] = None if None in alternative else max(alternative) - min(alternative)
    row["regime_dependent"] = (None if row["critical_onset_range_counts"] is None else
                               not isclose(row["critical_onset_range_counts"], row["range_counts"],
                                           rel_tol=1e-9, abs_tol=1e-12))
    return row


def _reconcile(sample, selections, by_group):
    """Compare actual combined changes with the sum of the corresponding isolated moves."""
    moves = [(by_group[g], level) for g, level in selections.items() if level != "nominal"]
    keys = [key for row, _ in moves for key in row["effects"].split("|")]
    shared = len(keys) != len(set(keys))
    check = dict(phase=sample["phase"], scenario=sample["scenario"], case_id=sample["case_id"],
                 input_sha256=sample["input_sha256"], shared_effects=shared,
                 selections="|".join(f"{r['group']}={level}" for r, level in moves))
    agrees = True
    for unit in ("counts", "N"):
        combined = sample[f"change_{unit}"]
        isolated = fsum(row[f"{level}_delta_{unit}"] for row, level in moves)
        check[f"combined_{unit}"] = combined
        check[f"isolated_sum_{unit}"] = isolated
        check[f"residual_{unit}"] = combined - isolated
        agrees &= isclose(combined, isolated, rel_tol=1e-10, abs_tol=1e-12)
    if not agrees and not shared:
        raise ValueError(f"Independent effects do not reconcile in {sample['case_id']}")
    check["status"] = "additive" if agrees else "interaction"
    return check


def _ranks(rows, key):
    """Competition ranks by descending range. None for every group if any range is unavailable."""
    rows = list(rows)
    if any(r[key] is None for r in rows):
        return {r["group"]: None for r in sorted(rows, key=lambda r: r["group"])}
    ranks, previous = {}, None
    for index, row in enumerate(sorted(rows, key=lambda r: (-r[key], r["group"])), 1):
        if row[key] != previous:
            rank, previous = index, row[key]
        ranks[row["group"]] = rank
    return ranks


def analyze(plan: Inventory, batch):
    """Use the original plan and its expanded, matched inventory batch."""
    expanded = expand_plan(plan)
    runs = {}
    for summary, effects, case, _ in batch:
        key = (summary["phase"], summary["scenario"])
        if key in runs or case != expanded.build(*key):
            raise ValueError(f"Duplicate or mismatched sensitivity case {case.case.id}")
        runs[key] = summary, effects
    if len(runs) != len(plan.points) * len(expanded.scenarios):
        raise ValueError("Incomplete sensitivity batch")
    rankings, checks = [], []
    for phase in plan.points:
        by_group = {name: _response(name, t, phase, runs) for name, t in plan.tolerances.items() if t.priced}
        alternative = _ranks(by_group.values(), "critical_onset_range_counts")
        for row, rank in _ranks(by_group.values(), "range_counts").items():
            rankings.append(dict(rank=rank, **by_group[row], critical_onset_rank=alternative.get(row)))
        for scenario, selections in plan.scenarios.items():
            if scenario != "nominal":
                sample, _ = runs[phase, scenario]
                checks.append(_reconcile(sample, selections, by_group))
    return rankings, checks
