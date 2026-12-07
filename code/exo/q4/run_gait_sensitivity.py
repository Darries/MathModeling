"""Replay the retained Q4 shortlist with approved Q3 ramp timing penalties."""

import csv
from dataclasses import fields
from hashlib import sha256
import io
import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
import zipfile

from checkpoint_contingency import checkpoint_status
from common_path_benefit import first_arrival, read_rows
from gait_metabolic_adapter import prepare_gait_scenario
from joint_route_adapter import JOINT_COMMIT, JointRouteAdapter
from depletion_bridge import DEPLETION_COMMIT, install_upstream, load_api, resume
from q3_screen import screen_q3_candidate, screen_q3_scenario
from search_candidates import COMMIT, Candidate, assemble


def run(directory, settings, rules, load_case, simulate_route, prepare_simulation, simulate,
        output_stem="gait-metabolic-sensitivity", depletion_api=None, steps=(.5, .25),
        joint_adapter=None, fatigue_floor=None):
    shortlist = json.loads((directory / "Q4-verified-shortlist.json").read_text(encoding="utf-8"))
    assert shortlist["upstream_commit"] == COMMIT
    collision = run_path(str(Path(__file__).resolve().parents[1] / "q3/gait/collision_sensitivity.py"))["collision_case"]
    targets = {r["case_id"]: float(r["distance_m"])
               for r in read_rows(directory / "common-path-benefit-10pct.csv")
               if float(r["common_prefix_fraction"]) == 1}
    results, safety, zero_checks = [], [], 0
    continuations = []
    joint_details = []
    baselines = {}
    for candidate_id, entry in shortlist["candidates"].items():
        parameters = entry["parameters"]
        choice = Candidate(**{f.name: parameters[f.name] for f in fields(Candidate)})
        for dt in steps:
            for shift in settings["shift_scenarios_pp"]:
                by_fraction = {}
                for prior in entry["evidence_rows"]:
                    case_id = prior["case_id"]
                    case, policy = assemble(load_case(case_id), choice, load_case)
                    case["assistance_mechanical_W"].update(level=parameters["level_W"], stairs=parameters["stairs_W"])
                    p = prepare_gait_scenario(prepare_simulation, case, collision, settings, shift,
                                              dt_s=dt, assistance_policy=policy)
                    assert p.rest_callback.energy_model is p.energy_callback
                    corrected = simulate(p.config, p.energy_callback, p.assistance_callback, **p.kwargs)
                    end = corrected["final_state"]
                    reason = corrected["stop_reason"]
                    continuation = None
                    if depletion_api and reason == "battery_depleted":
                        detail = resume(depletion_api, case, corrected, p.config, dt)
                        continuations.append(dict(candidate_id=candidate_id, dt_s=dt, shift_pp=shift, **detail))
                        continuation = detail["fine"]
                    if shift == 0:
                        reference = simulate_route(case, dt_s=dt, assistance_policy=policy)
                        for field in ("stop_reason", "final_state", "trajectory"):
                            assert corrected[field] == reference[field]
                        assert p.rest_callback.decisions == reference["decision_log"]
                        zero_checks += 1
                        del reference
                    floor = p.config.initial_battery_Wh * shortlist["reserve_requirement_pct"]/100
                    key = case_id, dt
                    if key not in baselines:
                        no_device = load_case(case_id)
                        no_device["config"].update(device={"mode": "none", "auxiliary_W": 0},
                                                   battery_enabled=False, initial_battery_Wh=0)
                        baseline = simulate_route(no_device, dt_s=dt,
                                                  assistance_policy=lambda *_: {"mechanical_W": 0})
                        baselines[key] = {}
                        for fraction in sorted({1., float(entry["fine_checkpoint_fraction"])}):
                            target = targets[case_id] * fraction
                            if baseline["final_state"].distance_m >= target:
                                baselines[key][fraction] = first_arrival(baseline, target)["metabolic_J"]
                    for fraction in sorted({1., float(entry["fine_checkpoint_fraction"])}):
                        target = targets[case_id] * fraction
                        state = checkpoint_status(corrected, target, floor, p.config.fatigue_limit)
                        risks, joint_fields = {}, {}
                        if joint_adapter:
                            joint = joint_adapter.assess(
                                corrected, p.config, case, candidate_id=candidate_id, case_id=case_id,
                                shift=shift, dt=dt, checkpoint=target, state=state)
                            risks["joint"] = joint
                            joint_details.append(dict(candidate_id=candidate_id, case_id=case_id, dt_s=dt,
                                                      shift_pp=shift, checkpoint_m=target, **joint))
                            joint_fields = dict(joint_template_matched_m=joint["template_matched_m"],
                                                joint_prefix_walked_m=joint["route_prefix_walked_m"],
                                                joint_evidence_streams=len(joint["streams"]),
                                                fatigue_reserve_floor=fatigue_floor)
                        if (fatigue_floor is not None and state["status"] == "reserve_pass_fatigue_limit_not_reached"
                                and state["fatigue_margin"] < fatigue_floor):
                            state["status"] = "below_fatigue_reserve"
                        gate = screen_q3_scenario(state, risks, rules, case_id=case_id,
                                                  candidate_id=candidate_id, checkpoint_m=target)
                        by_fraction.setdefault(fraction, {})[case_id] = gate
                        bare_J = baselines[key].get(fraction)
                        assisted_J = state.get("arrival_metabolic_J")
                        saving = 100*(bare_J-assisted_J)/bare_J if bare_J and assisted_J is not None else None
                        continuation_fields = {}
                        if depletion_api:
                            continuation_fields = dict(
                                battery_floor_Wh=floor,
                                saving_status=("positive" if saving > 0 else "nonpositive")
                                if saving is not None else "unavailable",
                                continuation_status="fatigue_limit_already_reached"
                                if reason == "simultaneous" else "no_battery_first_limit",
                                reached_only_after_depletion=False)
                            if continuation:
                                worn = continuation["branches"]["powered_off_worn"]
                                absolute_end = end.distance_m + worn["end_state"]["distance_m"]
                                continuation_fields.update(
                                    continuation_status=worn["stop_reason"],
                                    continuation_end_m=absolute_end,
                                    reached_only_after_depletion=not state["reached"] and absolute_end >= target - 1e-7,
                                    continuation_extra_metabolic_J=continuation["additional_metabolic_J"])
                        results.append(dict(candidate_id=candidate_id, case_id=case_id, dt_s=dt,
                                            shift_pp=shift, checkpoint_fraction=fraction, checkpoint_m=target,
                                            route_stop_reason=corrected["stop_reason"],
                                            route_stop_distance_m=corrected["final_state"].distance_m,
                                            no_device_arrival_J=bare_J, saving_pct=saving,
                                            q4_safety_status=gate["status"], joint_status=gate["joint"],
                                            gait_report_status=gate["gait"]["status"], **state,
                                            **continuation_fields, **joint_fields))
                for fraction, cases in by_fraction.items():
                    safety.append(dict(dt_s=dt, shift_pp=shift, checkpoint_fraction=fraction,
                                       **screen_q3_candidate(cases, rules, candidate_id=candidate_id)))
    columns = list(dict.fromkeys(k for row in results for k in row))
    with (directory / f"{output_stem}.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    with (directory / f"{output_stem}.json").open("x", encoding="utf-8") as file:
        json.dump(dict(source_commit=COMMIT, settings=settings, rules=rules, zero_shift_matches=zero_checks,
                       shortlist_sha256=sha256((directory/"Q4-verified-shortlist.json").read_bytes()).hexdigest(),
                       safety=safety, rows=results, continuations=continuations,
                       joint_model_commit=JOINT_COMMIT if joint_adapter else None,
                       depletion_model_commit=DEPLETION_COMMIT if depletion_api else None,
                       joint_details=joint_details), file, indent=2, allow_nan=False)


def main():
    directory = Path(sys.argv[1])
    scripts = Path(__file__).resolve().parent
    settings = json.loads((scripts/"gait-metabolic-draft.json").read_text(encoding="utf-8"))
    rules = json.loads((scripts/"q3-screen-draft.json").read_text(encoding="utf-8"))
    fine_sweep = "--fine-sweep" in sys.argv[2:]
    half_step = "--half-step" in sys.argv[2:]
    output_stem = "gait-metabolic-fine-sweep" if fine_sweep else "gait-metabolic-sensitivity"
    if fine_sweep:
        settings = {**settings, "shift_scenarios_pp": [6, 7, 8, 9]}
    if half_step:
        output_stem = "gait-metabolic-half-step"
        settings = {**settings, "shift_scenarios_pp": [6.5, 8.5]}
    boundary_test = "--candidate-boundary" in sys.argv[2:]
    fatigue_test = "--fatigue-check" in sys.argv[2:]
    joint_test = "--joint-model-check" in sys.argv[2:]
    depletion_test = "--depletion-model-check" in sys.argv[2:]
    joint_test = joint_test or depletion_test
    candidate_test = joint_test or boundary_test or "--candidate-test" in sys.argv[2:]
    if joint_test:
        output_stem = "candidate-depletion-model-replay" if depletion_test else "candidate-joint-model-replay"
        settings = {**settings, "shift_scenarios_pp": [0, 5, 6, 6.25, 8, 8.75]}
    elif fatigue_test:
        output_stem = "candidate-fatigue-refinement"
        settings = {**settings, "shift_scenarios_pp": [0, 5, 6.25]}
    elif boundary_test:
        output_stem = "candidate-test-boundary"
        settings = {**settings, "shift_scenarios_pp": [6.25, 6.75, 8.25, 8.75]}
    elif candidate_test:
        output_stem = "candidate-test-round1"
        settings = {**settings, "shift_scenarios_pp": [0, 5, 6.5, 8.5, 10]}
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-q4-gait-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        if candidate_test:
            install_upstream(workspace)
        sys.path.insert(0, str(Path(workspace)/"code/exo/q2"))
        from route_api import load_case, prepare_simulation, simulate_route
        from simulator import simulate
        joint_adapter, fatigue_floor = None, None
        if joint_test:
            joint_path = "code/exo/q3/joint"
            joint_archive = subprocess.check_output(["git", "archive", "--format=zip", JOINT_COMMIT, joint_path])
            zipfile.ZipFile(io.BytesIO(joint_archive)).extractall(workspace)
            evidence = ()
            if "--joint-evidence" in sys.argv[2:]:
                index = sys.argv.index("--joint-evidence", 2)
                evidence = json.loads(Path(sys.argv[index+1]).read_text(encoding="utf-8"))
            joint_adapter = JointRouteAdapter(Path(workspace) / joint_path, rules["joint_peak_limit_Nm"], evidence)
            fatigue_floor = json.loads((directory / "candidate-safety-audit.json").read_text(encoding="utf-8"))["fatigue_floor"]
        run(directory, settings, rules, load_case, simulate_route, prepare_simulation, simulate,
            output_stem, depletion_api=load_api(workspace) if candidate_test else None,
            steps=(.125,) if fatigue_test else (.5, .25),
            joint_adapter=joint_adapter, fatigue_floor=fatigue_floor)


if __name__ == "__main__":
    main()
