"""Re-evaluate the route and cross-route winners at a finer Q2 timestep."""

import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from common_path_benefit import candidate, first_arrival, read_rows
from interface import evaluate_candidate
from rank_common_path import write
from search_candidates import COMMIT, assemble


def main(directory):
    lookup = {str(candidate(row)): candidate(row) for row in read_rows(directory / "candidates.csv")}
    selected = {}
    for name in ("energy-rank-best-by-route.csv", "energy-rank-best-across-routes.csv"):
        for row in read_rows(directory / name):
            selected[row["case_id"], row["candidate_id"]] = row
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-energy-check-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import load_case, simulate_route
        baseline_results = {}
        output = []
        for (case_id, cid), row in selected.items():
            distance = float(row["distance_m"])
            reference_key = case_id, distance
            if reference_key not in baseline_results:
                baseline = load_case(case_id)
                baseline["config"].update(device={"mode": "none", "auxiliary_W": 0},
                                          battery_enabled=False, initial_battery_Wh=0)
                trace = simulate_route(baseline, dt_s=.25, assistance_policy=lambda *_: {"mechanical_W": 0})
                baseline_results[reference_key] = (first_arrival(trace, distance)
                                                    if trace["final_state"].distance_m >= distance else None)
            reference = baseline_results[reference_key]
            case, policy = assemble(load_case(case_id), lookup[cid], load_case)
            trace, _ = evaluate_candidate(case=case, simulate_route=simulate_route,
                                          assess=lambda t: t["summary"], dt_s=.25, assistance_policy=policy)
            finer = {**row, "fine_dt_s": .25, "fine_active_distance_margin_m": trace["final_state"].distance_m - distance}
            if trace["final_state"].distance_m < distance or reference is None:
                finer["fine_status"] = "checkpoint_not_reached_at_finer_step"
            else:
                state = first_arrival(trace, distance)
                savings = 100 * (reference["metabolic_J"] - state["metabolic_J"]) / reference["metabolic_J"]
                finer.update(fine_status=("eligible" if state["battery_Wh"] + 1e-8 >= float(row["reserve_floor_Wh"])
                                          else "below_reserve_at_finer_step"),
                             fine_battery_Wh=state["battery_Wh"], fine_saving_pct=savings,
                             saving_change_pp=savings - float(row["total_saving_pct"]))
            output.append(finer)
    write(directory / "energy-rank-fine-check.csv", output)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
