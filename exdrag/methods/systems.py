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
    first = min([g.clean_xc] + g.trips_xc)
    area = (g.clean_xc - first) * g.area_m2
    return coefficient("transition_strip_v1", g.source,
                       "Uniform rectangular strip. Only the earliest trip changes the area.",
                       "edge/lost_laminar", s.q_edge_Pa, area, g.delta_cf, s)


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
    from ..roughness import equivalent_sand_grain, rough_wall

    require(s.state == "attached_turbulent", "Rough wall requires attached turbulent flow")
    plate = s.plate_result()
    require(plate is not None, "Rough wall currently needs an analytic smooth plate station")
    p = s.flat_plate
    try:
        ks = equivalent_sand_grain(measured_m=g.ks_m, rms_m=g.rms_m, skewness=g.skewness)
        args = (plate.cf, p.Ue_m_s, p.mu_Pa_s/p.rho_kg_m3)
        actual = rough_wall(*args, ks, plate.delta99_m)
        datum = rough_wall(*args, g.baseline_ks_m, plate.delta99_m)
    except ValueError as exc:
        from .base import Unsupported
        raise Unsupported(str(exc)) from exc
    note = (f"ks={ks:.5g} m, ks+={actual.ks_plus:.4g}, Cf actual={actual.cf:.5g}, "
            f"Cf baseline={datum.cf:.5g}. Local equilibrium rough-wall screen.")
    return coefficient("rough_wall_v1", g.source, note, "edge/wetted", s.q_edge_Pa,
                       g.area_m2, actual.cf-datum.cf, s)
