"""Finite-domain, seeded NSGA-II using the M0 evaluator."""

import csv
from dataclasses import asdict
import json
import math
from pathlib import Path
from random import Random
import sys

from common_path_benefit import read_rows
from simulation import Candidate, runtime, simulate

MASSES = (1., 1.5, 1.6875, 1.875, 2., 3., 4.)
POLICIES = {"reference": (.30, .75, .4), "early": (.20, .75, 0.),
            "late": (.15, .90, 0.), "moderate": (.20, .90, 0.)}
SEEDS = (11, 29, 47)
POPULATION, GENERATIONS = 8, 5
FIELDS = ("height_m", "saving_pct", "reserve_exposure")


def objectives(row):
    if not row["conditional_feasible"]:
        return (0., row["passed_routes"])
    return (1., row["height_m"], row["saving_pct"], -row["reserve_exposure"])


def dominates(a, b):
    a, b = objectives(a), objectives(b)
    if a[0] != b[0]:
        return a[0] > b[0]
    return all(x >= y for x, y in zip(a, b)) and a != b


def fronts(keys, cache):
    remaining = list(dict.fromkeys(keys))
    while remaining:
        layer = [k for k in remaining if not any(dominates(cache[j], cache[k]) for j in remaining)]
        yield layer
        remaining = [k for k in remaining if k not in layer]


def ranking(keys, cache):
    order = {}
    for rank, layer in enumerate(fronts(keys, cache)):
        distance = dict.fromkeys(layer, 0.)
        for col in range(1, len(objectives(cache[layer[0]]))):
            ordered = sorted(layer, key=lambda k: objectives(cache[k])[col])
            vals = [objectives(cache[k])[col] for k in ordered]
            if vals[0] == vals[-1]:
                continue
            distance[ordered[0]] = distance[ordered[-1]] = math.inf
            for i in range(1, len(ordered)-1):
                distance[ordered[i]] += (vals[i+1]-vals[i-1])/(vals[-1]-vals[0])
        order.update((k, (rank, -distance[k])) for k in layer)
    return order


def nsga(seed, domain, score, cache):
    rng = Random(seed)
    pop = rng.sample(domain, POPULATION)
    seen = set(pop)
    for key in pop:
        score(key)
    for generation in range(GENERATIONS+1):
        eligible = [k for k in sorted(seen) if cache[k]["conditional_feasible"]]
        front = next(fronts(eligible, cache), [])
        yield dict(seed=seed, generation=generation, distinct_evaluations=len(seen),
                   feasible_seen=len(eligible), front_size=len(front),
                   front_ids=";".join(f"{m:g}:{s}" for m, s in sorted(front)),
                   best_saving_pct=max((cache[k]["saving_pct"] for k in front), default=None),
                   best_height_m=max((cache[k]["height_m"] for k in front), default=None))
        if generation == GENERATIONS:
            break
        rank = ranking(pop, cache)
        children = []
        for _ in range(POPULATION):
            a, b = (min(rng.sample(pop, 2), key=rank.get) for _ in range(2))
            mass, strategy = a[0], b[1]
            if rng.random() < .35:
                mass = rng.choice(MASSES)
            if rng.random() < .35:
                strategy = rng.choice(tuple(POLICIES))
            key = mass, strategy
            children.append(key)
            seen.add(key)
            score(key)
        merged = list(dict.fromkeys(pop+children))
        rank = ranking(merged, cache)
        pop = sorted(merged, key=rank.get)[:POPULATION]


