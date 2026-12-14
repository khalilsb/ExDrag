"""Packaged source records. Benchmarks remain separate from active coefficients."""
import json
from functools import lru_cache
from importlib.resources import files


@lru_cache
def _load():
    return json.loads(files("exdrag").joinpath("data", "empirical.json").read_text(encoding="utf-8"))


def model(key):
    return dict(_load()["models"][key])


def catalog():
    """Return a copy suitable for serialization or inspection."""
    from copy import deepcopy
    return deepcopy(_load())


def hoerner_points(series):
    """Convert the selected scan coordinates to axis units, retaining duplicate x values."""
    h = _load()["hoerner"][series]
    if "anchors" not in h:
        return [tuple(pair) for pair in h["points"]]

    def axis(pixel, calibration, digits):
        p0, v0, p1, v1 = calibration
        return round(v0 + (pixel-p0)*(v1-v0)/(p1-p0), digits)

    return [tuple(axis(p, a, n) for p, a, n in zip(point, h["anchors"], h["decimals"]))
            for point in h["points"]]


def hoerner_rows():
    """Flat export including local pixel coordinates, axis anchors and source conditions."""
    for key, h in _load()["hoerner"].items():
        for i, (x, y) in enumerate(hoerner_points(key)):
            px, py = h["points"][i] if "anchors" in h else (None, None)
            active = key == "joints" and x in ("c", "d", "e", "g")
            yield dict(series=key, figure=h["figure"], page=h["printed_page"], pdf_page=h["pdf_page"],
                       title=h["title"], reading=h["reading"], x_name=h["x"], x=x, y_name=h["y"], y=y,
                       basis=h["basis"], conditions=h["conditions"],
                       usage="opt_in_screen" if active else "reference_only",
                       pixel_x=px, pixel_y=py, anchors=json.dumps(h["anchors"]) if px is not None else "",
                       source_url=h["url"], catalog_version=_load()["version"])


def groove_reference(*, figure, width_m, depth_m, span_m, delta_m, x_m, q_edge_Pa,
                     attached_turbulent, transverse_flush_blind_rectangular):
    """Reconstruct a chart force at its stated conditions. Never enters the aircraft ledger."""
    from math import isclose, isfinite
    from .methods.base import interpolate
    if not all(isfinite(v) and v > 0 for v in (width_m, depth_m, span_m, delta_m, x_m, q_edge_Pa)):
        raise ValueError("Expected positive finite dimensions and edge pressure")
    if attached_turbulent is not True or transverse_flush_blind_rectangular is not True or span_m/width_m <= 8:
        raise ValueError("Requires an attached turbulent transverse flush long rectangular blind groove")
    if figure == 20:
        scale, axis, key = width_m, depth_m/width_m, "groove_width_trace"
    elif figure == 21:
        scale, axis, key = depth_m, width_m/depth_m, "groove_depth_trace"
    else:
        raise ValueError("Select Figure 20 or 21")
    if not isclose(scale/delta_m, .06, rel_tol=1e-6) or not isclose(scale/x_m, .001, rel_tol=1e-6):
        raise ValueError("Characteristic size/delta or size/x differs from the figure")
    h = _load()["hoerner"][key]
    xs, ys = zip(*hoerner_points(key))
    cd = interpolate(axis, xs, ys, h["x"])
    area = scale*span_m
    return dict(series=key, coefficient=cd, area_m2=area, q_edge_Pa=q_edge_Pa, basis=h["basis"],
                force_N=q_edge_Pa*area*cd, usage="reference_only", url=h["url"])
