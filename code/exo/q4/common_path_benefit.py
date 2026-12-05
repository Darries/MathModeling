"""Compare metabolic energy on identical prefixes of each Q2 route."""

import csv
from dataclasses import fields
import io
from math import isclose
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from interface import evaluate_candidate
from search_candidates import COMMIT, Candidate, PEOPLE, TERRAINS, assemble


def reserve_distance(trace, floor_Wh):
    for step in trace["trajectory"]:
        start, end = step["start"], step["end"]
        if end.battery_Wh <= floor_Wh:
            used = start.battery_Wh - end.battery_Wh
            fraction = (start.battery_Wh - floor_Wh) / used if used else 0.0
            return start.distance_m + fraction * (end.distance_m - start.distance_m)
    return trace["final_state"].distance_m


def first_arrival(trace, target_m):
    """Include rests completed before arrival and exclude rests at the destination."""
    walking_J = 0.0
    for step in trace["trajectory"]:
        start, end = step["start"], step["end"]
        if end.distance_m < target_m or step["mode"] == "rest":
            if step["mode"] == "walk":
                walking_J += end.metabolic_J - start.metabolic_J
            continue
        fraction = (target_m - start.distance_m) / (end.distance_m - start.distance_m)
        assert 0 <= fraction <= 1

        def interp(field):
            a, b = getattr(start, field), getattr(end, field)
            return a + fraction * (b - a)

        total_J = interp("metabolic_J")
        return dict(time_s=interp("time_s"), ascent_m=interp("ascent_m"),
                    metabolic_J=total_J, walk_metabolic_J=walking_J + total_J - start.metabolic_J,
                    fatigue=interp("fatigue"), battery_Wh=interp("battery_Wh"))
    raise ValueError(f"Route trace does not reach {target_m} m")


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def candidate(row):
    return Candidate(**{f.name: row[f.name] if f.name in ("location", "policy")
                       else float(row[f.name]) for f in fields(Candidate)})


def compare(directory, load_case, simulate_route, reserve_pct):
    rows = read_rows(directory / "candidates.csv")
    catalog = {str(candidate(row)): candidate(row) for row in rows}
    selected = {(r["person"], r["location"]): catalog[r["candidate_id"]]
                for r in read_rows(directory / "reserve-envelope-best.csv")
                if r["reserve_unit"] == "pct" and float(r["reserve_target"]) == reserve_pct}
    output = []
    for person in PEOPLE:
        for terrain in TERRAINS:
            case_id = f"{person}-{terrain}-F0.2"
            baseline = load_case(case_id)
            baseline["config"].update(device={"mode": "none", "auxiliary_W": 0},
                                      battery_enabled=False, initial_battery_Wh=0)
            naked = simulate_route(baseline, dt_s=.5, assistance_policy=lambda *_: {"mechanical_W": 0})
            assert all(s["power"].P_electric_W == 0 and s["power"].P_assist_W == 0
                       for s in naked["trajectory"])
            traces, caps = {}, [naked["final_state"].distance_m]
            for location in ("waist", "thigh"):
                choice = selected[person, location]
                config, policy = assemble(load_case(case_id), choice, load_case)
                trace, _ = evaluate_candidate(case=config, simulate_route=simulate_route,
                                              assess=lambda r: r["summary"], assistance_policy=policy)
                floor = config["config"]["initial_battery_Wh"] * reserve_pct / 100
                traces[location] = choice, trace, floor
                caps.append(reserve_distance(trace, floor))
            shared = min(caps)
            for share in (.25, .5, .75, 1.0):
                target = shared * share
                no_device = first_arrival(naked, target)
                for location, (choice, trace, floor) in traces.items():
                    powered = first_arrival(trace, target)
                    assert isclose(powered["ascent_m"], no_device["ascent_m"], abs_tol=1e-6)
                    assert powered["battery_Wh"] >= floor - 1e-8
                    total_saving = no_device["metabolic_J"] - powered["metabolic_J"]
                    walk_saving = no_device["walk_metabolic_J"] - powered["walk_metabolic_J"]
                    output.append(dict(
                        case_id=case_id, location=location, candidate_id=str(choice),
                        reserve_scenario_pct=reserve_pct, common_prefix_fraction=share,
                        distance_m=target, ascent_m=no_device["ascent_m"],
                        **{f"no_device_{k}": v for k, v in no_device.items() if k not in ("ascent_m", "battery_Wh")},
                        **{f"active_{k}": v for k, v in powered.items() if k != "ascent_m"},
                        total_saving_J=total_saving, total_saving_pct=100 * total_saving / no_device["metabolic_J"],
                        walking_saving_J=walk_saving,
                        walking_saving_pct=100 * walk_saving / no_device["walk_metabolic_J"],
                        fatigue_reduction=no_device["fatigue"] - powered["fatigue"],
                        time_saving_s=no_device["time_s"] - powered["time_s"],
                    ))
    path = directory / f"common-path-benefit-{reserve_pct:g}pct.csv"
    with path.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=output[0])
        writer.writeheader()
        writer.writerows(output)
    return path


def main():
    directory, reserve_pct = Path(sys.argv[1]), float(sys.argv[2])
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-benefit-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import load_case, simulate_route
        print(compare(directory, load_case, simulate_route, reserve_pct))


if __name__ == "__main__":
    main()
