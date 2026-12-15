"""ISA study inputs. Only the resolved SI flow state enters the drag methods."""
from typing import Annotated, Literal

from pydantic import Field

from .records import Nonnegative, Positive, Record


class Point(Record):
    altitude_ft: Annotated[float, Field(ge=0, le=11000/0.3048)]
    ktas: Positive
    source: str

    def flow(self):
        """ISA troposphere and Sutherland viscosity, shared with the first matrix."""
        speed = self.ktas*1852/3600
        t = 288.15 - 0.0065*self.altitude_ft*0.3048
        p = 101325*(t/288.15)**(9.80665/(0.0065*287.05287))
        rho = p/(287.05287*t)
        return dict(speed=speed, rho=rho, mu=1.458e-6*t**1.5/(t+110.4),
                    mach=speed/(1.4*287.05287*t)**0.5, q=0.5*rho*speed**2)


class OperatingPoint(Point):
    """Symmetric, prescribed state for matched comparisons. No trim or power solver."""
    version: Literal["1"]
    mass_kg: Positive
    lift_over_weight: Positive
    reference_length_m: Positive
    elevator_deg: Annotated[float, Field(ge=-90, le=90)]
    trim_reference: str
    power_per_prop_W: Nonnegative
    prop_rpm: Nonnegative
    cooling_schedule: str

    def resolved(self, area_m2: float):
        f = self.flow()
        lift = self.mass_kg * 9.80665 * self.lift_over_weight
        return dict(**self.model_dump(), speed_m_s=f["speed"], q_Pa=f["q"],
                    rho_kg_m3=f["rho"], mu_Pa_s=f["mu"], mach=f["mach"],
                    lift_N=lift, CL=lift/(f["q"]*area_m2),
                    Re_ref=f["rho"]*f["speed"]*self.reference_length_m/f["mu"])
