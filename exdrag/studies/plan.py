"""Compile reusable assemblies and deterministic drawing limits into ordinary cases."""
from math import isclose
from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..conditions import OperatingPoint
from ..io import load_data
from ..records import Fraction, Key, Positive, Record
from ..schema import Baseline, Case, Feature, Station

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")]
Limit = Literal["low", "nominal", "high"]


class FlowProxy(Record):
    """Attached turbulent station at a prescribed ratio of edge speed to TAS."""
    plate_x_m: Positive | None = None
    historical_edge_m: Positive | None = None
    speed_ratio: Positive = 1.0
    drag_projection: Fraction = 1.0

    @model_validator(mode="after")
    def one_thickness(self):
        if (self.plate_x_m is None) == (self.historical_edge_m is None):
            raise ValueError("Choose a plate origin distance or a fixed historical edge")
        return self

    def station(self, flow):
        speed = flow["speed"] * self.speed_ratio
        data = dict(state="attached_turbulent", drag_projection=self.drag_projection,
                    q_edge_Pa=0.5*flow["rho"]*speed**2)
        if self.plate_x_m is not None:
            return Station(**data, flat_plate=dict(x_m=self.plate_x_m, Ue_m_s=speed,
                                                   rho_kg_m3=flow["rho"], mu_Pa_s=flow["mu"]))
        return Station(**data, thickness_m=self.historical_edge_m,
                       thickness_definition="historical_power_law_edge")


class Assembly(Record):
    zone: Key
    instances: list[Key] = Field(min_length=1)
    features: list[Feature] = Field(min_length=1)

    def expand(self):
        for instance in self.instances:
            for feature in self.features:
                yield feature.qualified(instance, self.zone)


# Dimensions checked on an as-built article and never priced. No gap method survives a measured width: Hoerner's
# groove charts hold only at their reference size and a groove curve at one width over delta.
CHECKED = ("width_mm",)


def dimension_field(dimension):
    """Geometry field and plan-unit scale of a stated dimension: signed_height_mm gives ("signed_height_m", 1e3)."""
    quantity, unit = dimension.rsplit("_", 1)
    return quantity + "_m", 1e6 if unit == "um" else 1e3


class Tolerance(Record):
    """Absolute dimensions for one shared change, keyed by primary physical effect."""
    effects: list[Key] = Field(min_length=1)
    dimension: Literal["signed_height_mm", "height_mm", "length_mm", "ks_um", "width_mm"]
    low: float
    nominal: float
    high: float
    drawing_revision: str
    inspection_station: str

    @model_validator(mode="after")
    def ordered(self):
        if not self.low <= self.nominal <= self.high:
            raise ValueError("Require low <= nominal <= high")
        if self.dimension != "signed_height_mm":
            if self.low < 0 or (self.low == 0 and self.dimension != "ks_um"):
                raise ValueError("Only roughness may reach zero among unsigned dimensions")
        return self

    @property
    def priced(self):
        """False for a limit that is only checked as built: never applied, varied or selected."""
        return self.dimension not in CHECKED

    def apply(self, rows, level, assigned):
        field, scale = dimension_field(self.dimension)
        for effect in self.effects:
            if (effect, field) in assigned:
                raise ValueError(f"Duplicate tolerance for {effect}.{field}")
            assigned.add((effect, field))
            row = rows.get(effect)
            if not self.priced:
                # Any primary feature, priced or not. Its geometry and evidence stay as drawn.
                if row is None:
                    raise ValueError(f"Tolerance requires a primary feature for {effect}")
                actual = getattr(row.geometry, field, None)
                if actual is not None and not isclose(actual*scale, self.nominal, rel_tol=1e-12):
                    raise ValueError(f"Check dimension and nominal value for {effect}.{field}")
                continue
            if row is None or row.action != "add":
                raise ValueError(f"Tolerance requires a primary addition for {effect}")
            actual = getattr(row.geometry, field, None)
            if actual is None or not isclose(actual*scale, self.nominal, rel_tol=1e-12):
                raise ValueError(f"Check dimension and nominal value for {effect}.{field}")
            setattr(row.geometry, field, getattr(self, level)/scale)
            trace = (f"{self.drawing_revision} / {self.inspection_station} / "
                     f"{self.dimension}={getattr(self, level):g} ({level})")
            row.evidence = f"{row.evidence}. {trace}" if row.evidence else trace


