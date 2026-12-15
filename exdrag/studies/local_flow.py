"""Compile prescribed and supplied upstream boundary-layer states for a flow study."""
from itertools import pairwise
from typing import Annotated, Literal, Union

from pydantic import Field, model_validator

from ..io import load_data
from ..provenance import digest, serialize
from ..records import Fraction, Key, Nonnegative, Positive, Record
from ..schema import Station, WallInput
from .plan import FlowProxy, Inventory, Name

Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


def operating_point_digest(point, area_m2):
    """Bind a profile to the physical flight condition and normalization area.

    The free-text source is left out, as in matching, so a renamed reference keeps the binding.
    """
    return digest(serialize(dict(point=point.model_dump(exclude={"source"}), S_ref_m2=area_m2)))


class PrescribedStation(FlowProxy):
    kind: Literal["prescribed"]
    surface: str
    region: Literal["surface", "slipstream"]
    source: str


class ProfileStation(Record):
    """Resolved SI samples along the wall normal at one documented operating point."""
    kind: Literal["profile"]
    state: Literal["attached_turbulent"]
    surface: str
    source: str
    operating_point_sha256: Hash
    Ue_m_s: Positive
    rho_kg_m3: Positive
    mu_Pa_s: Positive
    y_m: list[Nonnegative] = Field(min_length=4)
    u_m_s: list[Nonnegative] = Field(min_length=4)
    drag_projection: Fraction = 1.0
    smooth_tau_wall_Pa: Positive | None = None
    dp_ds_Pa_m: float | None = None
    applicability: str | None = None

    @model_validator(mode="after")
    def validate_profile(self):
        if len(self.y_m) != len(self.u_m_s):
            raise ValueError("Profile arrays must have equal lengths")
        if self.y_m[0] != 0 or self.u_m_s[0] != 0:
            raise ValueError("Profile requires a no-slip wall point at y=0")
        if any(a >= b for a, b in pairwise(self.y_m)):
            raise ValueError("Wall-normal positions must increase strictly")
        edge = .99*self.Ue_m_s
        if (any(a > b for a, b in pairwise(self.u_m_s)) or self.u_m_s[-1] != self.Ue_m_s
                or self.u_m_s[-2] < edge or self.u_m_s[1] >= edge):
            raise ValueError("Require an attached monotone profile with an interior crossing and sampled edge")
        if (self.smooth_tau_wall_Pa is not None or self.dp_ds_Pa_m not in (None, 0)) and not self.applicability:
            raise ValueError("Document applicability for a supplied wall shear or nonzero pressure gradient")
        return self

    def resolve(self):
        normalized = [u/self.Ue_m_s for u in self.u_m_s]
        delta99 = None
        displacement = momentum = 0.0
        for xa, xb, a, b in zip(self.y_m, self.y_m[1:], normalized, normalized[1:]):
            width = xb-xa
            if delta99 is None and b >= .99:
                delta99 = xa + width*(.99-a)/(b-a)
            # Integrate u and u^2 exactly on each piecewise-linear interval.
            mean = (a+b)/2
            displacement += width*(1-mean)
            momentum += width*(mean-(a*a+a*b+b*b)/3)
        q = .5*self.rho_kg_m3*self.Ue_m_s**2
        wall = None
        if self.smooth_tau_wall_Pa is not None:
            wall = WallInput(Ue_m_s=self.Ue_m_s, rho_kg_m3=self.rho_kg_m3, mu_Pa_s=self.mu_Pa_s,
                             tau_wall_Pa=self.smooth_tau_wall_Pa, source=self.source)
        station = Station(q_edge_Pa=q, state="attached_turbulent", thickness_m=delta99,
                          thickness_definition="delta99", drag_projection=self.drag_projection,
                          smooth_wall=wall)
        stats = dict(delta_star_m=displacement, theta_m=momentum, shape_factor=displacement/momentum,
                     Re_theta=self.rho_kg_m3*self.Ue_m_s*momentum/self.mu_Pa_s,
                     cf=wall.tau_wall_Pa/q if wall else None)
        return station, stats


Input = Annotated[Union[PrescribedStation, ProfileStation], Field(discriminator="kind")]


class FlowStudy(Record):
    version: Literal["1"]
    reference: Key
    assignments: dict[Key, Key]
    surface: dict[Name, dict[Key, Input]]
    powered: dict[Name, dict[Key, PrescribedStation]]

    def compile(self, inventory: Inventory, variant):
        phases = set(inventory.points)
        if self.surface.keys() != phases or self.powered.keys() != phases:
            raise ValueError("Provide surface and powered station maps for every inventory phase")
        if variant not in ("surface", "powered"):
            raise ValueError(f"Unknown flow variant {variant}")
        if inventory.phase_stations or inventory.effect_stations:
            raise ValueError("Apply the flow study to the underlying inventory plan")
        data = inventory.model_dump()
        data["id"] = f"flow_{variant}"
        data["flow_reference"] = f"{self.reference}.{variant}.{digest(serialize(self.model_dump()))[:16]}"
        data["effect_stations"] = self.assignments
        diagnostics = []
        for phase, point in inventory.points.items():
            flow = point.flow()
            overrides = self.surface[phase]
            if any(isinstance(s, PrescribedStation) and s.region != "surface" for s in overrides.values()):
                raise ValueError("Surface station map requires surface conditions")
            if self.powered[phase].keys() - overrides.keys() or any(
                    s.region != "slipstream" for s in self.powered[phase].values()):
                raise ValueError("Powered entries must replace known surface stations with slipstream inputs")
            if variant == "powered":
                overrides = {**overrides, **self.powered[phase]}
            local = {}
            for key, entry in overrides.items():
                stats = dict(delta_star_m=None, theta_m=None, shape_factor=None, Re_theta=None, cf=None)
                if isinstance(entry, ProfileStation):
                    condition_hash = operating_point_digest(point, inventory.baseline.S_ref_m2)
                    if entry.operating_point_sha256 != condition_hash:
                        raise ValueError(f"{phase}.{key} profile has a different operating point")
                    station, stats = entry.resolve()
                    speed, model = entry.Ue_m_s, "supplied_profile"
                    region, gradient, applicability = "surface", entry.dp_ds_Pa_m, entry.applicability
                else:
                    station = entry.station(flow)
                    speed, model = flow["speed"]*entry.speed_ratio, "prescribed"
                    region, gradient, applicability = entry.region, None, None
                    if plate := station.plate_result():
                        stats.update(delta_star_m=plate.delta_star_m, theta_m=plate.theta_m,
                                     shape_factor=plate.delta_star_m/plate.theta_m,
                                     Re_theta=station.flat_plate.rho_kg_m3*speed*plate.theta_m/station.flat_plate.mu_Pa_s,
                                     cf=plate.cf)
                local[key] = station
                resolved = station.resolved()
                diagnostics.append(dict(variant=variant, phase=phase, station=key, surface=entry.surface,
                                        region=region, model=model, source=entry.source,
                                        Ue_m_s=speed, speed_ratio=speed/flow["speed"],
                                        q_edge_Pa=station.q_edge_Pa, q_edge_over_q_inf=station.q_edge_Pa/flow["q"],
                                        projection=station.drag_projection, thickness_m=resolved.thickness_m,
                                        thickness_definition=resolved.thickness_definition,
                                        dp_ds_Pa_m=gradient, applicability=applicability, **stats))
            # The inventory validator checks all remaining station assignments against each case.
            data["phase_stations"][phase] = {key: station.model_dump() for key, station in local.items()}
        return Inventory.model_validate(data), diagnostics


def load_flow_study(path):
    return FlowStudy.model_validate(load_data(path))
