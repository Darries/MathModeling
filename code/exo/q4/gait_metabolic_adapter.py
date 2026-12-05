"""Apply an approved Q3 collision-compensation scenario to the shared Q2 model."""

from dataclasses import replace
from math import isfinite


def with_gait_metabolic_cost(base_energy, collision_case, settings, shift_pp):
    """Append a scenario-only metabolic increment without changing device power."""
    if settings.get("approval_status") != "approved":
        raise ValueError("Confirm Q3 metabolic scenario before applying it")
    if settings.get("scope") != "assisted_uphill_ramp_sensitivity_only":
        raise ValueError("Unsupported terrain scope")
    if settings.get("power_convention") != "bilateral_cycle_average":
        raise ValueError("Unsupported assist power convention")
    if settings.get("fatigue_bookkeeping") != "add_once_after_existing_fatigue_power_correction":
        raise ValueError("Unsupported fatigue bookkeeping")
    if shift_pp not in settings["shift_scenarios_pp"]:
        raise ValueError("Scenario phase shift is outside the approved grid")
    period = settings["stride_s"]
    efficiency = settings["positive_work_efficiency"]
    if not (isfinite(period) and period > 0 and isfinite(efficiency) and 0 < efficiency <= 1):
        raise ValueError("Invalid stride period or positive-work efficiency")

    def corrected(person, segment, device, state, mode, assist):
        power = base_energy(person, segment, device, state, mode, assist)
        if (not shift_pp or mode != "walk" or device.get("mode") != "active"
                or segment.kind != "slope" or segment.slope_deg <= 0 or power.P_assist_W <= 0):
            return power
        mass = (person["body_mass_kg"] + person["carried_load_kg"]
                + device["body_mass_kg"] + device["battery_mass_kg"])
        _, aligned, shifted = collision_case(
            mass, segment.speed_m_s, settings["half_leg_angle_deg"],
            power.P_assist_W * period / 2, settings["transfer_fraction"],
            settings["pulse_width_stride"], shift_pp, settings["pulse_shape"],
        )
        extra_W = (shifted - aligned) * 2 / (period * efficiency)
        if not isfinite(extra_W) or extra_W < -1e-10:
            raise ValueError("Invalid Q3 compensation power")
        return replace(power, P_met_W=power.P_met_W + max(0., extra_W),
                       source_ids=tuple(power.source_ids) + ("Q3-ramp-collision-compensation-scenario",),
                       reasons=tuple(power.reasons) + ("Constructed gait mismatch; ramp only",))
    return corrected


def prepare_gait_scenario(prepare_simulation, case, collision_case, settings, shift_pp, **kwargs):
    """Prepare one Q2 case, sharing the same corrected callback with look-ahead."""
    prepared = prepare_simulation(case, **kwargs)
    corrected = with_gait_metabolic_cost(prepared.energy_callback, collision_case, settings, shift_pp)
    prepared.rest_callback.energy_model = corrected
    return replace(prepared, energy_callback=corrected)
