"""Declared flight conditions. Only the resolved SI flow state enters the drag methods."""
from typing import Annotated

from pydantic import Field

from .records import Nonnegative, Positive, Record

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


class OperatingPoint(Point):
    """Symmetric, prescribed aircraft state for matched comparisons. No trim or power solver.

    A null field is undeclared. It is reported and never assumed. Zero airspeed is a ground state.
    """
    ktas: Nonnegative
    mass_kg: Positive | None = None
    lift_over_weight: Positive | None = None
    reference_length_m: Positive | None = None
    elevator_deg: Annotated[float, Field(ge=-90, le=90)] | None = None
    trim_reference: str | None = None
    power_per_prop_W: Nonnegative | None = None
    prop_rpm: Nonnegative | None = None
    cooling_schedule: str | None = None

    def undeclared(self):
        return [name for name in type(self).model_fields if getattr(self, name) is None]

    def differences(self, other):
        """Describe each physical field that differs, including declared against undeclared.

        The source note is not compared. Two references to one condition still match.
        """
        def show(value):
            return "undeclared" if value is None else f"{value}"
        return [f"{name} ({show(a)} / {show(b)})" for name in type(self).model_fields
                if name != "source" and (a := getattr(self, name)) != (b := getattr(other, name))]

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
        return dict(**self.model_dump(), **self.derived(area_m2))
