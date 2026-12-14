"""Smooth, incompressible, zero-pressure-gradient flat-plate estimates."""
from dataclasses import dataclass
from math import isfinite, sqrt


@dataclass(frozen=True)
class BoundaryLayer:
    re_x: float
    delta99_m: float
    delta_star_m: float
    theta_m: float
    cf: float
    tau_wall_Pa: float
    u_tau_m_s: float
    power_law_edge_m: float | None


def flat_plate(x_m, Ue_m_s, rho_kg_m3, mu_Pa_s, regime):
    """x is measured from the effective origin of the specified regime."""
    if not all(isfinite(x) and x > 0 for x in (x_m, Ue_m_s, rho_kg_m3, mu_Pa_s)):
        raise ValueError("Flat plate inputs must be positive and finite")
    re_x = rho_kg_m3 * Ue_m_s * x_m / mu_Pa_s
    if regime == "laminar":
        scale = x_m / sqrt(re_x)
        delta99, delta_star, theta = 4.91*scale, 1.7208*scale, 0.664*scale
        cf, edge = 0.664 / sqrt(re_x), None
    elif regime == "turbulent":
        if not 5e5 <= re_x <= 1e7:
            raise ValueError("Turbulent one-fifth-power screen requires 5e5 <= Re_x <= 1e7")
        scale = re_x ** -0.2
        theta, cf = 0.037*x_m*scale, 0.0592*scale
        # Integrate u/U=(y/edge)^(1/7): theta=7*edge/72 and delta*=edge/8.
        edge = 72*theta/7
        delta99, delta_star = 0.99**7 * edge, edge/8
    else:
        raise ValueError("Choose laminar or turbulent")
    tau_wall = 0.5*rho_kg_m3*Ue_m_s**2*cf
    return BoundaryLayer(re_x, delta99, delta_star, theta, cf, tau_wall,
                         sqrt(tau_wall/rho_kg_m3), edge)
