"""Recompute audit sensitivities from frozen Q4 inputs."""

import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path
import random

from compare_joint_solvers import experiment, read
from operations import optimize


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def query_sensitivity(surface):
    rows = []
    for user, default_mass in (("tourist", 2.), ("rescue", 1.)):
        grid = [r for r in read(surface) if r["person"] == user]
        utility = {(float(r["mass_kg"]), r["strategy"]): float(r["J"]) for r in grid if r["J"]}
        masses = sorted({float(r["mass_kg"]) for r in grid})
        policies = sorted({r["strategy"] for r in grid})
        reference = (default_mass, "reference")
        starts = {
            "S1": [(default_mass, s) for s in policies],
            "S2": [(m, "reference") for m in masses],
            "S3": list(itertools.product(masses, policies)),
            "S4": [reference],
            "J1": [reference],
        }
        for order, sequence in (("published", policies), ("policy_reversed", policies[::-1])):
            for budget in (5, 10, 15, 28, None):
                for method, initial_points in starts.items():
                    for start in initial_points:
                        chosen, reason, cycles, path, _ = experiment(
                            method, start, masses, sequence, utility, budget)
                        returned = utility.get(chosen)
                        if budget is None and method in ("S4", "J1"):
                            assert returned == max(utility.values())
                        rows.append(dict(person=user, order=order, budget=budget, method=method,
                            initial_mass_kg=start[0], initial_policy=start[1],
                            is_published_start=start == reference, queries=len(path), cycles=cycles,
                            stop=reason, returned_J=returned,
                            best_visited_J=path[-1]["incumbent_utility"] if path else None))
    return rows


def dispatch_sensitivity(compatibility, deployment, config, economics):
    design = "tourist-1.6875-early"
    routes = {r["route"]: dict(valid=r["conditional"] == "True", travel_h=float(r["travel_h"]),
        electrical_Wh=float(r["electrical_Wh"]), saved_kJ=float(r["saved_kJ"]) if r["saved_kJ"] else None,
        nominal_Wh=float(r["nominal_Wh"])) for r in read(compatibility) if r["design"] == design}
    names = deployment["routes"]
    priorities = [
        ("published_lexical", sorted(names)),
        ("reverse_lexical", sorted(names, reverse=True)),
        ("short_trip_first", sorted(names, key=lambda r: (routes[r]["travel_h"], r))),
        ("long_trip_first", sorted(names, key=lambda r: (-routes[r]["travel_h"], r))),
    ]
    for seed in (11, 29, 47):
        order = sorted(names)
        random.Random(seed).shuffle(order)
        priorities.append((f"random_{seed}", order))
    rows = []
    for label, order in priorities:
        # Rename only the secondary sorting key of an arrival.
        mapped = {route: f"{idx:02}-{route}" for idx, route in enumerate(order)}
        renamed_routes = {mapped[name]: r for name, r in routes.items()}
        renamed_deployment = dict(deployment, routes=[mapped[name] for name in names])
        whole, swap = [optimize(renamed_routes, renamed_deployment, config, economics, mode,
            label, design)[0] for mode in ("whole", "swap")]
        rows.append(dict(order=label, priority="|".join(order),
            whole_services=whole["annual_services"], whole_net_CNY=whole["annual_net_CNY"],
            whole_units=whole["tourist_units"], whole_chargers=whole["chargers"],
            swap_services=swap["annual_services"], swap_net_CNY=swap["annual_net_CNY"],
            swap_units=swap["tourist_units"], swap_chargers=swap["chargers"], swap_spares=swap["spares"],
            swap_advantage_CNY=swap["annual_net_CNY"]-whole["annual_net_CNY"]))
    assert round(rows[0]["swap_advantage_CNY"], 2) == 16869.53
    return rows


def main(run, output):
    files = {name: run / path for name, path in (
        ("surface", "q43/utility_surface.csv"),
        ("compatibility", "q45/equipment_route_compatibility.csv"),
        ("deployment", "q45/deployment.json"),
        ("operations", "q46/operations.json"),
        ("economics", "q45/economics.yaml"),
    )}
    load = lambda name: json.loads(files[name].read_text(encoding="utf-8"))
    queries = query_sensitivity(files["surface"])
    dispatch = dispatch_sensitivity(files["compatibility"], load("deployment"), load("operations"),
                                    load("economics")["scenarios"]["reference"])
    output.mkdir(parents=True, exist_ok=False)
    write(output/"query_sensitivity.csv", queries)
    write(output/"dispatch_sensitivity.csv", dispatch)
    (output/"provenance.json").write_text(json.dumps({
        "inputs": {str(p.relative_to(run)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files.values()},
        "base_run": run.name, "new_M0_calls": 0, "dispatch_priority_seeds": [11, 29, 47],
    }, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.run, args.output)
