"""Differential surface and fixed-state stream accounting."""
from .base import Estimate, coefficient, require


def finish(g, s):
    require(s.state == "attached_turbulent", "Finish increment requires a turbulent patch")
    return coefficient("finish_delta_v1", g.source, "Input local Cf difference at fixed transition.",
                       "edge/wetted", s.q_edge_Pa, g.area_m2, g.cf_actual-g.cf_baseline, s)


def transition(g, s, baseline):
    require(baseline.transition != "unknown", "Unknown clean transition")
    require(baseline.transition != "fully_turbulent" or g.clean_xc == 0,
            "Clean transition contradicts fully turbulent baseline")
    require(s.state in {"attached_turbulent", "laminar"}, "Invalid strip flow")
    lost = lost_laminar_fraction(g.clean_xc, g.trips)
    return coefficient("transition_strip_v2", g.source,
                       f"Lost laminar fraction {lost:.6g}. Union of trip footprints on a uniform "
                       "rectangular strip, each from its trip to clean transition across its span band.",
                       "edge/lost_laminar", s.q_edge_Pa, lost * g.area_m2, g.delta_cf, s)


def lost_laminar_fraction(clean_xc, trips):
    """Area of the union of trip footprints, as a fraction of the strip.

    Between consecutive span breakpoints every trip either covers the whole segment or none of it,
    so the earliest covering trip sets the disturbed front exactly. Trips aft of clean transition
    cost nothing.
    """
    edges = sorted({0.0, 1.0, *(y for t in trips for y in t.span)})
    lost = 0.0
    for a, b in zip(edges, edges[1:]):
        front = min([clean_xc] + [t.xc for t in trips if t.span[0] <= a and t.span[1] >= b])
        lost += (b - a) * (clean_xc - front)
    return lost


def cooling(g, condition):
    require(g.uniform_capture, "Nonuniform capture requires a flux balance")
    require(condition.V_inf_m_s is not None, "Missing freestream speed")
    require(g.mdot_kg_s > 0 or g.p_exit_minus_ambient_Pa == 0,
            "A closed pressurized plane is outside this stream model")
    momentum = g.mdot_kg_s * (condition.V_inf_m_s - g.V_exit_x_m_s)
    pressure = g.p_exit_minus_ambient_Pa * g.exit_area_m2 * g.exit_normal_x
    return Estimate("cooling_stream_v1", g.source, momentum - pressure,
                    f"Momentum {momentum:.6g} N minus pressure thrust {pressure:.6g} N. "
                    "Excludes exterior and electrical power.", "control_volume")


def rough_finish(g, s):
    from dataclasses import replace
    from math import sqrt
    from ..roughness import CRITICAL_ONSET_KS_PLUS, equivalent_sand_grain, rough_wall

    require(s.state == "attached_turbulent", "Rough wall requires attached turbulent flow")
    plate = s.plate_result()
    wall = s.smooth_wall
    require(plate is not None or wall is not None, "Rough wall needs a smooth plate or supplied smooth wall state")
    if wall is None:
        p, cf, delta = s.flat_plate, plate.cf, plate.delta99_m
    else:
        p, cf, delta = wall, wall.tau_wall_Pa/s.q_edge_Pa, s.thickness_m
    try:
        ks = equivalent_sand_grain(measured_m=g.ks_m, rms_m=g.rms_m, skewness=g.skewness)
        args = (cf, p.Ue_m_s, p.mu_Pa_s/p.rho_kg_m3)
        actual = rough_wall(*args, ks, delta)
        datum = rough_wall(*args, g.baseline_ks_m, delta)
    except ValueError as exc:
        from .base import Unsupported
        raise Unsupported(str(exc)) from exc
    note = (f"ks={ks:.5g} m, ks+={actual.ks_plus:.4g}, Cf actual={actual.cf:.5g}, "
            f"Cf baseline={datum.cf:.5g}. Local equilibrium rough-wall screen, Colebrook-type gradual onset.")
    # Critical onset: both walls hydraulically smooth when ks+ at the smooth friction velocity is below onset.
    # Above onset no sourced transitional curve exists, so the alternative is not available.
    smooth = [k*p.Ue_m_s*sqrt(cf/2)/args[2] for k in (ks, g.baseline_ks_m)]
    critical = 0.0 if max(smooth) < CRITICAL_ONSET_KS_PLUS else None
    note += (f" Critical onset at ks+={CRITICAL_ONSET_KS_PLUS:g} (smooth-wall ks+ {smooth[0]:.4g} actual, "
             f"{smooth[1]:.4g} baseline): " + ("hydraulically smooth, zero." if critical == 0
                                                else "not available above onset."))
    if wall is not None:
        note += f" Supplied smooth wall state from {wall.source}."
    estimate = coefficient("rough_wall_v1", g.source, note, "edge/wetted", s.q_edge_Pa,
                           g.area_m2, actual.cf-datum.cf, s)
    return replace(estimate, critical_onset_force_N=critical)
