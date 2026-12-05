"""Constructed walk-transition collision loss around a matched gait reference."""

import csv
import itertools
import json
from math import cos, isfinite, radians, sin, sqrt
from pathlib import Path
import sys


def transition_loss_J(mass_kg, speed_m_s, half_angle_deg, push_work_J):
    """Inelastic leading-leg projection, limited to the unloading branch."""
    angle = radians(2 * half_angle_deg)
    approach = speed_m_s * sin(angle)
    cancellation = sqrt(2 * push_work_J / mass_kg) * cos(angle)
    return .5 * mass_kg * max(0.0, approach - cancellation) ** 2


def pulse_overlap(width, shift_pp, shape):
    """Fraction of an equal-work pulse inside the aligned window."""
    if not isfinite(width) or not 0 < width <= .5 or not isfinite(shift_pp):
        raise ValueError("Expected a positive pre-contact width and finite shift")
    shift = shift_pp / 100 / width

    def cumulative(position):
        x = min(1., max(0., position))
        if shape == "rectangle":
            return x
        if shape == "triangle":
            return 2*x*x if x <= .5 else 1 - 2*(1-x)**2
        raise ValueError(f"Unknown pulse shape: {shape}")

    return cumulative(1-shift) - cumulative(-shift)


def collision_case(mass_kg, speed_m_s, half_angle_deg, assist_work_J, transfer_fraction,
                   width, shift_pp, shape="rectangle"):
    """Shift an equal-work pulse relative to a constructed pre-contact window."""
    values = mass_kg, speed_m_s, half_angle_deg, assist_work_J, transfer_fraction
    if (not all(map(isfinite, values)) or mass_kg <= 0 or speed_m_s < 0
            or not 0 < half_angle_deg < 45 or assist_work_J < 0 or not 0 <= transfer_fraction <= 1):
        raise ValueError("Invalid collision scenario parameters")
    overlap = pulse_overlap(width, shift_pp, shape)
    effective = assist_work_J * transfer_fraction
    aligned = transition_loss_J(mass_kg, speed_m_s, half_angle_deg, effective)
    shifted = transition_loss_J(mass_kg, speed_m_s, half_angle_deg, effective * overlap)
    return overlap, aligned, shifted


def main(directory, compare_shapes=False):
    import io
    import subprocess
    import tempfile
    import zipfile

    handoff = json.loads((directory / "handoff-replay.json").read_text(encoding="utf-8"))
    source = handoff["simulation_commit"]
    if len(source) != 40 or any(c not in "0123456789abcdef" for c in source):
        raise ValueError("Expected a pinned Q2 commit")
    archive = subprocess.check_output(["git", "archive", "--format=zip", source, "code/exo/q1", "code/exo/q2"])
    rows = []
    shapes = ("rectangle", "triangle") if compare_shapes else ("rectangle",)
    with tempfile.TemporaryDirectory(prefix="exo-gait-collision-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import simulate_route
        for saved in handoff["cases"]:
            case = saved["case"]
            trace = simulate_route(case, dt_s=saved["dt_s"])
            config = case["config"]
            mass = (config["person"]["body_mass_kg"] + config["person"]["carried_load_kg"]
                    + config["device"]["body_mass_kg"] + config["device"]["battery_mass_kg"])
            for window in saved["risks"]["gait"]["windows"]:
                contacts = sorted((event for event in window["inputs"]["events"]
                                   if event["event_type"] == "foot_contact"), key=lambda e: e["time_s"])
                start_s = contacts[0]["time_s"]
                step = trace["trajectory"][contacts[0]["interval_index"]]
                segment = config["route"][step["segment_index"]]
                stride_s = contacts[1]["time_s"] - start_s
                # Symmetric bilateral interpretation: two transitions in a same-side stride.
                assist = step["power"].P_assist_W * stride_s / 2
                metadata = dict(case_id=case["case_id"], terrain=window["terrain"],
                                terrain_slope_deg=segment.get("slope_deg"),
                                cycle_index=step["cycle_index"], segment_index=step["segment_index"],
                                q2_interval_index=contacts[0]["interval_index"], time_s=start_s,
                                speed_m_s=step["speed_m_s"], mass_kg=mass,
                                q2_assist_W=step["power"].P_assist_W, constructed_stride_s=stride_s,
                                input_domain_status=step["power"].domain_status,
                                input_source_ids=";".join(step["power"].source_ids), simulation_commit=source,
                                data_kind="constructed_mechanism_sensitivity")
                for shift in (-15, -10, -5, 0, 5, 10, 15):
                    if window["terrain"] == "stairs":
                        rows.append(dict(**metadata, shift_pp=shift, status="stairs_phase_only"))
                        continue
                    for angle, transfer, width, shape in itertools.product(
                            (10, 15, 20), (0, .05, .1, .2), (.08, .10, .12), shapes):
                        overlap, aligned, shifted = collision_case(
                            mass, step["speed_m_s"], angle, assist, transfer, width, shift, shape)
                        extra = shifted - aligned
                        assert isfinite(extra) and extra >= -1e-10
                        if shift == 0 or not transfer or not assist:
                            assert abs(extra) <= 1e-10
                        rows.append(dict(**metadata, shift_pp=shift, status="exploratory_ramp_proxy",
                                         half_leg_angle_deg=angle, transfer_fraction=transfer,
                                         pulse_width_stride=width, pulse_shape=shape, reference_onset_stride=.5-width,
                                         overlapped_work_fraction=overlap, assistance_J_per_transition=assist,
                                         aligned_collision_J=aligned, shifted_collision_J=shifted,
                                         additional_collision_J=extra,
                                         replacement_energy_equivalent_J=extra/.25,
                                         replacement_efficiency_assumed=.25))
    fields = list(dict.fromkeys(key for row in rows for key in row))
    filename = "gait-collision-pulse-comparison.csv" if compare_shapes else "gait-collision-sensitivity.csv"
    with (directory / filename).open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]), compare_shapes="--compare-shapes" in sys.argv[2:])
