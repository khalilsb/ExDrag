"""Matched per-effect comparison shared by the study runners. CSV output lives in exdrag.artifacts."""
from ..accounting import evaluate
from ..artifacts import write_csv
from ..matching import require_matched

__all__ = ["compare", "write_csv"]  # write_csv is re-exported for the study runners


def compare(a, b):
    """Matched evaluated effects only. Preserve every pending key as a blank."""
    require_matched(a, b, ("operating_point", "flow_reference", "scope_reference", "expected_effects"))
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
