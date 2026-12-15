"""The single definition of matched cases. Every comparison states which parts must agree."""
from .schema import Baseline, Case, Condition

# The minimum common datum when two runs may have different baseline ownership.
DATUM = ("S_ref_m2", "transition")


def require_matched(a: Case, b: Case, study_fields, *, baseline=tuple(Baseline.model_fields), flow=True):
    """Raise ValueError naming the first difference in datum, flow or declared study state.

    Pass flow=False only where a different local flow is the subject of the comparison.
    """
    if a.study is None or b.study is None:
        raise ValueError("Matched comparisons require a study record in both cases")
    for field in baseline:
        if getattr(a.baseline, field) != getattr(b.baseline, field):
            raise ValueError(f"Different baseline {field}")
    if flow:
        for field in Condition.model_fields:
            if field != "id" and getattr(a.case, field) != getattr(b.case, field):
                raise ValueError(f"Different freestream or local flow: {field}")
    for field in study_fields:
        if field == "operating_point":
            changed = a.study.operating_point.differences(b.study.operating_point)
            if changed:
                raise ValueError(f"Different study operating_point: {', '.join(changed)}")
        elif getattr(a.study, field) != getattr(b.study, field):
            raise ValueError(f"Different study {field}")
