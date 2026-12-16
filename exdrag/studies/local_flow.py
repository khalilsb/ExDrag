"""Compile prescribed and supplied upstream boundary-layer states for a flow study."""
from itertools import pairwise
from typing import Annotated, Literal, Union

from pydantic import Field, model_serializer, model_validator

from ..io import load_data
from ..profiles import STABILITY_CUT, edge_shift, mesh_difference, reduce_profile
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


class Samples(Record):
    """One extracted wall-normal line, in the solver's units, from the wall outward in the wall frame."""
    mesh_id: str
    y: list[float] = Field(min_length=4)
    u: list[float] = Field(min_length=4)
    v: list[float] | None = None
    p: list[float] | None = None
    rho: list[float] | None = None
    tau_wall: float | None = None


EXTRACTION = dict(edge_method=None, edge_disagreement=None, edge_shift=None, interpolation_error=None,
                  mesh_id=None, mesh_difference=None, rejection=None)


class ExtractedStation(Record):
    """A CFD line at one surface location and operating point, reduced to a station by exdrag.profiles.

    Scales convert each solver quantity to SI: y * length, u and v * velocity, p * pressure + offset,
    rho * density, tau_wall * pressure. A rejected line gives the named fallback station, if any,
    or an unresolved station that carries the reason to every affected ledger row. Give at least
    one edge limit: max_edge_disagreement, max_edge_shift, or both.
    """
    kind: Literal["extracted"]
    state: Literal["attached_turbulent"]
    surface: str
    source: str
    operating_point_sha256: Hash
    length_scale_m: Positive
    velocity_scale_m_s: Positive
    pressure_scale_Pa: Positive | None = None
    pressure_offset_Pa: float = 0.0
    density_scale_kg_m3: Positive | None = None
    rho_kg_m3: Positive | None = None
    gamma: Annotated[float, Field(gt=1)] | None = None
    mu_Pa_s: Positive
    max_edge_disagreement: Fraction | None = None
    max_edge_shift: Fraction | None = None
    fine: Samples
    coarse: Samples | None = None
    max_mesh_difference: Fraction | None = None
    fallback: FlowProxy | None = None
    drag_projection: Fraction = 1.0
    dp_ds_Pa_m: float | None = None
    applicability: str | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.max_edge_disagreement is None and self.max_edge_shift is None:
            raise ValueError("Give max_edge_disagreement, max_edge_shift or both")
        for samples in filter(None, (self.fine, self.coarse)):
            if (samples.p is not None or samples.tau_wall is not None) and self.pressure_scale_Pa is None:
                raise ValueError("Give pressure_scale_Pa for pressure or wall shear samples")
            if (samples.rho is None) == (self.rho_kg_m3 is None):
                raise ValueError("Give density samples or a constant rho_kg_m3, not both")
            if samples.rho is not None and self.density_scale_kg_m3 is None:
                raise ValueError("Give density_scale_kg_m3 for density samples")
        if (self.coarse is None) != (self.max_mesh_difference is None):
            raise ValueError("A coarse mesh and max_mesh_difference go together")
        if self.coarse is not None and self.coarse.mesh_id == self.fine.mesh_id:
            raise ValueError("The coarse line must come from a different mesh")
        if (self.fine.tau_wall is not None or self.dp_ds_Pa_m not in (None, 0)) and not self.applicability:
            raise ValueError("Document applicability for a supplied wall shear or nonzero pressure gradient")
        return self

    def si(self, samples):
        """The line in SI: positional y and u, then keyword v, p, rho and gamma."""
        L, U = self.length_scale_m, self.velocity_scale_m_s
        P = self.pressure_scale_Pa
        return ([y*L for y in samples.y], [u*U for u in samples.u]), dict(
            v=None if samples.v is None else [v*U for v in samples.v],
            p=None if samples.p is None else [p*P + self.pressure_offset_Pa for p in samples.p],
            rho=[self.rho_kg_m3] if samples.rho is None else [r*self.density_scale_kg_m3 for r in samples.rho],
            gamma=self.gamma)

    def reduce(self, samples):
        args, kwargs = self.si(samples)
        P = self.pressure_scale_Pa
        return reduce_profile(*args, **kwargs, tau_wall=None if samples.tau_wall is None else samples.tau_wall*P)

    def shift(self, samples, line):
        """Edge stability of an accepted line: (shift, reason), see exdrag.profiles.edge_shift."""
        args, kwargs = self.si(samples)
        return edge_shift(line, *args, **kwargs)

    def resolve(self, flow, use="fine"):
        """Station, statistics, extraction diagnostics, model name and edge speed. Rejections never raise.

        use="coarse" prices the station from the coarse line. The mesh checks are the same either way,
        so a line rejected for mesh dependence is rejected on both meshes.
        """
        if use not in ("fine", "coarse") or (use == "coarse" and self.coarse is None):
            raise ValueError("Only a station with a coarse line can be priced from it")
        fine = self.reduce(self.fine)
        coarse = None if self.coarse is None else self.reduce(self.coarse)
        main, main_id = (coarse, self.coarse.mesh_id) if use == "coarse" else (fine, self.fine.mesh_id)
        notes = dict(EXTRACTION, edge_method=main.edge_method, edge_disagreement=main.edge_disagreement,
                     interpolation_error=main.interpolation_error, mesh_id=main_id)
        # A line must pass on every mesh it has. The line being priced reports its own reason plainly.
        main_samples = self.coarse if use == "coarse" else self.fine
        lines = [(main, main_samples, None)]
        if coarse is not None:
            lines.append(((fine, self.fine, f"Fine mesh {self.fine.mesh_id}: ") if use == "coarse"
                          else (coarse, self.coarse, f"Coarse mesh {self.coarse.mesh_id}: ")))
        reason = None
        for line, samples, prefix in lines:
            if line.rejection:
                reason = (prefix or "") + line.rejection
            elif (self.max_edge_disagreement is not None and line.edge_disagreement is not None
                  and line.edge_disagreement > self.max_edge_disagreement):
                reason = ((prefix or "") + f"Edge methods disagree by {line.edge_disagreement:.3g} of delta99, "
                          f"limit {self.max_edge_disagreement:g}")
            elif self.max_edge_shift is not None:
                shift, untested = self.shift(samples, line)
                if line is main:
                    notes["edge_shift"] = shift
                if untested:
                    reason = (prefix or "") + untested
                elif shift > self.max_edge_shift:
                    reason = ((prefix or "") + f"Unstable edge: delta99 changes by {shift:.3g} when the line is cut "
                              f"to {STABILITY_CUT:g} of its height, limit {self.max_edge_shift:g}")
            if reason:
                break
        if not reason and coarse is not None:
            change = mesh_difference(fine, coarse)
            worst = max(change, key=change.get)
            notes["mesh_difference"] = change[worst]
            if change[worst] > self.max_mesh_difference:
                reason = (f"Mesh dependent: {worst} changes by {change[worst]:.3g} on "
                          f"{self.coarse.mesh_id}, limit {self.max_mesh_difference:g}")
        stats = dict(delta_star_m=None, theta_m=None, shape_factor=None, Re_theta=None, cf=None)
        if reason:
            notes["rejection"] = reason
            if self.fallback is not None:
                return self.fallback.station(flow), stats, notes, "fallback_plate", flow["speed"]*self.fallback.speed_ratio
            station = Station(q_edge_Pa=flow["q"], state="unknown", drag_projection=self.drag_projection,
                              unresolved_reason=f"Extracted profile rejected. {reason}")
            return station, stats, notes, "rejected", None
        wall = None
        if main.cf is not None:
            wall = WallInput(Ue_m_s=main.Ue_m_s, rho_kg_m3=main.rho_e_kg_m3, mu_Pa_s=self.mu_Pa_s,
                             tau_wall_Pa=main.cf*main.q_e_Pa, source=self.source)
        station = Station(q_edge_Pa=main.q_e_Pa, state="attached_turbulent", thickness_m=main.delta99_m,
                          thickness_definition="delta99", drag_projection=self.drag_projection, smooth_wall=wall)
        stats.update(delta_star_m=main.delta_star_m, theta_m=main.theta_m, shape_factor=main.shape_factor,
                     Re_theta=main.rho_e_kg_m3*main.Ue_m_s*main.theta_m/self.mu_Pa_s, cf=main.cf)
        return station, stats, notes, "extracted_profile", main.Ue_m_s


