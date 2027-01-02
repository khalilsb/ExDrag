"""Case definition. Reject extra keys, implicit unit conversions and duplicate effects."""
from math import isclose
from typing import Annotated, Literal, Union

from pydantic import Field, model_serializer, model_validator

from .boundary_layer import flat_plate
from .conditions import OperatingPoint
from .records import Direction, Fraction, Key, Nonnegative, Positive, Record


class Baseline(Record):
    id: Key
    S_ref_m2: Positive
    transition: Literal["fully_turbulent", "specified", "unknown"]
    embedded_effects: list[Key] = Field(default_factory=list)


class PlateInput(Record):
    x_m: Positive
    Ue_m_s: Positive
    rho_kg_m3: Positive
    mu_Pa_s: Positive


class WallInput(Record):
    """Supplied smooth-wall state on the station's edge-pressure basis."""
    Ue_m_s: Positive
    rho_kg_m3: Positive
    mu_Pa_s: Positive
    tau_wall_Pa: Positive
    source: str


class Station(Record):
    q_edge_Pa: Positive
    state: Literal["attached_turbulent", "laminar", "separated", "unknown"]
    thickness_m: Positive | None = None
    thickness_definition: str | None = None
    velocity_profile: Literal["one_seventh_power", "unspecified"] = "unspecified"
    drag_projection: Fraction = 1.0
    flat_plate: PlateInput | None = None
    smooth_wall: WallInput | None = None
    # Why a supplied flow state could not be used. Every method on the station is then unresolved.
    unresolved_reason: str | None = None

    @model_serializer(mode="wrap")
    def serialize_station(self, handler):
        data = handler(self)
        for optional in ("smooth_wall", "unresolved_reason"):
            if getattr(self, optional) is None:
                data.pop(optional, None)
        return data

    def plate_result(self):
        if self.flat_plate is None:
            return None
        if self.state not in ("attached_turbulent", "laminar"):
            raise ValueError("Flat plate requires attached turbulent or laminar state")
        regime = "laminar" if self.state == "laminar" else "turbulent"
        return flat_plate(**self.flat_plate.model_dump(), regime=regime)

    @model_validator(mode="after")
    def validate_plate(self):
        if self.unresolved_reason is not None and (self.state != "unknown" or self.thickness_m
                                                   or self.flat_plate or self.smooth_wall):
            raise ValueError("An unresolved station has state unknown and no flow inputs")
        if self.smooth_wall is not None:
            wall = self.smooth_wall
            if (self.flat_plate or self.state != "attached_turbulent"
                    or self.thickness_definition != "delta99" or self.thickness_m is None):
                raise ValueError("Smooth wall input requires an attached turbulent delta99 station")
            if not isclose(self.q_edge_Pa, 0.5*wall.rho_kg_m3*wall.Ue_m_s**2, rel_tol=1e-3):
                raise ValueError("Station dynamic pressure disagrees with supplied smooth wall state")
        if self.flat_plate is not None:
            self.plate_result()
            p = self.flat_plate
            if not isclose(self.q_edge_Pa, 0.5*p.rho_kg_m3*p.Ue_m_s**2, rel_tol=1e-3):
                raise ValueError("Station dynamic pressure disagrees with flat plate inputs")
            if self.thickness_m is not None or self.thickness_definition is not None:
                raise ValueError("Provide either a measured thickness or flat plate inputs")
        return self

    def resolved(self, power_law=False):
        result = self.plate_result()
        if result is None:
            if power_law and self.thickness_m and self.thickness_definition == "delta99":
                # Under a one-seventh-power profile, delta99 = 0.99^7 times the edge.
                return self.model_copy(update={"thickness_m": self.thickness_m / 0.99**7,
                                               "thickness_definition": "one_seventh_power_edge"})
            return self
        if result.power_law_edge_m is None or not power_law:
            return self.model_copy(update={"thickness_m": result.delta99_m,
                                           "thickness_definition": "delta99"})
        return self.model_copy(update={"thickness_m": result.power_law_edge_m,
                                       "thickness_definition": "one_seventh_power_edge",
                                       "velocity_profile": "one_seventh_power"})


class Condition(Record):
    id: Key
    q_inf_Pa: Nonnegative
    V_inf_m_s: Nonnegative | None = None
    local_flow: dict[Key, Station] = Field(default_factory=dict)

    @model_validator(mode="after")
    def consistent_speed(self):
        if self.V_inf_m_s is not None and (self.q_inf_Pa == 0) != (self.V_inf_m_s == 0):
            raise ValueError("Freestream speed and pressure must be zero together")
        return self


