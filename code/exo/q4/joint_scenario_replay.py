"""Construct synchronized stride scenarios for the walked Q4 route prefix."""

import csv
from collections import defaultdict
from dataclasses import fields, replace
import json
from math import isclose
from pathlib import Path
import sys

from common_path_benefit import read_rows
from simulation import Candidate, runtime, simulate

ARMS_M = {"ramp": (.12, .14, .16), "stairs": (.15, .20, .22),
          "level": (.12, .14, .16), "downhill": (.12, .14, .16)}
JOINTS = ("ankle", "knee", "hip")
ASSIST = {"zero": (0., 0.), "hip_aligned": (10., 0.),
          "hip_delayed": (10., .05), "hip_opposing": (-10., 0.)}
STRIDE_S = 1.
STANCE_FRACTION = .60
SOURCE = "constructed_joint_synchronization_v1"


def stance(phase):
    phase %= 1
    if phase > STANCE_FRACTION:
        return 0.
    return 1-abs(2*phase/STANCE_FRACTION-1)


def segments(trace):
    """Summarize actual route support while keeping phase positions synthetic."""
    spans = {}
    for interval in trace:
        if interval["mode"] != "walk":
            continue
        start, end = interval["start"], interval["end"]
        key = interval["cycle_index"], interval["segment_index"]
        moving = end.distance_m-start.distance_m
        sample = spans.setdefault(key, dict(start_m=start.distance_m, end_m=end.distance_m,
                                            start_time_s=start.time_s, walked_m=0., powered_m=0.,
                                            min_assist_W=float("inf"), max_assist_W=0.))
        power = interval["power"].P_assist_W
        sample["end_m"] = end.distance_m
        sample["walked_m"] += moving
        sample["powered_m"] += moving if power > 0 else 0.
        sample["min_assist_W"] = min(sample["min_assist_W"], power)
        sample["max_assist_W"] = max(sample["max_assist_W"], power)
    return spans


def build_stream(api, mass, arm, joint, side, torque, delay, threshold):
    t = [i*STRIDE_S/100 for i in range(101)]
    phase_origin = 0. if side == "left" else .5
    demand = [mass*9.81*arm*stance(s/STRIDE_S-phase_origin) for s in t]
    assist = [torque*stance(s/STRIDE_S-phase_origin-delay) if joint == "hip" else 0. for s in t]
    meta = dict(joint=joint, side=side, plane="sagittal", units="N m",
                positive_direction="constructed positive demand direction")
    risk = api["joint_risk"](t, demand, assist, metadata=meta, assist_metadata=meta,
                             threshold_Nm=threshold, max_gap_s=.011, source_ids=[SOURCE],
                             data_status="assumption_estimate")
    assert all(isclose(x-y, z, abs_tol=1e-10) for x, y, z in zip(demand, assist, risk["human_Nm"]))
    return risk, zip(t, demand, assist, risk["human_Nm"])


