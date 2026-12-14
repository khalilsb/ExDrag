"""ISA study inputs. Only the resolved SI flow state enters the drag methods."""
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .schema import Fraction, Nonnegative, Positive, Record, Station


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