class Inventory(Record):
    version: Literal["2"]
    id: Name
    configuration: str
    applicability: str
    geometry_revision: Key
    scope_reference: Key
    flow_reference: Key
    expected_effects: list[Key] = Field(min_length=1)
    baseline: Baseline
    stations: dict[Key, FlowProxy]
    points: dict[Name, OperatingPoint] = Field(min_length=1)
    assemblies: dict[Name, Assembly] = Field(min_length=1)
    tolerances: dict[Name, Tolerance] = Field(min_length=1)
    scenarios: dict[Name, dict[Name, Limit]] = Field(min_length=1)
    phase_stations: dict[Name, dict[Key, Station]] = Field(default_factory=dict)
    effect_stations: dict[Key, Key] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_plan(self):
        instances = [i for group in self.assemblies.values() for i in group.instances]
        if len(instances) != len(set(instances)):
            raise ValueError("Duplicate assembly instance")
        if len(set(self.expected_effects)) != len(self.expected_effects):
            raise ValueError("Duplicate expected effect")
        if self.scenarios.get("nominal") != {}:
            raise ValueError("Provide nominal: {} as the unchanged reference")
        for name, selections in self.scenarios.items():
            if selections.keys() - self.tolerances.keys():
                raise ValueError(f"Unknown tolerance in {name}")
            for group in selections:
                if not self.tolerances[group].priced:
                    raise ValueError(f"Scenario {name} selects {group}, a {self.tolerances[group].dimension} limit "
                                     "checked as built and never applied")
        for name, point in self.points.items():
            if point.undeclared():
                raise ValueError(f"Declare {', '.join(point.undeclared())} for operating point {name}")
        if len({frozenset(point.propellers) for point in self.points.values()}) > 1:
            raise ValueError("Name the same propellers at every operating point")
        if self.phase_stations.keys() - self.points.keys():
            raise ValueError("Station overrides reference unknown operating points")
        return self

    def build(self, phase: str, scenario: str) -> Case:
        point = self.points[phase]
        selections = self.scenarios[scenario]
        flow = point.flow()
        features = [f for group in self.assemblies.values() for f in group.expand()]
        primary = {f.effect: f for f in features if f.action != "comparison"}
        for effect, station in self.effect_stations.items():
            if effect not in primary or not primary[effect].station:
                raise ValueError(f"Cannot reassign station for {effect}")
            primary[effect].station = station
        assigned = set()
        for name, tolerance in self.tolerances.items():
            tolerance.apply(primary, selections.get(name, "nominal"), assigned)

        overrides = self.phase_stations.get(phase, {})
        local_flow = {}
        for name, proxy in self.stations.items():
            if name in overrides:
                continue
            try:
                local_flow[name] = proxy.station(flow)
            except ValueError as exc:
                reason = exc.errors()[0]["msg"].removeprefix("Value error, ") if hasattr(exc, "errors") else exc
                raise ValueError(f"Station {name} at {phase}: {reason}") from None
        local_flow.update({k: s.model_copy(deep=True) for k, s in overrides.items()})
        case = Case(
            schema_version="0.3", baseline=self.baseline.model_dump(),
            study=dict(configuration=self.configuration, applicability=self.applicability,
                       geometry_revision=f"{self.geometry_revision}.{scenario}",
                       operating_point=point.model_dump(), flow_reference=self.flow_reference,
                       scope_reference=self.scope_reference, expected_effects=self.expected_effects,
                       purpose="Compare manufacturing limits at a matched condition"),
            case=dict(id=f"{self.id}.{phase}.{scenario}", q_inf_Pa=flow["q"],
                      V_inf_m_s=flow["speed"],
                      local_flow=local_flow),
            features=[f.model_dump() for f in features],
        )
        declared = {key for f in primary.values() for key in (f.effect, *f.covers)}
        unexpected = declared - set(self.expected_effects)
        if unexpected:
            raise ValueError(f"Undeclared effects in inventory: {sorted(unexpected)}")
        embedded = {key for f in primary.values() if f.action == "included" and f.owner == "baseline"
                    for key in (f.effect, *f.covers)}
        if embedded != set(self.baseline.embedded_effects):
            raise ValueError("Baseline-owned rows must match embedded effects")
        return case


def load_inventory(path):
    return Inventory.model_validate(load_data(path))
