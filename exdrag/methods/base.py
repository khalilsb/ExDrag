"""Native reference quantities and common conversions."""
from dataclasses import dataclass
from math import isclose
from ..schema import Station


class Unsupported(ValueError):
    """A well-formed feature outside an available method's scope."""


@dataclass(frozen=True)
class Estimate:
    method: str
    source: str
    force_N: float
    note: str
    basis: str
    q_basis_Pa: float | None = None
    area_basis_m2: float | None = None
    coefficient: float | None = None
    projection: float = 1.0
    size_over_delta: float | None = None
    kind: str = "screening"
    # Comparison only: the same item under an alternative closure assumption, never summed into a total.
    critical_onset_force_N: float | None = None


def require(condition, reason):
    if not condition:
        raise Unsupported(reason)


def transverse(angle):
    require(isclose(angle, 90, abs_tol=1e-8), "Only transverse edges are supported")


def immersed(station: Station, size: float):
    require(station.state == "attached_turbulent", "Requires attached turbulent flow")
    require(station.thickness_m and station.thickness_definition,
            "Missing upstream thickness or thickness definition")
    ratio = size / station.thickness_m
    require(0 < ratio < 1, "Characteristic height must be inside the boundary layer")
    return ratio


def coefficient(method, source, note, basis, q, area, cd, station, ratio=None):
    cos = station.drag_projection
    return Estimate(method, source, q * area * cd * cos, note, basis, q, area, cd, cos, ratio)


def interpolate(x, xs, ys, label):
    from bisect import bisect_right
    require(xs[0] <= x <= xs[-1] or isclose(x, xs[0]) or isclose(x, xs[-1]),
            f"Outside tabulated {label} range")
    x = max(xs[0], min(xs[-1], x))
    i = min(bisect_right(xs, x) - 1, len(xs) - 2)
    return ys[i] + (x - xs[i]) / (xs[i+1] - xs[i]) * (ys[i+1] - ys[i])