def write(path, rows, fields=None):
    with path.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def optimize(source, output, person, seeds=SEEDS):
    output.mkdir(parents=True, exist_ok=False)
    targets = {r["case_id"]: float(r["distance_m"]) for r in read_rows(source/"common-path-benefit-10pct.csv")
               if float(r["common_prefix_fraction"]) == 1}
    fraction = 1. if person == "tourist" else .99
    cache, convergence, representatives = {}, [], []
    domain = [(mass, strategy) for mass in MASSES for strategy in POLICIES]
    anchor = 1.6875 if person == "tourist" else 1.
    sweep = {(m, "reference") for m in MASSES} | {(anchor, s) for s in POLICIES}
    coarse = {(m, s) for m in (1., 2., 4.) for s in POLICIES}
    with runtime() as model:
        def evaluate(key, dt, trace_name=None):
            mass, strategy = key
            reserve, keep, trigger = POLICIES[strategy]
            choice = Candidate("waist", mass, "P2", reserve, keep, trigger, 3.)
            route_rows, traces = [], []
            for terrain in ("T0", "T4"):
                case_id = f"{person}-{terrain}-F0.2"
                kwargs = dict(level_W=23, stairs_W=23, dt_s=dt, model=model)
                fixed = simulate(choice, case_id, target_m=fraction*targets[case_id], **kwargs)
                limit = simulate(choice, case_id, mode="maximum_endurance", **kwargs)
                metrics = fixed.get("metrics", {})
                peak = max((r["power"].P_assist_W for r in fixed.get("trajectory", ())), default=0.)
                ok = (fixed.get("target_reached") and fixed.get("savings_pct") is not None
                      and fixed["safety"]["checkpoint_and_reserve"] == "pass"
                      and fixed["safety"]["joint"] != "fail" and peak <= 23+1e-8
                      and limit.get("status") == "evaluated" and limit["stop_reason"] in
                      {"battery_depleted", "fatigue_limit", "simultaneous"})
                info = dict(route=terrain, passed=bool(ok), fixed_stop=fixed["stop_reason"],
                            limit_stop=limit["stop_reason"], joint=fixed.get("safety", {}).get("joint"),
                            saving_pct=fixed.get("savings_pct"), height_m=limit.get("metrics", {}).get("ascent_m"),
                            arrival_Wh=metrics.get("remaining_Wh"), arrival_fatigue=metrics.get("fatigue"),
                            peak_assist_W=peak, certified=fixed["certified"],
                            limit_depletion_platform=(limit.get("risks", {}).get("depletion") or {}).get("reached_platform"))
                route_rows.append(info)
                if trace_name:
                    traces.extend(dict(route=terrain, time_s=r["end"].time_s, fatigue=r["end"].fatigue,
                                       battery_Wh=r["end"].battery_Wh, assist_W=r["power"].P_assist_W)
                                  for r in limit["trajectory"])
            capacity = 180*mass
            passed = sum(r["passed"] for r in route_rows)
            admissible = passed == 2
            heights = [r["height_m"] for r in route_rows if r["height_m"] is not None]
            if trace_name:
                write(output/f"trace-{trace_name}.csv", traces)
            row = dict(person=person, mass_kg=mass, strategy=strategy, dt_s=dt, reserve_trigger=reserve,
                       retained_assist=keep, fatigue_trigger=trigger, nominal_Wh=capacity,
                       modeled_usable_Wh=capacity, safety_reserve_Wh=.1*capacity,
                       passed_routes=passed, conditional_feasible=admissible,
                       certified=all(r["certified"] for r in route_rows),
                       height_m=min(heights) if len(heights) == 2 else None,
                       saving_pct=min(r["saving_pct"] for r in route_rows) if admissible else None,
                       reserve_exposure=max(1-r["arrival_Wh"]/capacity for r in route_rows) if admissible else None,
                       comprehensive_q3_risk=None,
                       sweep=key in sweep, coarse=key in coarse)
            for data in route_rows:
                row.update({f'{data["route"]}_{k}': v for k, v in data.items() if k != "route"})
            return row

        def score(key):
            if key not in cache:
                cache[key] = evaluate(key, .5)
                print(person, len(cache), key, cache[key]["passed_routes"], flush=True)
            return cache[key]

        for key in sorted(sweep | coarse):
            score(key)
        for seed in seeds:
            convergence.extend(nsga(seed, domain, score, cache))
        # Complete the finite domain for an independent check of stochastic search coverage.
        for key in domain:
            score(key)
        eligible = [k for k in domain if cache[k]["conditional_feasible"]]
        front = next(fronts(eligible, cache), [])
        if front:
            maxima = {f: max(cache[k][f] for k in front) for f in FIELDS}
            minima = {f: min(cache[k][f] for k in front) for f in FIELDS}
            def distance(k):
                return sum(((cache[k][f]-(minima[f] if f=="reserve_exposure" else maxima[f])) /
                            max(maxima[f]-minima[f], 1e-12))**2 for f in FIELDS)
            for label, key in (("light", min(front, key=lambda k: (k[0], -cache[k]["saving_pct"]))),
                               ("balanced", min(front, key=distance)),
                               ("endurance", max(front, key=lambda k: cache[k]["height_m"]))):
                fine = evaluate(key, .25, label)
                representatives.append(dict(role=label, coarse_saving_pct=cache[key]["saving_pct"],
                                            coarse_height_m=cache[key]["height_m"], **fine))
    for key in front:
        assert not any(dominates(cache[j], cache[key]) for j in eligible)
    for row in convergence:
        expected = {f"{m:g}:{s}" for m, s in front}
        observed = set(filter(None, row["front_ids"].split(";")))
        row["exact_front_recall"] = len(expected & observed)/len(expected) if expected else None
    write(output/"joint_search_results.csv", list(cache.values()))
    write(output/"pareto_front.csv", [cache[k] for k in front], list(next(iter(cache.values()))))
    write(output/"representative_designs.csv", representatives,
          ["role", "coarse_saving_pct", "coarse_height_m", *next(iter(cache.values()))])
    write(output/"optimization_convergence.csv", convergence)
    certified = [row for row in cache.values() if row["certified"] and row["conditional_feasible"]]
    (output/"joint_optimization_summary.md").write_text(
        f"# {person} joint search\n\n{len(cache)} combinations, {len(eligible)} conditionally feasible, "
        f"{len(front)} nondominated and {len(certified)} certified. "
        "Height is the smaller T0/T4 first-limit ascent. Savings is the smaller same-checkpoint percentage. "
        "Reserve exposure is the greater fraction of nominal battery used at arrival. "
        "This proxy has no incident-probability interpretation. Comprehensive Q3 risk is unavailable "
        "without synchronized joint evidence and a calibrated aggregation rule. "
        "Gait offset is zero for this control-grid experiment. "
        "The exact finite-grid pass validates the stochastic search coverage.\n", encoding="utf-8")
    (output/"configuration.json").write_text(json.dumps(dict(
        masses_kg=MASSES, p2_parameters=POLICIES, seeds=seeds, population=POPULATION,
        generations=GENERATIONS, checkpoint_fraction=fraction, shift_pp=0, grid_dt_s=.5, check_dt_s=.25,
        base_level_stairs_W=23, capacity_Wh_per_kg=180), indent=2), encoding="utf-8")


