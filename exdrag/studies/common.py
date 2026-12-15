"""Matched per-effect comparison and spreadsheet-safe CSV output shared by the study runners."""
import csv

from ..accounting import evaluate


def compare(a, b):
    """Matched evaluated effects only. Preserve every pending key as a blank."""
    if a.baseline != b.baseline or a.case.model_dump(exclude={"id"}) != b.case.model_dump(exclude={"id"}):
        raise ValueError("Different baseline or flow")
    for field in ("operating_point", "flow_reference", "scope_reference", "expected_effects"):
        if getattr(a.study, field) != getattr(b.study, field):
            raise ValueError(f"Different {field}")
    left, right = evaluate(a), evaluate(b)
    if left["missing_effects"] or right["missing_effects"]:
        raise ValueError("Scope is missing effects")
    def keyed(result):
        return {r["effect"]: r for r in result["rows"] if r["action"] != "comparison"}
    old, new = keyed(left), keyed(right)
    if old.keys() != new.keys():
        raise ValueError("Effect set changed")
    for key, r in old.items():
        s = new[key]
        if any(r[k] != s[k] for k in ("action", "owner", "covers", "status", "station", "zone", "count", "geometry")):
            raise ValueError(f"Changed ownership, applicability or installation for {key}")
        priced = r["force_N"] is not None
        yield dict(effect=key, status=r["status"], before_counts=r["counts"], after_counts=s["counts"],
                   delta_counts=s["counts"]-r["counts"] if priced else None,
                   delta_N=s["force_N"]-r["force_N"] if priced else None,
                   before_method=r["method"], after_method=s["method"], reason="" if priced else s["note"])


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                             else v for k, v in row.items()})
