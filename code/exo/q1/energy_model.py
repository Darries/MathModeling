"""Approved steady-state terrain baseline and positive-power wearing extension.

Pure standard-library implementation. No file, network, or subprocess access.
Approval: user confirmation on 2026-12-02. Sources and limits are recorded
in BASELINE-PROPOSAL-2026-12-02.md and README.md.
"""
from dataclasses import dataclass
from math import atan, degrees, hypot, isclose, isfinite, radians, sin, tan, ulp

MODEL_VERSION = "q1-baseline-1.0.1"
WEARING_MODEL_VERSION = "q1-wearing-1.0"
REFERENCE_SINE = sin(atan(0.78))
STAIR_W = tuple(v * REFERENCE_SINE for v in (0.20, 0.25, 0.36))
STAIR_Q = (33.5 * 0.20, 32.0 * 0.25, 29.9 * 0.36)


@dataclass(frozen=True)
class PowerEstimate:
    P_met_W: float | None
    P_assist_W: float
    P_electric_W: float
    domain_status: str
    source_ids: tuple[str, ...]
    reasons: tuple[str, ...]
    model_version: str = MODEL_VERSION


def number(mapping, field, minimum=0.0, *, positive=False):
    """Read a required finite numeric field without silent defaults."""
    if field not in mapping:
        raise ValueError(f"Missing field: {field}")
    value = mapping[field]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be numeric")
    if not isfinite(value) or value < minimum or (positive and value <= minimum):
        raise ValueError(f"Invalid {field}: {value}")
    return float(value)


def stair_net_power(vertical_speed_m_s):
    """Interpolate W/kg; refuse extrapolation beyond measured speed anchors."""
    w = number({"vertical_speed_m_s": vertical_speed_m_s}, "vertical_speed_m_s")
    # Equivalent geometric expressions can differ by a few floating-point ULPs.
    if abs(w - STAIR_W[0]) <= 4 * ulp(STAIR_W[0]):
        return STAIR_Q[0]
    if abs(w - STAIR_W[-1]) <= 4 * ulp(STAIR_W[-1]):
        return STAIR_Q[-1]
    if w < STAIR_W[0] or w > STAIR_W[-1]:
        raise ValueError("Vertical speed outside stair interpolation interval")
    interval = 0 if w <= STAIR_W[1] else 1
    fraction = (w - STAIR_W[interval]) / (STAIR_W[interval + 1] - STAIR_W[interval])
    return STAIR_Q[interval] + fraction * (STAIR_Q[interval + 1] - STAIR_Q[interval])


def _baseline_energy_model(person, terrain_segment, speed, device, assist, fatigue):
    """Return human W, zero mechanical/electrical W, provenance and domain status.

    person: body_mass_kg, carried_load_kg.
    speed: value_m_s > 0, convention='path'.
    device: mode='none'. assist: mechanical_W=0.
    fatigue: feedback='none', state >= 0 (recorded, unused in steady baseline).
    terrain ramp: kind, slope_deg in [0,90), terrain_factor > 0.
    terrain stairs: kind, riser_m > 0, tread_m > 0; optional slope_deg and
    risers_per_s are consistency checks. Single-riser progression is assumed.
    Unsupported stair speeds return P_met_W=None, never a clamped estimate.
    """
    m = number(person, "body_mass_kg", positive=True)
    load = number(person, "carried_load_kg")
    v = number(speed, "value_m_s", positive=True)
    if speed.get("convention") != "path":
        raise ValueError("speed.convention must be 'path'")
    if device.get("mode") != "none":
        raise ValueError("This approved baseline requires device.mode='none'")
    if number(assist, "mechanical_W") != 0:
        raise ValueError("No-device baseline requires zero mechanical assistance")
    if fatigue.get("feedback") != "none":
        raise ValueError("Fatigue feedback has not been approved for this baseline")
    number(fatigue, "state")
    kind = terrain_segment.get("kind")
    if kind == "ramp":
        theta = number(terrain_segment, "slope_deg")
        if theta >= 90:
            raise ValueError("slope_deg must be less than 90")
        terrain = number(terrain_segment, "terrain_factor", positive=True)
        grade = 100 * tan(radians(theta))
        power = (1.5 * m + 2 * (m + load) * (load / m) ** 2
                 + terrain * (m + load) * (1.5 * v ** 2 + 0.35 * v * grade))
        reasons = []
        if not 0.7 <= v <= 1.8:
            reasons.append("speed outside the inspected 0.7-1.8 m/s comparison")
        if not 10 <= load <= 30:
            reasons.append("backpack outside the inspected 10-30 kg comparison")
        if not 3 <= grade <= 9:
            reasons.append("grade outside the inspected 3-9 percent comparison")
        if terrain != 1:
            reasons.append("surface coefficient differs from treadmill reference")
        status = "extrapolation" if reasons else "in_domain"
        reasons.append("Domain describes source comparison inputs, not individual validation")
        sources = ("S04-Pandolf1977-p578",)
    elif kind == "stairs":
        h = number(terrain_segment, "riser_m", positive=True)
        d = number(terrain_segment, "tread_m", positive=True)
        frequency = v / hypot(h, d)
        w = h * frequency
        if "slope_deg" in terrain_segment:
            theta = number(terrain_segment, "slope_deg")
            if not isclose(theta, degrees(atan(h / d)), abs_tol=1e-8, rel_tol=0):
                raise ValueError("slope_deg conflicts with riser_m/tread_m")
        if "risers_per_s" in terrain_segment:
            measured = number(terrain_segment, "risers_per_s", positive=True)
            if not isclose(measured, frequency, rel_tol=1e-8):
                raise ValueError("risers_per_s conflicts with geometry and path speed")
        sources = ("P01-problem-resting", "S05-Luciano2024-eq2.2-results3b",
                   "A-user-approval-2026-12-02")
        try:
            net_power = stair_net_power(w)
        except ValueError:
            return PowerEstimate(None, 0.0, 0.0, "unsupported", sources,
                                 ("vertical speed outside measured anchor interval",))
        power = 1.2 * m + (m + load) * net_power
        status = "assumption_based"
        reasons = ["approved total-mass scaling and vertical-speed equivalence",
                   "single-riser progression; steady state; no fatigue feedback",
                   "reference stair-machine grade 0.78; source group means"]
    else:
        raise ValueError("terrain_segment.kind must be 'ramp' or 'stairs'")
    if not isfinite(power) or power < 0:
        raise ValueError("Non-finite or negative metabolic prediction")
    return PowerEstimate(power, 0.0, 0.0, status, sources, tuple(reasons))


