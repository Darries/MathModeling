"""Audit literature stress and synchronized-evidence status for the Q4.2 grid."""

import argparse
import json
from pathlib import Path

from common_path_benefit import read_rows
from joint_optimization import write
from simulation import Candidate, runtime, simulate


def run(grid, output):
    rows = []
    with runtime(literature_constraint=True) as model:
        for group in ("tourist", "rescue"):
            for prior in read_rows(grid / group / "joint_search_results.csv"):
                mass = float(prior["mass_kg"])
                candidate = Candidate("waist", mass, "P2", float(prior["reserve_trigger"]),
                                      float(prior["retained_assist"]), float(prior["fatigue_trigger"]), 3.)
                for terrain in ("T0", "T4"):
                    case = f"{group}-{terrain}-F0.2"
                    # Reaching a later checkpoint necessarily traverses this initial segment.
                    result = simulate(candidate, case, target_m=1., dt_s=float(prior["dt_s"]),
                                      model=model, level_W=23, stairs_W=23)
                    domains = result["risks"]["joint"]["domains"]
                    if not result["target_reached"] or len(domains) != 1:
                        raise ValueError(f"Initial-segment replay failed for {case}")
                    constraint = domains[0]["literature_constraint"]
                    safety = result["safety"]
                    peaks = constraint["peak_by_stream_Nm"] if constraint else {}
                    rows.append(dict(person=group, case_id=case, mass_kg=mass,
                                     strategy=prior["strategy"], initial_probe_m=1.,
                                     previous_conditional_feasible=prior["conditional_feasible"],
                                     literature_stress_status=safety["joint_literature_stress"],
                                     probe_joint_status=safety["joint"],
                                     peak_Nm=max(peaks.values(), default=None),
                                     critical_stream=max(peaks, key=peaks.get, default=None),
                                     threshold_Nm=model.rules["joint_peak_limit_Nm"],
                                     source_id=constraint["source_id"] if constraint else None))
    grouped = {}
    for row in rows:
        key = tuple(row[name] for name in ("person", "mass_kg", "strategy"))
        grouped.setdefault(key, []).append(row)
    candidates = []
    for (person, mass, strategy), evidence in grouped.items():
        if {row["case_id"].split("-")[1] for row in evidence} != {"T0", "T4"} or len(evidence) != 2:
            raise ValueError("Incomplete or duplicate mandatory route grid")
        previously_feasible = all(row["previous_conditional_feasible"] == "True" for row in evidence)
        stress_flag = any(row["literature_stress_status"] == "fail" for row in evidence)
        candidates.append(dict(person=person, mass_kg=mass, strategy=strategy,
                               literature_stress_flag=stress_flag, full_route_joint_status="pending",
                               retained_for_conditional_comparison=previously_feasible))
    output.mkdir(parents=True, exist_ok=False)
    write(output / "route-screen.csv", rows)
    write(output / "candidate-screen.csv", candidates)
    (output / "summary.json").write_text(json.dumps(dict(
        grid_source=str(grid.resolve()), candidate_count=len(candidates), route_count=len(rows),
        literature_stress_flags=sum(row["literature_stress_flag"] for row in candidates),
        retained_for_conditional_comparison=sum(row["retained_for_conditional_comparison"] for row in candidates),
        literature_based_rejections=0, formally_cleared_candidates=0,
        downstream_status="conditional_results_retained_formal_joint_status_pending",
        rule="Only usable, synchronized evidence for the candidate and full checkpoint prefix can affect the formal joint gate. Literature stress results are advisory.",
        field_safety_verified=False), indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.grid, args.output)