def single_control_sweep(source, output):
    """Isolate P2 parameters around the existing early-ramp policy."""
    variants = {"anchor": (.20, .75, 0.), "reserve_only": (.15, .75, 0.),
                "retention_only": (.20, .90, 0.), "fatigue_only": (.20, .75, .4)}
    targets = {r["case_id"]: float(r["distance_m"]) for r in read_rows(source/"common-path-benefit-10pct.csv")
               if float(r["common_prefix_fraction"]) == 1}
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    with runtime() as model:
        for person, mass, fraction in (("tourist", 1.6875, 1.), ("rescue", 1., .99)):
            for name, (reserve, keep, trigger) in variants.items():
                choice = Candidate("waist", mass, "P2", reserve, keep, trigger, 3.)
                for terrain in ("T0", "T4"):
                    case = f"{person}-{terrain}-F0.2"
                    kwargs = dict(level_W=23, stairs_W=23, model=model)
                    fixed = simulate(choice, case, target_m=fraction*targets[case], **kwargs)
                    limit = simulate(choice, case, mode="maximum_endurance", **kwargs)
                    passed = fixed.get("safety", {}).get("checkpoint_and_reserve") == "pass"
                    rows.append(dict(person=person, terrain=terrain, variant=name, mass_kg=mass,
                                     reserve_trigger=reserve, retained_assist=keep, fatigue_trigger=trigger,
                                     arrival_Wh=fixed.get("metrics", {}).get("remaining_Wh"),
                                     saving_pct=fixed.get("savings_pct") if passed else None,
                                     checkpoint_pass=passed, limit_stop=limit["stop_reason"],
                                     height_m=limit.get("metrics", {}).get("ascent_m"),
                                     joint=fixed.get("safety", {}).get("joint")))
    write(output/"single_control_sweep.csv", rows)


if __name__ == "__main__":
    if sys.argv[3] == "--single-control-sweep":
        single_control_sweep(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        optimize(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3],
                 tuple(map(int,sys.argv[4].split(","))) if len(sys.argv)>4 else SEEDS)