Input = Annotated[Union[PrescribedStation, ProfileStation, ExtractedStation], Field(discriminator="kind")]


class FlowStudy(Record):
    version: Literal["1"]
    reference: Key
    assignments: dict[Key, Key]
    surface: dict[Name, dict[Key, Input]]
    powered: dict[Name, dict[Key, PrescribedStation]]
    max_mesh_force_change_counts: Nonnegative | None = None

    @model_serializer(mode="wrap")
    def serialize_study(self, handler):
        data = handler(self)
        if self.max_mesh_force_change_counts is None:
            data.pop("max_mesh_force_change_counts", None)
        return data

    @model_validator(mode="after")
    def consistent_meshes(self):
        if self.max_mesh_force_change_counts is not None and not any(self.coarse_stations().values()):
            raise ValueError("max_mesh_force_change_counts needs an extracted station with a coarse line")
        return self

    def coarse_stations(self):
        """Station names by phase that carry a second mesh."""
        return {phase: [key for key, entry in stations.items()
                        if isinstance(entry, ExtractedStation) and entry.coarse is not None]
                for phase, stations in self.surface.items()}

    def variants(self):
        """The flow assumptions to evaluate. The coarse mesh is a fourth only when a line supplies one."""
        return ("reference", "surface", "powered") + (("coarse",) if any(self.coarse_stations().values()) else ())

    def compile(self, inventory: Inventory, variant):
        phases = set(inventory.points)
        if self.surface.keys() != phases or self.powered.keys() != phases:
            raise ValueError("Provide surface and powered station maps for every inventory phase")
        if variant not in ("surface", "powered", "coarse"):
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
                notes = dict(EXTRACTION)
                if isinstance(entry, (ProfileStation, ExtractedStation)):
                    condition_hash = operating_point_digest(point, inventory.baseline.S_ref_m2)
                    if entry.operating_point_sha256 != condition_hash:
                        raise ValueError(f"{phase}.{key} profile has a different operating point")
                    region, gradient, applicability = "surface", entry.dp_ds_Pa_m, entry.applicability
                if isinstance(entry, ProfileStation):
                    station, stats = entry.resolve()
                    speed, model = entry.Ue_m_s, "supplied_profile"
                elif isinstance(entry, ExtractedStation):
                    station, stats, notes, model, speed = entry.resolve(
                        flow, "coarse" if variant == "coarse" and entry.coarse is not None else "fine")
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
                                        Ue_m_s=speed, speed_ratio=None if speed is None else speed/flow["speed"],
                                        q_edge_Pa=None if model == "rejected" else station.q_edge_Pa,
                                        q_edge_over_q_inf=None if model == "rejected" else station.q_edge_Pa/flow["q"],
                                        projection=station.drag_projection, thickness_m=resolved.thickness_m,
                                        thickness_definition=resolved.thickness_definition,
                                        dp_ds_Pa_m=gradient, applicability=applicability, **stats, **notes))
            # The inventory validator checks all remaining station assignments against each case.
            data["phase_stations"][phase] = {key: station.model_dump() for key, station in local.items()}
        return Inventory.model_validate(data), diagnostics


def load_flow_study(path):
    return FlowStudy.model_validate(load_data(path))
