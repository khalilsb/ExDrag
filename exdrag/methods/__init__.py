"""Dispatch each geometry to its method. Register a new local method once, in LOCAL."""
from collections.abc import Callable
from dataclasses import dataclass

from .base import Estimate, Unsupported, require
from .bodies import axial_body, blister, dome, rod, strut, vent_pipe, wall_body
from .gaps import cavity, groove, groove_range, published_cavity
from .joints import sheet_joint, tn695, forward_joint, curve, sharp_strip
from .systems import finish, transition, cooling, rough_finish
from ..schema import Case, Feature, Unmodeled, Installed, Cooling, Strip

EDGE_THICKNESS = {"delta99", "historical_power_law_edge", "one_seventh_power_edge"}


@dataclass(frozen=True)
class Local:
    """A station method and the boundary-layer thickness it requires."""
    estimate: Callable
    edge_thickness: bool = True
    power_law: bool = False


LOCAL = {
    "plain_lap": Local(tn695, power_law=True),
    "brazier_head": Local(tn695, power_law=True),
    "forward_joint": Local(forward_joint),
    "sheet_joint": Local(sheet_joint),
    "step_curve": Local(curve),
    "groove": Local(groove),
    "groove_curve": Local(groove),
    "groove_range": Local(groove_range),
    "cavity_curve": Local(cavity),
    "cavity": Local(published_cavity),
    "finish_patch": Local(finish, edge_thickness=False),
    "rough_wall": Local(rough_finish, edge_thickness=False),
    "wall_body": Local(wall_body),
    "rod": Local(rod),
    "dome": Local(dome),
    "blister": Local(blister),
    "strut": Local(strut),
    "vent_pipe": Local(vent_pipe),
    "axial_body": Local(axial_body),
    "sharp_strip": Local(sharp_strip),
}


def calculate(model: Case, feature: Feature) -> Estimate:
    g, c = feature.geometry, model.case
    if isinstance(g, Unmodeled):
        raise Unsupported(g.reason)
    if isinstance(g, Installed):
        require(c.q_inf_Pa > 0, "Installed drag area needs nonzero freestream pressure")
        result = Estimate("installed_area_v1", g.source, g.delta_drag_area_m2*c.q_inf_Pa,
                          "Increment supplied directly on freestream basis.",
                          "freestream/drag_area", c.q_inf_Pa, g.delta_drag_area_m2,
                          kind="supplied")
    elif isinstance(g, Cooling):
        result = cooling(g, c)
    else:
        require(feature.station is not None, "Missing station")
        station = c.local_flow[feature.station]
        require(station.unresolved_reason is None, f"Station {feature.station}: {station.unresolved_reason}")
        if isinstance(g, Strip):
            result = transition(g, station.resolved(), model.baseline)
        else:
            method = LOCAL[g.type]
            s = station.resolved(power_law=method.power_law)
            if method.edge_thickness:
                require(s.thickness_definition in EDGE_THICKNESS,
                        "Use delta99, one_seventh_power_edge or historical_power_law_edge")
            result = method.estimate(g, s)
    require(feature.method is None or feature.method == result.method,
            f"Requested method does not match {result.method}")
    return result
