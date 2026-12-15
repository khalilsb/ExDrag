"""Equivalent sand grain height and a local rough-wall friction screen."""
from dataclasses import dataclass
from math import exp, isfinite, log1p, sqrt

# Comparison only: never enters a priced force. Nikuradse's uniform sand is hydraulically smooth below
# ks+ = 5 (transitionally rough for 5 < ks+ < 70; Flack and Schultz 2010, J. Fluids Eng. 132, p. 041203-3,
# citing Nikuradse 1933 pipe flow). Other surfaces in the same review depart from smooth between ks+ 1.4
# (commercial steel pipe) and 15 (packed sphere bed).
CRITICAL_ONSET_KS_PLUS = 5.0


@dataclass(frozen=True)
class RoughWall:
    cf: float
    ks_plus: float
    delta_u_plus: float


def equivalent_sand_grain(*, measured_m=None, rms_m=None, skewness=None):
    """Use measured ks or the Flack–Schultz (2010) fully rough correlation."""
    if measured_m is not None:
        if rms_m is not None or skewness is not None or not isfinite(measured_m) or measured_m < 0:
            raise ValueError("Supply only a finite nonnegative measured ks")
        return measured_m
    if rms_m is None or skewness is None or not isfinite(rms_m) or rms_m <= 0:
        raise ValueError("Supply positive RMS height and elevation skewness")
    if not isfinite(skewness) or skewness <= -1:
        raise ValueError("Flack–Schultz requires skewness greater than -1")
    return 4.43*rms_m*(1 + skewness)**1.37


def rough_wall(cf_smooth, Ue_m_s, nu_m2_s, ks_m, delta99_m):
    """Solve the roughness shift at fixed outer scale relative to a smooth datum."""
    if not all(isfinite(x) and x > 0 for x in (cf_smooth, Ue_m_s, nu_m2_s, delta99_m)):
        raise ValueError("Smooth Cf, edge speed, viscosity and thickness must be positive")
    if not isfinite(ks_m) or not 0 <= ks_m/delta99_m <= 0.02:
        raise ValueError("This outer-layer screen requires 0 <= ks/delta99 <= 0.02")
    kappa = 0.4
    # Match the sand-grain asymptote using A=5 and B_s(infinity)=8.5.
    factor = exp(kappa*(5.0 - 8.5))
    smooth_ratio = sqrt(cf_smooth/2)
    if ks_m == 0:
        return RoughWall(cf_smooth, 0.0, 0.0)

    def shift(ratio):
        return log1p(factor*ks_m*Ue_m_s*ratio/nu_m2_s)/kappa

    def residual(ratio):
        return 1/ratio - 1/smooth_ratio + shift(ratio)

    lower, upper = smooth_ratio, 0.1
    if lower >= upper or residual(upper) >= 0:
        raise ValueError("Rough-wall solution exceeds the screening shear range")
    for _ in range(60):
        middle = (lower + upper)/2
        if residual(middle) > 0:
            lower = middle
        else:
            upper = middle
    ratio = (lower + upper)/2
    return RoughWall(2*ratio**2, ks_m*Ue_m_s*ratio/nu_m2_s, shift(ratio))
