"""One auditable ledger row per input effect. Never infer a zero from missing data."""
from dataclasses import asdict, fields
from math import fsum, isfinite
from .schema import Case
from .provenance import identity
from .methods import calculate, Unsupported, Estimate


def normalize(force, q_inf, area):
    if not isfinite(force):
        raise ValueError("Non-finite force")
    drag_area = force / q_inf if q_inf > 0 else None
    cd = drag_area / area if drag_area is not None else None
    counts = cd * 1e4 if cd is not None else None
    if counts is not None and not isfinite(counts):
        raise ValueError("Non-finite drag counts")
    return dict(force_N=force, drag_area_m2=drag_area, delta_cd=cd, counts=counts)


def evaluate(case: Case | dict) -> dict:
    """Accept an input mapping or validated case. Returns a JSON-compatible report."""
    if isinstance(case, Case):
        case = case.model_dump()
    m = Case.model_validate(case)
    c, b = m.case, m.baseline
    rows = []
    declared = set()
    for f in m.inventory():
        if f.action != "comparison":
            declared.update([f.effect, *f.covers])
        row = dict(id=f.id, zone=f.zone, effect=f.effect, owner=f.owner, count=f.count,
                   station=f.station, geometry=f.geometry.type, action=f.action,
                   covers="|".join(f.covers), evidence=f.evidence, status=f.action)
        row.update({field.name: None for field in fields(Estimate)})
        row.update(drag_area_m2=None, delta_cd=None, counts=None)
        # Alternative-closure columns stay last, so the priced columns keep their order.
        row.pop("critical_onset_force_N")
        row.update(critical_onset_force_N=None, critical_onset_counts=None)
        rows.append(row)
        if f.action in ("included", "unresolved"):
            row["note"] = f.evidence or getattr(f.geometry, "reason", None) or "Pending input"
            continue
        try:
            estimate = calculate(m, f)
        except Unsupported as exc:
            row.update(status="unresolved", note=str(exc))
            continue
        row.update(asdict(estimate))
        row.update(normalize(estimate.force_N*f.count, c.q_inf_Pa, b.S_ref_m2))
        if estimate.critical_onset_force_N is not None:
            alternative = normalize(estimate.critical_onset_force_N*f.count, c.q_inf_Pa, b.S_ref_m2)
            row.update(critical_onset_force_N=alternative["force_N"], critical_onset_counts=alternative["counts"])
        row["status"] = "comparison" if f.action == "comparison" else estimate.kind

    active = [r for r in rows if r["action"] == "add" and r["force_N"] is not None]
    missing = [r["id"] for r in rows if r["status"] == "unresolved" and r["action"] != "comparison"]

    absent = sorted(set(m.study.expected_effects) - declared) if m.study else []
    coverage = "incomplete" if missing or absent else "declared_scope_only"

    def subtotal(group):
        if not group:
            return None
        return normalize(fsum(r["force_N"] for r in group), c.q_inf_Pa, b.S_ref_m2)

    def critical_onset():
        """The evaluated subtotal with every rough wall under the critical-onset closure. Comparison only."""
        if not active or any(r["geometry"] == "rough_wall" and r["critical_onset_force_N"] is None for r in active):
            return None
        return normalize(fsum(r["critical_onset_force_N"] if r["geometry"] == "rough_wall" else r["force_N"]
                              for r in active), c.q_inf_Pa, b.S_ref_m2)

    point = m.study.operating_point if m.study else None
    return dict(**identity(m), schema_version=m.schema_version,
                study=m.study.model_dump() if m.study else None,
                flight_state=point.derived(b.S_ref_m2) if point else None,
                undeclared_conditions=point.undeclared() if point else [],
                missing_effects=absent, baseline=b.id, case=c.id, S_ref_m2=b.S_ref_m2,
                q_inf_Pa=c.q_inf_Pa, rows=rows, unresolved=missing,
                boundary_layers={key: asdict(layer) for key, station in c.local_flow.items()
                                 if (layer := station.plate_result()) is not None},
                coverage=coverage,
                supplied=subtotal([r for r in active if r["status"] == "supplied"]),
                screening=subtotal([r for r in active if r["status"] == "screening"]),
                evaluated_subtotal=subtotal(active),
                zones={zone: subtotal([r for r in active if r["zone"] == zone])
                       for zone in sorted({r["zone"] for r in rows})},
                critical_onset_subtotal=critical_onset())
