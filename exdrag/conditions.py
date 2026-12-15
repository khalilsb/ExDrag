"""Declared flight conditions. Only the resolved SI flow state enters the drag methods."""
from typing import Annotated

from pydantic import Field, model_validator

from .records import Key, Nonnegative, Positive, Record

GAMMA, R_AIR, G0 = 1.4, 287.05287, 9.80665


class Point(Record):
    """Pressure altitude and true airspeed in the standard troposphere, with an optional offset."""
    altitude_ft: Annotated[float, Field(ge=0, le=11000/0.3048)]
    ktas: Positive
    source: str
    isa_offset_K: Annotated[float, Field(ge=-100, le=100)] = 0.0

    def flow(self):
        """Standard pressure at altitude, offset temperature, perfect gas and Sutherland viscosity."""
        speed = self.ktas*1852/3600
        standard = 288.15 - 0.0065*self.altitude_ft*0.3048
        p = 101325*(standard/288.15)**(G0/(0.0065*R_AIR))
        t = standard + self.isa_offset_K
        rho = p/(R_AIR*t)
        return dict(speed=speed, rho=rho, mu=1.458e-6*t**1.5/(t+110.4),
                    mach=speed/(GAMMA*R_AIR*t)**0.5, q=0.5*rho*speed**2)


Angle = Annotated[float, Field(ge=-90, le=90)]


class Propeller(Record):
    """One propeller's declared state. Zero power is a declared value, not an omission."""
    power_W: Nonnegative
    rpm: Nonnegative


class OperatingPoint(Point):
    """Prescribed aircraft state for matched comparisons. No trim or power solver.

    A null field is undeclared. It is reported and never assumed. Zero airspeed is a ground state.
    Attitude, configuration, trim, power and cooling constrain matching only. They enter no method.
    """
    ktas: Nonnegative
    mass_kg: Positive | None = None
    lift_over_weight: Positive | None = None
    reference_length_m: Positive | None = None
    alpha_deg: Angle | None = None
    beta_deg: Angle | None = None
    angle_reference: str | None = None
    cg_percent_mac: Annotated[float, Field(ge=-100, le=200)] | None = None
    flap_deg: Angle | None = None
    elevator_deg: Angle | None = None
    trim_reference: str | None = None
    propellers: Annotated[dict[Key, Propeller], Field(min_length=1)] | None = None
    cooling_schedule: str | None = None

    @model_validator(mode="after")
    def referenced_angles(self):
        if (self.alpha_deg is not None or self.beta_deg is not None) and self.angle_reference is None:
            raise ValueError("Give angle_reference with alpha_deg or beta_deg")
        return self

    def undeclared(self):
        return [name for name in type(self).model_fields if getattr(self, name) is None]

    def differences(self, other):
        """Describe each physical value that differs, including declared against undeclared.

        Propellers are compared one by one, as propellers.<position>.<field>. The source note is
        not compared, so two references to one condition still match.
        """
        def show(value):
            return "undeclared" if value is None else f"{value}"
        a, b = _flat(self, exclude={"source"}), _flat(other, exclude={"source"})
        return [f"{name} ({show(a.get(name))} / {show(b.get(name))})"
                for name in dict.fromkeys([*a, *b]) if a.get(name) != b.get(name)]

    def derived(self, area_m2: float):
        """SI state and similarity parameters. Null where an input is undeclared."""
        f = self.flow()
        lift = (None if self.mass_kg is None or self.lift_over_weight is None
                else self.mass_kg * G0 * self.lift_over_weight)
        return dict(speed_m_s=f["speed"], q_Pa=f["q"], rho_kg_m3=f["rho"], mu_Pa_s=f["mu"],
                    mach=f["mach"], lift_N=lift,
                    CL=None if lift is None or f["q"] == 0 else lift/(f["q"]*area_m2),
                    Re_ref=None if self.reference_length_m is None
                    else f["rho"]*f["speed"]*self.reference_length_m/f["mu"])

    def resolved(self, area_m2: float):
        """One flat table row: declared fields, propellers by position, then the derived state."""
        return dict(**_flat(self), **self.derived(area_m2))


def _flat(point, exclude=None):
    """Fields by dotted name, with each propeller's values as propellers.<position>.<field>."""
    flat = {}
    for name, value in point.model_dump(exclude=exclude).items():
        if isinstance(value, dict):
            for position, state in value.items():
                flat.update({f"{name}.{position}.{field}": v for field, v in state.items()})
        else:
            flat[name] = value
    return flat
