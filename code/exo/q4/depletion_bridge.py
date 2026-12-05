"""Use the Q3 restart protocol with Q4's explicitly identified powered trace."""

from dataclasses import asdict, replace
from copy import deepcopy
from pathlib import Path
from runpy import run_path
from shutil import copy2

from common_path_benefit import first_arrival

DEPLETION_COMMIT = "cb9bf6634b5a47b7a18d3f2f89ff2928c784b5ee"


def install_upstream(workspace):
    source = Path(__file__).with_name("depletion_upstream")
    for file in source.rglob("*.py"):
        target = Path(workspace) / file.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(file, target)


def load_api(workspace):
    return run_path(str(Path(workspace) / "code/exo/q3/depletion/depletion_api.py"))


def resume(api, case, powered, config, dt):
    """Carry Q4 history into the new Q3 API, then pair the worn and bare branches."""
    handoff = dict(powered, config=asdict(config), summary={"case_id": case["case_id"]},
                   q3_restart_policy="q4_custom")
    checkpoint = api["checkpoint_from_q2"](case, handoff, source_commit=DEPLETION_COMMIT,
                                           allow_q4_custom=True)
    worn = api["simulate_depletion"](case, checkpoint, dt_s=dt)
    start = powered["final_state"]
    c, energy, assist, rest, prepared = api["_off_components"](case, dt, worn["config"]["max_time_s"])
    bare = api["simulate"](
        replace(c, device={"mode": "none", "auxiliary_W": 0}), energy, assist, repeat_route=True,
        node_rest_model=rest, speed_ratio_model=prepared.motion_callback,
        extrapolation_approval=prepared.approval, initial_state=start,
        initial_context=deepcopy(checkpoint["resume_context"]),
        target_distance_m=worn["target"]["distance_m"])
    end_worn, end_bare = worn["final_state"], bare["final_state"]
    common = min(end_worn.distance_m, end_bare.distance_m)
    extra = 0.
    if common > start.distance_m:
        extra = first_arrival(worn, common)["metabolic_J"] - first_arrival(bare, common)["metabolic_J"]
    for branch in (worn, bare):
        assert all(row["power"].P_electric_W == row["power"].P_assist_W == 0.
                   for row in branch["trajectory"])
    end = asdict(end_worn)
    end.update(distance_m=end_worn.distance_m-start.distance_m, time_s=end_worn.time_s-start.time_s)
    return dict(case_id=case["case_id"], source_commit=DEPLETION_COMMIT, checkpoint=checkpoint,
                target=worn["target"], summary=worn["summary"], reached_platform=worn["target_reached"],
                fine=dict(dt_s=dt, common_distance_m=common-start.distance_m,
                          additional_metabolic_J=extra, branches={"powered_off_worn": {
                              "stop_reason": worn["stop_reason"], "end_state": end}}))