class Edge(Record):
    signed_height_m: float
    length_m: Positive
    edge_to_flow_deg: Annotated[float, Field(ge=0, le=180)]


class Lap(Edge):
    type: Literal["plain_lap"]
    profile: Literal["inside_intended_contour", "outside", "unknown"]


class Joint(Edge):
    type: Literal["forward_joint"]
    shape: Literal["fig10c", "fig10g", "other"]


class SheetJoint(Edge):
    """Opt-in printed coefficients. Legacy forward_joint retains the rounded text value."""
    type: Literal["sheet_joint"]
    sketch: Literal["c", "d", "e", "g"]
    matched_profile: bool


class Groove(Record):
    type: Literal["groove"]
    width_m: Positive
    depth_m: Positive
    length_m: Positive
    edge_to_flow_deg: Annotated[float, Field(ge=0, le=180)]
    blind: bool
    flush: bool
    section: Literal["rectangular", "other"]


class GrooveCurve(Groove):
    """A transverse groove at fixed e/delta, tabulated on opening area and edge q."""
    type: Literal["groove_curve"]
    width_over_delta: Positive
    depth_over_width: list[Positive] = Field(min_length=2)
    cd_edge: list[Nonnegative] = Field(min_length=2)
    matched_conditions: bool
    source: str

    @model_validator(mode="after")
    def valid_curve(self):
        xs = self.depth_over_width
        if len(xs) != len(self.cd_edge) or any(a >= b for a, b in zip(xs, xs[1:])):
            raise ValueError("Provide matching arrays with strictly increasing depth/width")
        return self


class GrooveRange(Groove):
    """Opt-in width law: Hoerner Fig. 20 over a range of e/delta. A plain groove keeps its two fixed limits."""
    type: Literal["groove_range"]


class Cavity(Record):
    """A sharp circular blind hole with vertical walls and a flat bottom, from published curves."""
    type: Literal["cavity"]
    depth_m: Positive
    diameter_m: Positive


class CircularCavity(Record):
    type: Literal["cavity_curve"]
    depth_m: Positive
    diameter_m: Positive
    diameter_over_delta: Positive
    depth_over_diameter: list[Positive] = Field(min_length=2)
    cd_edge: list[Nonnegative] = Field(min_length=2)
    matched_conditions: bool
    source: str

    @model_validator(mode="after")
    def valid_curve(self):
        xs = self.depth_over_diameter
        if len(xs) != len(self.cd_edge) or any(a >= b for a, b in zip(xs, xs[1:])):
            raise ValueError("Provide matching arrays with strictly increasing depth/diameter")
        return self


class Rivet(Record):
    type: Literal["brazier_head"]
    height_m: Positive
    frontal_area_m2: Positive


class TabulatedStep(Edge):
    """One-dimensional local curve at fixed shape, Mach, orientation and Reynolds regime."""
    type: Literal["step_curve"]
    facing: Literal["forward", "backward"]
    h_over_delta: list[Positive] = Field(min_length=2)
    cd_edge: list[Nonnegative] = Field(min_length=2)
    source: str
    matched_conditions: bool

    @model_validator(mode="after")
    def valid_curve(self):
        xs = self.h_over_delta
        if len(xs) != len(self.cd_edge) or any(a >= b for a, b in zip(xs, xs[1:])):
            raise ValueError("Curve needs equally sized arrays with strictly increasing h/delta")
        return self


class Finish(Record):
    type: Literal["finish_patch"]
    area_m2: Positive
    cf_baseline: Nonnegative
    cf_actual: Nonnegative
    source: str


class RoughFinish(Record):
    type: Literal["rough_wall"]
    area_m2: Positive
    ks_m: Nonnegative | None = None
    rms_m: Positive | None = None
    skewness: float | None = None
    baseline_ks_m: Nonnegative = 0.0
    source: str


class Trip(Record):
    """One disturbance. Its footprint runs from xc to clean transition across its span band."""
    xc: Fraction
    span: list[Fraction] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def valid_span(self):
        if self.span[0] >= self.span[1]:
            raise ValueError("Trip span must run from a lower to a higher strip-width fraction")
        return self