def energy_model(person, terrain_segment, speed, device, assist, fatigue):
    """Evaluate none, unpowered or active wearing at positive walking speed.

    The no-device input contract is unchanged. Wearing requires explicit body
    and battery masses, mass_distribution_kg (waist/thigh/shank/foot, both legs
    combined), and power_state='on'/'off'. Electronics-on requires auxiliary_W.
    Active wear requires electromechanical_efficiency and mapping_efficiency.
    Mechanical assistance is cycle-average positive output, phase matched,
    with no net dissipation, added friction or fatigue feedback. Auxiliary
    input is separate from drive-chain electromechanical efficiency.
    """
    mode = device.get("mode")
    if mode == "none":
        return _baseline_energy_model(person, terrain_segment, speed, device, assist, fatigue)
    if mode not in ("unpowered", "active"):
        raise ValueError("device.mode must be 'none', 'unpowered' or 'active'")
    mass = number(person, "body_mass_kg", positive=True)
    load = number(person, "carried_load_kg")
    device_mass = number(device, "body_mass_kg") + number(device, "battery_mass_kg")
    distribution = device.get("mass_distribution_kg")
    if not isinstance(distribution, dict):
        raise ValueError("Missing mass_distribution_kg mapping")
    segment_masses = {part: number(distribution, part)
                      for part in ("waist", "thigh", "shank", "foot")}
    if not isclose(sum(segment_masses.values()), device_mass, abs_tol=1e-9, rel_tol=1e-9):
        raise ValueError("mass_distribution_kg must sum to body plus battery mass")
    mechanical = number(assist, "mechanical_W")
    if mode == "unpowered" and mechanical != 0:
        raise ValueError("Unpowered wear requires zero mechanical assistance")
    power_state = device.get("power_state")
    if power_state not in ("on", "off"):
        raise ValueError("Explicit device.power_state 'on' or 'off' required")
    auxiliary = number(device, "auxiliary_W") if power_state == "on" else 0.0
    electric = auxiliary
    mapping = None
    if mode == "active":
        if power_state != "on":
            raise ValueError("Active assistance requires electronics on")
        efficiency = number(device, "electromechanical_efficiency", positive=True)
        if efficiency > 1:
            raise ValueError("electromechanical_efficiency must be at most one")
        mapping = number(assist, "mapping_efficiency", positive=True)
        electric += mechanical / efficiency
    if not isfinite(electric):
        raise ValueError("Non-finite battery electrical power")

    # Baseline already carries ALL device mass, including the battery.
    carried = dict(person, carried_load_kg=load + device_mass)
    baseline = _baseline_energy_model(carried, terrain_segment, speed,
                                     dict(mode="none"), dict(mechanical_W=0), fatigue)
    distal = (2.3 * segment_masses["thigh"] + 2.3 * segment_masses["shank"]
              + 11.5 * segment_masses["foot"])
    sources = tuple(dict.fromkeys(baseline.source_ids +
                                 ("S03-Mooney2014-eq4-rounded-location-factors",
                                  "A-wearing-approval-2026-12-02")))
    reasons = baseline.reasons + (
        "approved terrain carriage plus relative-waist location correction",
        "positive phase-matched assistance; neglected friction; no fatigue feedback",
        "drive-chain efficiency excludes explicitly supplied auxiliary power",)
    if baseline.P_met_W is None:
        return PowerEstimate(None, mechanical, electric, "unsupported", sources,
                             reasons, WEARING_MODEL_VERSION)
    power = baseline.P_met_W + distal
    if mode == "active":
        power -= mechanical / mapping
        reasons += ("mapping efficiency is an empirical reference, not target-device calibration",)
        if not 0.55 <= efficiency <= 0.70:
            reasons += ("drive-chain efficiency outside problem reference range",)
    if not isfinite(power) or power < 1.2 * mass:
        return PowerEstimate(None, mechanical, electric, "unsupported", sources,
                             reasons + ("metabolic mapping predicts below resting power or non-finite output",),
                             WEARING_MODEL_VERSION)
    status = "extrapolation" if baseline.domain_status == "extrapolation" else "assumption_based"
    return PowerEstimate(power, mechanical, electric, status, sources, reasons,
                         WEARING_MODEL_VERSION)
