"""Evaluate literature-transferred Q4 stride moments outside the safety gate."""

import argparse
from collections import defaultdict
import hashlib
import json
from math import isclose
from pathlib import Path
import runpy

import numpy as np

from common_path_benefit import read_rows


ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results/exo"
SCENARIOS = RESULTS / "q4/EXO-Q4-joint-scenarios-2026-12-05"
DELIVERY = RESULTS / "EXO-T1-integrated-delivery-2026-12-04"
UPSTREAM = DELIVERY / "Q3/reproduction/upstream-joint"
SHORTLIST = DELIVERY / "Q4/01-candidate-conclusions/Q4-verified-shortlist.json"
PHASE = np.linspace(0, 1, 101)
KEYS = ("candidate_id", "strategy", "case_id")
HIP_CAP_NM = 10.0  # Sensitivity scenario from the earlier synchronized-stride replay.


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def staircase_curves(templates, riser):
    heights = sorted({row["riser_m"] for row in templates})
    lo = max(h for h in heights if h <= riser)
    hi = min(h for h in heights if h >= riser)
    groups = defaultdict(dict)
    for row in templates:
        groups[row["source_subject"], row["side"], row["joint"]][row["riser_m"]] = row
    fraction = (riser - lo) / (hi - lo) if hi > lo else 0
    for (subject, side, joint), group in groups.items():
        low, high = group[lo], group[hi]
        if low["positive_direction"] != high["positive_direction"]:
            raise ValueError("Stair moment sign convention differs between heights")
        a, b = (np.interp(PHASE, np.asarray(r["time_s"]) / r["time_s"][-1],
                          r["moment_Nm_kg"]) for r in (low, high))
        duration = (1 - fraction) * low["stride_duration_s"] + fraction * high["stride_duration_s"]
        yield (subject, side, joint, low["positive_direction"], duration,
               (1 - fraction) * a + fraction * b,
               "Grimmer2023", f'{low["template_id"]}|{high["template_id"]}',
               lo, hi, low["path_speed_m_s"], high["path_speed_m_s"])


def ramp_curves(templates):
    for row in templates:
        samples = row["source_x_sagittal_Nm_kg"]
        yield (row["subject"], row["side"], row["joint"], "published Vicon X sign",
               row["stride_mean_s"], np.interp(PHASE, np.linspace(0, 1, len(samples)), samples),
               "Reznick2021", row["source_field"], 5, 5, 1, 1)