class Strip(Record):
    type: Literal["transition_strip"]
    area_m2: Positive
    clean_xc: Fraction
    trips: list[Trip]
    delta_cf: Nonnegative
    source: str


class WallBody(Record):
    """A compact body on a plane wall, normal to the flow, with its free-flow independent coefficient.

    A square plate's frontal area is its height squared. A supplied body gives its area, coefficient and source.
    """
    type: Literal["wall_body"]
    shape: Literal["square_plate", "supplied"]
    height_m: Positive
    frontal_area_m2: Positive | None = None
    cd_independent: Nonnegative | None = None
    source: str | None = None

    @model_validator(mode="after")
    def supplied_fields(self):
        given = (self.frontal_area_m2 is not None, self.cd_independent is not None, self.source is not None)
        if given != ((True,) * 3 if self.shape == "supplied" else (False,) * 3):
            raise ValueError("Give frontal_area_m2, cd_independent and source for shape: supplied, "
                             "and none of them for a square plate")
        return self


class Rod(Record):
    """A round rod, whip or wire standing on the surface, at an angle to the local flow (90 is upright)."""
    type: Literal["rod"]
    diameter_m: Positive
    length_m: Positive
    axis_to_flow_deg: Annotated[float, Field(gt=0, le=90)]


class Dome(Record):
    """A round dome on the surface: a spherical cap, up to a hemisphere."""
    type: Literal["dome"]
    diameter_m: Positive
    height_m: Positive


class Blister(Record):
    """A streamline fairing on the surface, with a half-elliptical cross-section."""
    type: Literal["blister"]
    length_m: Positive
    width_m: Positive
    height_m: Positive


class Strut(Record):
    """A streamline strut standing on the surface: a blade antenna, mast or probe stem."""
    type: Literal["strut"]
    chord_m: Positive
    thickness_m: Positive
    height_m: Positive
    build: Literal["fabricated", "smooth"] = "fabricated"


class SharpStrip(Record):
    """A sharp-edged strip standing on the surface, across the flow or oblique to it: a rain gutter or strip."""
    type: Literal["sharp_strip"]
    height_m: Positive
    length_m: Positive   # along the strip
    edge_to_flow_deg: Annotated[float, Field(ge=0, le=180)]
    section: Literal["plate", "square", "triangle", "vertical_front", "vertical_back"]


class VentPipe(Record):
    """An open pipe end standing off the surface with no flow through it: a vent or drain."""
    type: Literal["vent_pipe"]
    diameter_m: Positive   # width across the flow
    height_m: Positive   # from the wall to the pipe axis at the end
    section: Literal["round", "elliptical"]
    end: Literal["square", "chamfer"]
    axis_to_flow_deg: Annotated[float, Field(gt=0, le=90)]


class AxialBody(Record):
    """A slender round body along the local flow, clear of the wall: a probe head or short boom. Its stem is a strut."""
    type: Literal["axial_body"]
    diameter_m: Positive
    length_m: Positive   # overall, nose included
    nose_length_m: Positive
    base_diameter_m: Nonnegative   # blunt end; 0 when faired to a point
    clearance_m: Positive | None = None   # gap to the surface; leave out for a body ahead of the aircraft

    @model_validator(mode="after")
    def body_fits(self):
        if self.base_diameter_m > self.diameter_m or self.nose_length_m > self.length_m:
            raise ValueError("The base cannot be wider than the body, nor the nose longer than it")
        return self


class Cooling(Record):
    type: Literal["cooling_stream"]
    circuit_id: Key
    mdot_kg_s: Nonnegative
    V_exit_x_m_s: float
    exit_area_m2: Positive
    exit_normal_x: Direction
    p_exit_minus_ambient_Pa: float
    uniform_capture: bool
    source: str


class Installed(Record):
    type: Literal["installed_area"]
    delta_drag_area_m2: float
    source: str


class Unmodeled(Record):
    type: Literal["unmodeled"]
    reason: str


Geometry = Annotated[Union[Lap, Joint, SheetJoint, Groove, GrooveCurve, GrooveRange, Cavity, CircularCavity, Rivet,
                           TabulatedStep, Finish, RoughFinish, Strip, WallBody, Rod, Dome, Blister, Strut, SharpStrip,
                           VentPipe, AxialBody, Cooling, Installed, Unmodeled], Field(discriminator="type")]


