"""Rank existing candidates by matched-route metabolic savings."""

from collections import defaultdict
import csv
import io
from math import isclose
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from common_path_benefit import candidate, first_arrival, read_rows
from interface import evaluate_candidate
from search_candidates import COMMIT, assemble


def breakdown(trace, route, target):
    energy = dict(level=0.0, ramp=0.0, stairs=0.0, rest=0.0)
    for step in trace["trajectory"]:
        start, end = step["start"], step["end"]
        segment = route[step["segment_index"]]
        kind = ("rest" if step["mode"] == "rest" else "stairs" if "riser_m" in segment
                else "level" if segment["slope_deg"] == 0 else "ramp")
        fraction = (target - start.distance_m) / (end.distance_m - start.distance_m) if end.distance_m >= target else 1
        energy[kind] += fraction * (end.metabolic_J - start.metabolic_J)
        if end.distance_m >= target:
            return energy
    raise ValueError("Checkpoint is beyond this trajectory")


def write(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(directory, load_case, simulate_route):
    old = read_rows(directory / "common-path-benefit-10pct.csv")
    checkpoints = defaultdict(dict)
    for row in old:
        checkpoints[row["case_id"]][float(row["common_prefix_fraction"])] = row
    pool = read_rows(directory / "candidates.csv")
    envelope = {(r["case_id"], r["candidate_id"]): float(r["ascent_m"])
                for r in read_rows(directory / "reserve-envelope.csv")
                if r["reserve_unit"] == "pct" and float(r["reserve_target"]) == 10}
    evaluations, diagnosis, points = [], [], {}
    for original in pool:
        case_id = original["case_id"]
        choice = candidate(original)
        choice_id = str(choice)
        frozen = checkpoints[case_id][1.0]
        target = float(frozen["distance_m"])
        floor = .1 * float(original["initial_battery_Wh"])
        row = dict(person=original["person"], terrain=original["terrain"], case_id=case_id,
                   location=choice.location, candidate_id=choice_id, mass_kg=choice.mass_kg,
                   policy=choice.policy, distance_m=target, reserve_floor_Wh=floor)
        evaluations.append(row)
        cap = envelope.get((case_id, choice_id))
        if cap is None or cap + 1e-6 < float(frozen["ascent_m"]):
            row["status"] = "below_required_ascent_at_reserve"
            continue
        case, policy = assemble(load_case(case_id), choice, load_case)
        trace, _ = evaluate_candidate(case=case, simulate_route=simulate_route,
                                      assess=lambda r: r["summary"], assistance_policy=policy)
        if trace["final_state"].distance_m < target:
            row["status"] = "did_not_reach"
            continue
        arrival = first_arrival(trace, target)
        if arrival["battery_Wh"] + 1e-8 < floor:
            row["status"] = "below_reserve"
            continue
        row["status"] = "eligible"
        series = []
        for fraction, ref in sorted(checkpoints[case_id].items()):
            actual = first_arrival(trace, float(ref["distance_m"]))
            assert isclose(actual["ascent_m"], float(ref["ascent_m"]), abs_tol=1e-6)
            baseline = float(ref["no_device_metabolic_J"])
            difference = baseline - actual["metabolic_J"]
            series.append({**row, "distance_m": float(ref["distance_m"]), "common_prefix_fraction": fraction,
                           "total_saving_J": difference, "total_saving_pct": 100 * difference / baseline,
                           "arrival_battery_Wh": actual["battery_Wh"],
                           "fatigue_reduction": float(ref["no_device_fatigue"]) - actual["fatigue"],
                           "time_saving_s": float(ref["no_device_time_s"]) - actual["time_s"]})
        row.update(series[-1])
        points[case_id, choice_id] = series
    eligible = [r for r in evaluations if r["status"] == "eligible"]
    by_case = defaultdict(list)
    by_person = defaultdict(list)
    for row in eligible:
        by_case[row["case_id"], row["location"]].append(row)
        by_person[row["person"], row["location"], row["candidate_id"]].append(row)
    winners = [max(group, key=lambda r: (r["total_saving_pct"], -r["mass_kg"], r["arrival_battery_Wh"]))
               for group in by_case.values()]
    robust = {}
    for (person, location, choice_id), pair in by_person.items():
        if {r["terrain"] for r in pair} != {"T0", "T4"}:
            continue
        worst = min(r["total_saving_pct"] for r in pair)
        rank = worst, -pair[0]["mass_kg"], min(r["arrival_battery_Wh"] for r in pair)
        if (person, location) not in robust or rank > robust[person, location][0]:
            robust[person, location] = (rank, [{**r, "worst_saving_pct": worst} for r in pair])
    for case_id in checkpoints:
        if "-T4-" not in case_id:
            continue
        route = load_case(case_id)["config"]["route"]
        target = float(checkpoints[case_id][1.0]["distance_m"])
        no_device = load_case(case_id)
        no_device["config"].update(device={"mode": "none", "auxiliary_W": 0},
                                   battery_enabled=False, initial_battery_Wh=0)
        bare = simulate_route(no_device, assistance_policy=lambda *_: {"mechanical_W": 0})
        base = breakdown(bare, route, target)
        for earlier in old:
            if earlier["case_id"] != case_id or float(earlier["common_prefix_fraction"]) != 1:
                continue
            original = next(r for r in pool if r["case_id"] == case_id
                            and str(candidate(r)) == earlier["candidate_id"])
            case, policy = assemble(load_case(case_id), candidate(original), load_case)
            trace, _ = evaluate_candidate(case=case, simulate_route=simulate_route,
                                          assess=lambda r: r["summary"], assistance_policy=policy)
            actual = breakdown(trace, route, target)
            assert isclose(sum(base.values()) - sum(actual.values()),
                           float(earlier["total_saving_J"]), abs_tol=1e-5)
            diagnosis.extend(dict(case_id=case_id, location=earlier["location"], segment_kind=kind,
                                  no_device_metabolic_J=base[kind], active_metabolic_J=actual[kind],
                                  extra_metabolic_J=actual[kind]-base[kind]) for kind in base)
    write(directory / "energy-rank-evaluations.csv", evaluations)
    write(directory / "energy-rank-best-by-route.csv", winners)
    write(directory / "energy-rank-best-across-routes.csv", [row for _, pair in robust.values() for row in pair])
    write(directory / "energy-rank-checkpoints.csv", [r for w in winners for r in points[w["case_id"], w["candidate_id"]]])
    write(directory / "energy-rank-T4-breakdown.csv", diagnosis)


def main():
    directory = Path(sys.argv[1])
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-benefit-rank-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import load_case, simulate_route
        run(directory, load_case, simulate_route)


if __name__ == "__main__":
    main()
