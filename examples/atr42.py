"""Reproduce the fixed-condition joint comparison from the repository root."""
import csv
from math import isclose
from pathlib import Path

from exdrag import Case, evaluate, load_case, write_results


def cruise():
    """ISA troposphere, SI. Inputs specific to the ATR 2022 fact sheet example."""
    height = 24000 * 0.3048
    speed = 289 * 1852 / 3600
    temperature = 288.15 - 0.0065 * height
    pressure = 101325 * (temperature/288.15)**(9.80665/(0.0065*287.05287))
    density = pressure/(287.05287*temperature)
    viscosity = 1.458e-6 * temperature**1.5 / (temperature+110.4)
    q = 0.5*density*speed**2
    return dict(q=q, speed=speed, rho=density, mu=viscosity, T=temperature,
                mach=speed/(1.4*287.05287*temperature)**0.5,
                lift_coefficient=0.95*18600*9.80665/(q*54.5), N_per_count=q*54.5e-4)


def joint_variant(case, sketch):
    """Keep all physical keys, station states and dimensions fixed."""
    variant = case.model_dump()
    variant["study"]["geometry_revision"] = f"Fig10{sketch}"
    variant["case"]["id"] = f"atr42_600_{sketch}"
    for group in [variant, *variant["components"]]:
        for feature in group["features"]:
            g = feature["geometry"]
            if g["type"] == "sheet_joint":
                g["sketch"] = sketch
                feature["evidence"] = f"Illustrative Fig. 10{sketch} at unchanged thickness and span"
    return Case.model_validate(variant)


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


def run(out=Path("results/atr42")):
    case = load_case(Path(__file__).resolve().parents[1]/"cases/atr42_600.yaml")
    ref = cruise()
    if not (isclose(case.case.q_inf_Pa, ref["q"]) and
            isclose(case.case.V_inf_m_s, ref["speed"]) and case.baseline.S_ref_m2 == 54.5):
        raise ValueError("Cruise datum changed")
    rows, results = [], {}
    for label, model in [("sharp", case), ("bevel", joint_variant(case,"d")),
                         ("rounded", joint_variant(case,"e"))]:
        result = evaluate(model)
        delta = list(compare(case, model))
        rows.extend(dict(variant=label, **r) for r in delta)
        write_results(model, result, out/label)
        results[label] = result
        partial = result["evaluated_subtotal"]
        print(f"{label:8} {partial['counts']:.5f} counts, {partial['force_N']:.3f} N, "
              f"{len(result['unresolved'])} unresolved")
    with (out/"comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return results


if __name__ == "__main__":
    run()