class Feature(Record):
    id: Key
    zone: Key = "unassigned"
    count: Annotated[int, Field(ge=1)] = 1
    effect: Key
    owner: Key = "exdrag"   # the default holds for an add row only; every other row states its owner
    action: Literal["add", "included", "comparison", "unresolved"]
    station: Key | None = None
    geometry: Geometry
    method: Key | None = None
    covers: list[Key] = Field(default_factory=list)
    evidence: str | None = None

    @model_validator(mode="after")
    def owner_stated(self):
        if "owner" not in self.model_fields_set and self.action != "add":
            raise ValueError(f"State the owner of a row with action {self.action}")
        return self

    def qualified(self, component: str, zone: str):
        """Give each installation independent geometry and local physical keys."""
        return self.model_copy(deep=True, update={
            "id": f"{component}.{self.id}", "effect": f"{component}.{self.effect}",
            "covers": [f"{component}.{key}" for key in self.covers], "zone": zone,
        })


class Component(Record):
    id: Key
    kind: Literal["door", "window", "access_panel", "control_surface", "nacelle"]
    zone: Key
    features: list[Feature] = Field(min_length=1)

    def expanded(self):
        return [f.qualified(self.id, self.zone) for f in self.features]


class Study(Record):
    """Optional configuration and evidence references for a controlled comparison."""
    configuration: str
    geometry_revision: str
    operating_point: OperatingPoint
    flow_reference: str
    scope_reference: str
    expected_effects: list[Key] = Field(min_length=1)
    applicability: str | None = None
    purpose: str | None = None

    @model_validator(mode="after")
    def verify_scope(self):
        if len(set(self.expected_effects)) != len(self.expected_effects):
            raise ValueError("Expected effect names must be unique")
        return self


class Case(Record):
    schema_version: Literal["0.3"]
    study: Study | None = None
    baseline: Baseline
    case: Condition
    features: list[Feature] = Field(default_factory=list)
    components: list[Component] = Field(default_factory=list)
    # Read-only metadata retained for the planning kit fixture. No model overrides.
    method_cards: dict = Field(default_factory=dict)
    expected: dict = Field(default_factory=dict)

    def inventory(self):
        return [*self.features, *(f for component in self.components for f in component.expanded())]

    @model_validator(mode="after")
    def verify_case(self):
        """Report every broken case-wide rule at once, one per line."""
        found = [*self._flight_condition(), *self._ownership()]
        if found:
            raise ValueError("\n".join(found))
        return self

    def _flight_condition(self):
        """The freestream used by the methods must be the one the study declares."""
        if self.study is not None:
            flow = self.study.operating_point.flow()
            for field, key in (("q_inf_Pa", "q"), ("V_inf_m_s", "speed")):
                value = getattr(self.case, field)
                if value is not None and not isclose(value, flow[key], rel_tol=1e-4):
                    yield f"case.{field} {value:g} disagrees with study.operating_point ({flow[key]:g})"

    def _ownership(self):
        ids, effects, circuits = set(), set(), set()
        embedded = set(self.baseline.embedded_effects)
        if len(embedded) != len(self.baseline.embedded_effects):
            yield "Duplicate effect in baseline.embedded_effects"
        inventory = self.inventory()
        if not inventory:
            yield "Supply at least one feature or component"
        if len({c.id for c in self.components}) != len(self.components):
            yield "Duplicate component ID"
        for f in inventory:
            if f.id in ids:
                yield f"Duplicate feature ID {f.id}"
            ids.add(f.id)
            if f.station and f.station not in self.case.local_flow:
                yield f"{f.id} references unknown station {f.station}"
            if f.action == "comparison":
                continue
            if f.action == "add" and f.owner != "exdrag":
                yield f"{f.id} must be owned by exdrag to add"
            if f.action == "included" and (f.owner == "exdrag" or not f.evidence):
                yield f"{f.id} needs external owner and evidence"
            keys = {f.effect, *f.covers}
            if len(keys) != 1 + len(f.covers) or keys & effects:
                yield f"{f.id} duplicates an effect or coverage key"
            if f.action == "add" and keys & embedded:
                yield f"{f.id} would duplicate a baseline effect"
            effects.update(keys)
            if isinstance(f.geometry, Cooling):
                cid = f.geometry.circuit_id
                if cid in circuits or f.count != 1:
                    yield f"Use exactly one row per cooling circuit ({cid}) at {f.id}"
                circuits.add(cid)
            if isinstance(f.geometry, Strip) and f.count != 1:
                yield f"Use one transition row per physical strip ({f.id})"