def run(output):
    from joint_scenario_replay import write
    from simulation import runtime

    ramp_path = UPSTREAM / "ramps-5deg-templates.json"
    stair_path = UPSTREAM / "grimmer-2023-templates.json"
    api_path = UPSTREAM / "joint_model.py"
    coverage_path = SCENARIOS / "coverage.csv"
    api = runpy.run_path(str(api_path))
    candidates = load(SHORTLIST)["candidates"]
    ramp = list(ramp_curves(load(ramp_path)["templates"]))
    stairs = load(stair_path)["templates"]
    per_template, spans, summaries, ehlens = [], [], [], []
    waveform, worst_peak = None, -1.
    coverage = defaultdict(list)
    for row in read_rows(coverage_path):
        coverage[tuple(row[k] for k in KEYS)].append(row)
    ehlens_path = RESULTS / "q3/EXO-Q3-001_2026-12-04/joint-published-peak-reference.csv"
    ehlens_peaks = {row["joint"]: float(row["reference_peak_Nm_per_kg"])
                    for row in read_rows(ehlens_path) if row["reference_id"] == "Ehlen11-9deg"}
    with runtime() as model:
        threshold = model.rules["joint_peak_limit_Nm"]
        for (candidate, strategy, case), rows in coverage.items():
            labels = dict(zip(KEYS, (candidate, strategy, case)))
            config = model.route.load_case(case)["config"]
            mass = dict(body_mass_kg=config["person"]["body_mass_kg"],
                        load_kg=config["person"]["carried_load_kg"],
                        device_mass_kg=config["device"]["body_mass_kg"]
                        + candidates[candidate]["parameters"]["mass_kg"])
            for joint, peak in sorted(ehlens_peaks.items()):
                ehlens.append(dict(**labels, joint=joint, slope_deg=9, source_speed_m_s=.5,
                                   peak_Nm_per_kg=peak, scaled_directional_peak_Nm=peak*sum(mass.values()),
                                   source="Ehlen11-9deg_Table_3", cohort_mean_mass_kg=100.5,
                                   status="directional_cohort_peak_only"))
            for group in sorted({(r["terrain"], r["slope_deg"], r["riser_m"], r["tread_m"]) for r in rows}):
                terrain, slope, riser, tread = group
                geometry = dict(zip(("terrain", "slope_deg", "riser_m", "tread_m"), group))
                group_rows = [r for r in rows if tuple(r[k] for k in geometry) == group]
                status = {"ramp": "slope_transfer_no_slope_multiplier", "stairs": "riser_interpolation_tread_speed_transfer"}.get(
                    terrain, "no_quantified_template")
                key = dict(**labels, **geometry, evidence_status=status)
                for row in group_rows:
                    spans.append(dict(**key, **{k: row[k] for k in ("cycle_index", "segment_index",
                                       "start_m", "end_m", "walked_m", "powered_m")},
                                      official_evidence_status="pending"))
                if terrain == "ramp":
                    curves = ramp
                elif terrain == "stairs":
                    curves = staircase_curves(stairs, float(riser))
                else:
                    curves = ()
                results = []
                for subject, side, joint, sign, duration, curve, source, locator, lo, hi, speed_lo, speed_hi in curves:
                    demand = np.asarray(api["scale_template"](curve.tolist(), **mass,
                                        normalization="unloaded_body_mass", approval_id="Q3-approved-mass-scaling"))
                    time = (PHASE * duration).tolist()
                    metadata = dict(joint=joint, side=side, positive_direction=sign, plane="sagittal", units="N m")
                    for scenario in ("zero_torque", "ideal_hip_relief_cap_10Nm"):
                        torque = np.zeros_like(demand)
                        if scenario != "zero_torque" and joint == "hip":
                            torque = np.sign(demand)*np.clip(np.abs(demand)-threshold, 0, HIP_CAP_NM)
                        risk = api["joint_risk"](time, demand.tolist(), torque.tolist(), metadata=metadata,
                                                 assist_metadata=metadata, threshold_Nm=threshold,
                                                 max_gap_s=duration/99, source_ids=[source, locator],
                                                 data_status="assumption_estimate")
                        peak = risk["peak_human_moment_Nm"]
                        assert np.allclose(demand-torque, risk["human_Nm"])
                        sample = dict(**key, subject=subject, side=side, joint=joint, scenario=scenario,
                                      source=source, source_locator=locator, source_setting_low=lo,
                                      source_setting_high=hi, source_speed_low_m_s=speed_lo,
                                      source_speed_high_m_s=speed_hi, source_tread_m=.29 if terrain=="stairs" else "",
                                      **mass, stride_duration_s=duration, threshold_Nm=threshold,
                                      peak_Nm=peak, peak_excess_Nm=risk["peak_excess_Nm"],
                                      exceedance_fraction=risk["exceedance_fraction"], overloaded=risk["overloaded"])
                        results.append(sample)
                        if scenario == "zero_torque" and peak > worst_peak:
                            worst_peak = peak
                            waveform = [dict(**sample, phase=float(p), time_s=t, demand_Nm=float(d),
                                             assist_Nm=float(u), human_Nm=h)
                                        for p,t,d,u,h in zip(PHASE,time,demand,torque,risk["human_Nm"])]
                per_template.extend(results)
                zero = [r for r in results if r["scenario"] == "zero_torque"]
                ideal = [r for r in results if r["scenario"] != "zero_torque"]
                distance = sum(float(r["walked_m"]) for r in group_rows)
                summaries.append(dict(**key, walked_m=distance, literature_transfer_m=distance if zero else 0,
                                      no_quantified_template_m=0 if zero else distance, strict_matched_m=0,
                                      officially_verified_m=0, segment_count=len(group_rows),
                                      channel_count=len(zero), zero_peak_Nm=max((r["peak_Nm"] for r in zero), default=""),
                                      ideal_peak_Nm=max((r["peak_Nm"] for r in ideal), default=""),
                                      zero_overloads=sum(r["overloaded"] for r in zero),
                                      ideal_overloads=sum(r["overloaded"] for r in ideal)))
    assert len(spans) == sum(map(len, coverage.values()))
    assert isclose(sum(r["walked_m"] for r in summaries),
                   sum(r["literature_transfer_m"]+r["no_quantified_template_m"] for r in summaries))
    assert all(r["joint"] == "hip" or a["peak_Nm"] == r["peak_Nm"]
               for a,r in zip(per_template[::2], per_template[1::2]))
    output.mkdir(parents=True, exist_ok=False)
    for name, table in (("per-template", per_template), ("segment-coverage", spans),
                        ("coverage-summary", summaries), ("critical-waveform", waveform),
                        ("ehlen-9deg-directional-peaks", ehlens)):
        write(output / f"{name}.csv", table)
    sources = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (ramp_path, stair_path, api_path, coverage_path, SHORTLIST, ehlens_path)}
    (output / "provenance.json").write_text(json.dumps(dict(inputs_sha256=sources,
        reference_limit_Nm=threshold, phase_points=len(PHASE), hypothetical_hip_cap_Nm=HIP_CAP_NM,
        source_setting_unit_by_terrain={"ramp": "deg", "stairs": "m"}), indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
