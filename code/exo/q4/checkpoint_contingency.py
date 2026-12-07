"""Separate checkpoint completion, residual reserves, and emergency continuation."""

import csv
from dataclasses import asdict, fields
import io
import json
from math import isclose
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from common_path_benefit import first_arrival, read_rows
from interface import evaluate_candidate
from search_candidates import COMMIT, Candidate, assemble
from depletion_bridge import DEPLETION_COMMIT, install_upstream, load_api, resume


def checkpoint_status(trace, target, battery_floor, fatigue_limit):
    end = trace["final_state"]
    reason = trace["stop_reason"]
    if end.distance_m < target - 1e-7:
        return dict(reached=False, outcome=f"short_{reason}", status="not_reached")
    # Snap only within arithmetic noise; do not use this to hide timestep sensitivity.
    point = first_arrival(trace, min(target, end.distance_m))
    battery_margin = point["battery_Wh"]-battery_floor
    fatigue_margin = fatigue_limit-point["fatigue"]
    simultaneous_position = isclose(end.distance_m, target, rel_tol=0., abs_tol=1e-7)
    at_limit = simultaneous_position and reason in ("fatigue_limit", "battery_depleted", "simultaneous")
    status = ("below_battery_reserve" if battery_margin < -1e-8 else
              "no_fatigue_margin" if fatigue_margin <= 1e-8 else "reserve_pass_fatigue_limit_not_reached")
    return dict(reached=True, outcome=f"at_{reason}" if at_limit else "reached_before_route_stop",
                status=status, arrival_battery_Wh=point["battery_Wh"], battery_margin_Wh=battery_margin,
                arrival_fatigue=point["fatigue"], fatigue_margin=fatigue_margin,
                arrival_time_s=point["time_s"], arrival_metabolic_J=point["metabolic_J"])


def replay(q4, q3, load_case, simulate_route, prepare_simulation, depletion_api):
    shortlist = json.loads((q4/"Q4-verified-shortlist.json").read_text(encoding="utf-8"))
    assert shortlist["upstream_commit"] == COMMIT
    targets = {row["case_id"]: float(row["distance_m"])
               for row in read_rows(q4/"common-path-benefit-10pct.csv")
               if float(row["common_prefix_fraction"]) == 1}
    detailed, rows = [], []
    for name, selection in shortlist["candidates"].items():
        p = selection["parameters"]
        candidate = Candidate(**{f.name: p[f.name] for f in fields(Candidate)})
        for prior in selection["evidence_rows"]:
            case_id = prior["case_id"]
            case, policy = assemble(load_case(case_id), candidate, load_case)
            case["assistance_mechanical_W"].update(level=p["level_W"], stairs=p["stairs_W"])
            trace, _ = evaluate_candidate(case=case, simulate_route=simulate_route,
                                          assess=lambda result: result["summary"],
                                          dt_s=.25, assistance_policy=policy)
            floor = shortlist["reserve_requirement_pct"]/100*case["config"]["initial_battery_Wh"]
            end = trace["final_state"]
            reason = trace["stop_reason"]
            emergency = None
            if reason == "battery_depleted":
                prepared = prepare_simulation(case, dt_s=.25, assistance_policy=policy)
                emergency = resume(depletion_api, case, trace, prepared.config, .25)
            for point in dict.fromkeys((targets[case_id], float(prior["distance_m"]))):
                status = checkpoint_status(trace, point, floor, case["config"]["fatigue_limit"])
                row = dict(candidate=name, case_id=case_id, checkpoint_m=point,
                           checkpoint_fraction=point/targets[case_id], battery_floor_Wh=floor,
                           first_limit=reason, first_limit_distance_m=end.distance_m,
                           depletion_relative_to_checkpoint=("none" if reason not in ("battery_depleted","simultaneous")
                                                             else "at" if abs(end.distance_m-point) <= 1e-7
                                                             else "before" if end.distance_m < point else "after"),
                           continuation_status="no_battery_first_limit", **status)
                if reason == "simultaneous":
                    row["continuation_status"] = "fatigue_limit_already_reached"
                if emergency:
                    fine = emergency["fine"]
                    worn = fine["branches"]["powered_off_worn"]
                    row.update(continuation_status=worn["stop_reason"],
                               continuation_distance_m=worn["end_state"]["distance_m"],
                               continuation_common_distance_m=fine["common_distance_m"],
                               continuation_extra_metabolic_J=fine["additional_metabolic_J"],
                               continuation_end_fatigue=worn["end_state"]["fatigue"])
                rows.append(row)
            if emergency:
                detailed.append({"candidate": name, **emergency})
    # Prior Q2 baseline is retained as a separately labeled comparison.
    baseline_path = q3/"post-depletion-comparison.json"
    with (q4/"checkpoint-contingency-restart.json").open("x", encoding="utf-8") as file:
        json.dump(dict(simulation_commit=COMMIT, rows=rows, shortlist_continuations=detailed,
                       depletion_model_commit=DEPLETION_COMMIT,
                       prior_q3_baseline=json.loads(baseline_path.read_text(encoding="utf-8")),
                       reserve_scenario_pct=shortlist["reserve_requirement_pct"],
                       added_fatigue_buffer=None), file, indent=2, allow_nan=False)
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with (q4/"checkpoint-contingency-restart.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main():
    q4, q3 = map(Path, sys.argv[1:3])
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-checkpoint-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        install_upstream(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import load_case, prepare_simulation, simulate_route
        replay(q4,q3,load_case,simulate_route,prepare_simulation,load_api(workspace))


if __name__ == "__main__":
    main()
