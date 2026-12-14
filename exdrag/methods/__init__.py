from .base import Estimate, Unsupported, require
from .gaps import groove, cavity
from .joints import sheet_joint, tn695, forward_joint, curve
from .systems import finish, transition, cooling, rough_finish
from ..schema import Case, Feature, Unmodeled, Installed, Cooling, Strip

_LOCAL = {"sheet_joint": sheet_joint, "plain_lap": tn695, "brazier_head": tn695, "forward_joint": forward_joint,
          "step_curve": curve, "groove": groove, "groove_curve": groove, "cavity_curve": cavity, "finish_patch": finish, "rough_wall": rough_finish}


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
        s = c.local_flow[feature.station].resolved(power_law=g.type in ("plain_lap", "brazier_head"))
        if g.type in {"plain_lap", "brazier_head", "forward_joint", "sheet_joint", "step_curve",
                      "groove", "groove_curve", "cavity_curve"}:
            require(s.thickness_definition in {"delta99", "historical_power_law_edge",
                                               "one_seventh_power_edge"},
                    "Use delta99, one_seventh_power_edge or historical_power_law_edge")
        if isinstance(g, Strip):
            result = transition(g, s, model.baseline)
        else:
            result = _LOCAL[g.type](g, s)
    require(feature.method is None or feature.method == result.method,
            f"Requested method does not match {result.method}")
    return result