def write(path, rows):
    rows = iter(rows)
    first = next(rows)
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def run(source, output):
    targets = {r["case_id"]: float(r["distance_m"]) for r in read_rows(source/"common-path-benefit-10pct.csv")
               if float(r["common_prefix_fraction"]) == 1}
    shortlist = json.loads((source/"Q4-verified-shortlist.json").read_text(encoding="utf-8"))["candidates"]
    policy_cases = []
    for name, row in shortlist.items():
        p = row["parameters"]
        policy_cases.append((name, "current", row,
                             Candidate(**{f.name: p[f.name] for f in fields(Candidate)})))
    tourist = next(row for row in policy_cases if row[0] == "tourist_primary")
    policy_cases.append((tourist[0], "later_derating", tourist[2],
                         replace(tourist[3], reserve=.15, multiplier=.90)))
    coverage, peaks, time_rows, totals = [], [], [], []
    with runtime() as model:
        threshold = model.rules["joint_peak_limit_Nm"]
        for candidate_id, strategy, row, choice in policy_cases:
            for prior in row["evidence_rows"]:
                case_id = prior["case_id"]
                case = model.route.load_case(case_id)
                config = case["config"]
                p = row["parameters"]
                target = targets[case_id]*row["fine_checkpoint_fraction"]
                result = simulate(choice, case, target_m=target, level_W=p["level_W"],
                                  stairs_W=p["stairs_W"], dt_s=.5, model=model)
                person = config["person"]
                mass = (person["body_mass_kg"]+person["carried_load_kg"]+
                        config["device"]["body_mass_kg"]+choice.mass_kg)
                spans = segments(result["trajectory"])
                walked = sum(r["walked_m"] for r in spans.values())
                assert isclose(walked, result["metrics"]["distance_m"], abs_tol=1e-7)
                labels = dict(candidate_id=candidate_id, strategy=strategy, case_id=case_id)
                totals.append(dict(**labels, target_m=target, reached=result["target_reached"],
                                   constructed_covered_m=walked, uncovered_target_m=max(0., target-walked),
                                   literature_matched_m=result["risks"]["joint"]["template_matched_m"],
                                   official_evidence_m=0., official_joint_status=result["safety"]["joint"],
                                   stop_reason=result["stop_reason"]))
                for (cycle, index), span in spans.items():
                    segment = config["route"][index]
                    slope = segment.get("slope_deg")
                    kind = ("stairs" if "riser_m" in segment else "ramp" if slope > 0 else
                            "level" if slope == 0 else "downhill")
                    key = dict(**labels, cycle_index=cycle, segment_index=index, terrain=kind)
                    proxy = "terrain_lever_proxy" if kind in ("ramp", "stairs") else "ramp_arm_transfer_unvalidated"
                    coverage.append(dict(**key, **span, slope_deg=slope, riser_m=segment.get("riser_m"),
                                         tread_m=segment.get("tread_m"), construction=proxy,
                                         official_evidence_status="pending"))
                    # One local synthetic stride per span; no continuous gait or real contact times implied.
                    for hypothesis, (torque, delay) in ASSIST.items():
                        for joint, arm in zip(JOINTS, ARMS_M[kind]):
                            for side in ("left", "right"):
                                actual_hypothesis = torque if span["max_assist_W"] > 0 else 0.
                                risk, samples = build_stream(model.joint.api, mass, arm, joint, side,
                                                             actual_hypothesis, delay, threshold)
                                ids = dict(**key, hypothesis=hypothesis, joint=joint, side=side)
                                peaks.append(dict(**ids, peak_abs_Nm=risk["peak_human_moment_Nm"],
                                                  peak_excess_Nm=risk["peak_excess_Nm"],
                                                  exceedance_s_per_constructed_stride=risk["exceedance_duration_s"],
                                                  assumption=proxy, evidence_kind="constructed_proxy"))
                                time_rows.extend(dict(**ids, local_time_s=t, demand_Nm=d, assist_Nm=a,
                                                      human_net_Nm=n) for t,d,a,n in samples)
    output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("coverage", coverage), ("coverage-summary", totals), ("joint-peaks", peaks),
                       ("synchronized-strides", time_rows)):
        write(output/f"{name}.csv", rows)
    groups = defaultdict(list)
    keys = ("candidate_id", "strategy", "case_id", "hypothesis")
    for row in peaks:
        groups[tuple(row[k] for k in keys)].append(row["peak_abs_Nm"])
    write(output/"candidate-comparison.csv", (
        dict(zip(keys, key), peak_abs_Nm=max(values),
             local_streams_above_120=sum(value > threshold for value in values),
             official_joint_status="pending")
        for key, values in sorted(groups.items())))
    (output/"assumptions.json").write_text(json.dumps(dict(
        source=SOURCE, threshold_Nm=threshold, stride_s=STRIDE_S, stance_fraction=STANCE_FRACTION,
        right_phase_offset=.5, mass_scaling="entire carried mass", vertical_load_factor=1.,
        arms_m=dict((k, dict(zip(JOINTS, v))) for k,v in ARMS_M.items()), hip_assist_Nm_and_delay_cycles=ASSIST,
        phase_status="synthetic", sampling="one synthetic stride per walked Q2 route span",
        power_usage="zero versus nonzero eligibility only; never converted to torque",
        level_downhill="unvalidated transfer of ramp arm; coverage is synthetic only"), indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
