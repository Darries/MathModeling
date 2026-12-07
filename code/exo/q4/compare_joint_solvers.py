"""Q4.3. Deterministic scalar comparison on a frozen M0 simulation grid."""

import csv
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from joint_optimization import write

FIELDS = ("height_m", "saving_pct", "reserve_exposure")
WEIGHTS = {"balanced": (1/3, 1/3, 1/3), "ascent": (.6, .2, .2),
           "savings": (.2, .6, .2), "battery": (.2, .2, .6)}
BUDGET = 10
MAX_CYCLES = 12


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def normalize(rows):
    feasible = {key: tuple(float(row[f]) for f in FIELDS) for key, row in rows.items()
                if row["conditional_feasible"] == "True" and row["T0_joint"] != "fail"
                and row["T4_joint"] != "fail"}
    bounds = [(min(v[i] for v in feasible.values()), max(v[i] for v in feasible.values()))
              for i in range(len(FIELDS))]
    normalized = {}
    for key, values in feasible.items():
        seq = []
        for i, ((lo, hi), x) in enumerate(zip(bounds, values)):
            seq.append(((x-lo) if i < 2 else (hi-x))/(hi-lo) if hi > lo else 0.)
        normalized[key] = tuple(seq)
    return bounds, normalized


def experiment(method, start, masses, strategies, utility, budget):
    seen, path = {}, []
    reason, cycles, incumbent = "completed", 0, None

    def best(keys):
        choices = [k for k in keys if seen.get(k) is not None]
        return min(choices, key=lambda k: (-seen[k], k)) if choices else None

    def scan(keys, stage):
        for key in keys:
            if key not in seen:
                if budget is not None and len(seen) >= budget:
                    return False
                seen[key] = utility.get(key)
                lead = best(seen)
                path.append(dict(step=len(seen), stage=stage, mass_kg=key[0], strategy=key[1],
                                 utility=seen[key], incumbent_utility=seen[lead] if lead else None))
        return True

    def block(current, battery, stage):
        m, s = current
        keys = [(x, s) for x in masses] if battery else [(m, x) for x in strategies]
        complete = scan(keys, stage)
        selected = best(keys)
        # Preserve an equal-utility incumbent during alternating updates.
        if method == "S3" and selected and seen.get(current) == seen[selected]:
            selected = current
        return selected, complete

    t = perf_counter_ns()
    if method == "J1":
        # Interleaved order covers strategies and masses under an interrupted budget.
        schedule = [(m, strategies[(i+j) % len(strategies)])
                    for j in range(len(strategies)) for i, m in enumerate(masses)]
        reason = "completed" if scan(schedule, "joint") else "budget"
        incumbent = best(seen)
    elif method == "S4":
        winners = []
        for m in masses:
            keys = [(m, s) for s in strategies]
            if not scan(keys, f"inner_{m:g}"):
                reason = "budget"
                break
            if winner := best(keys):
                winners.append(winner)
        incumbent = best(winners) if reason == "completed" else best(seen)
    else:
        current = start
        for cycle in range(1, MAX_CYCLES+1 if method == "S3" else 2):
            before = current
            cycles = cycle
            for is_battery in (method != "S2", method == "S2"):
                current, complete = block(current, is_battery, f'{cycle}:{"mass" if is_battery else "strategy"}')
                if not complete:
                    reason = "budget"
                    break
                if current is None:
                    reason = "infeasible_slice"
                    break
            if reason != "completed" or method != "S3":
                break
            if current == before:
                reason = "converged"
                break
        else:
            reason = "iteration_limit"
        incumbent = best(seen) if reason == "budget" else current
    elapsed = perf_counter_ns()-t
    return incumbent, reason, cycles, path, elapsed


def run(source, output):
    output.mkdir(parents=True, exist_ok=False)
    comparisons, initialization, costs, weight_rows, paths, surface, interaction = [], [], [], [], [], [], []
    baselines = {}
    for person in ("tourist", "rescue"):
        p = source/person/"joint_search_results.csv"
        rows = {(float(r["mass_kg"]), r["strategy"]): r for r in read(p)}
        masses, strategies = sorted({k[0] for k in rows}), sorted({k[1] for k in rows})
        assert set(rows) == set(product(masses, strategies)) and len(rows) == 28
        assert all(r["person"] == person and float(r["dt_s"]) == .5 for r in rows.values())
        bounds, normalized = normalize(rows)
        baselines[person] = dict(source=str(p), bounds=dict(zip(FIELDS, bounds)),
                                 checkpoint_fraction=1 if person == "tourist" else .99,
                                 phase_shift_pp=0, source_dt_s=.5)
        start = (2. if person == "tourist" else 1., "reference")
        for name, weights in WEIGHTS.items():
            utility = {k: sum(a*b for a,b in zip(v, weights)) for k,v in normalized.items()}
            optimum = max(utility.values())
            for method in ("S1", "S2", "S3", "S4", "J1"):
                best, reason, cycles, path, _ = experiment(method, start, masses, strategies, utility, None)
                value = utility.get(best)
                assert value is None or value <= optimum+1e-12
                if method in ("S4", "J1"):
                    assert value == optimum
                weight_rows.append(dict(person=person, preference=name, method=method,
                                        mass_kg=best[0] if best else None, strategy=best[1] if best else None,
                                        J=value, gap=optimum-value if value is not None else None,
                                        stop=reason, visited=len(path)))
            if name != "balanced":
                continue
            for k in rows:
                surface.append(dict(person=person, mass_kg=k[0], strategy=k[1], J=utility.get(k)))
            # Mixed finite difference isolates cross-dependence in fully feasible policy/mass rectangles.
            for a,b in zip(masses,masses[1:]):
                for s in strategies:
                    keys = ((a,"reference"), (b,"reference"), (a,s), (b,s))
                    if s != "reference" and all(k in utility for k in keys):
                        v = [utility[k] for k in keys]
                        interaction.append(dict(person=person, mass_low_kg=a, mass_high_kg=b, strategy=s,
                                                J_interaction=(v[3]-v[2])-(v[1]-v[0])))
            for budget in (BUDGET, None):
                regime = "equal_budget" if budget else "full_search"
                for method in ("S1", "S2", "S3", "S4", "J1"):
                    best, reason, cycles, path, elapsed = experiment(method, start, masses, strategies, utility, budget)
                    value = utility.get(best)
                    comparisons.append(dict(person=person, regime=regime, method=method,
                                            mass_kg=best[0] if best else None, strategy=best[1] if best else None,
                                            J=value, gap=optimum-value if value is not None else None,
                                            stop=reason, cycles=cycles, joint_status="pending" if best else None))
                    costs.append(dict(person=person, regime=regime, method=method, unique_grid_queries=len(path),
                                      counterfactual_M0_calls=4*len(path), actual_M0_calls=0,
                                      cached_solver_ms=elapsed/1e6, budget=budget))
                    paths.extend(dict(person=person, regime=regime, method=method, **r) for r in path)
                for method, initial_points in (("S1", [(start[0], s) for s in strategies]),
                                               ("S2", [(m, start[1]) for m in masses]),
                                               ("S3", list(product(masses, strategies)))):
                    for initial in initial_points:
                        best, reason, cycles, path, _ = experiment(method, initial, masses, strategies, utility, budget)
                        value = utility.get(best)
                        initialization.append(dict(person=person, regime=regime, method=method,
                                                   initial_mass_kg=initial[0], initial_strategy=initial[1],
                                                   selected_mass_kg=best[0] if best else None,
                                                   selected_strategy=best[1] if best else None, J=value,
                                                   gap=optimum-value if value is not None else None,
                                                   stop=reason, cycles=cycles, visited=len(path)))
    for name, rows in (("optimization_comparison", comparisons), ("initialization_sensitivity", initialization),
                       ("computational_cost", costs), ("utility_weight_sensitivity", weight_rows),
                       ("search_path", paths), ("utility_surface", surface), ("interaction_effects", interaction)):
        write(output/f"{name}.csv", rows)
    (output/"normalization.json").write_text(json.dumps(dict(
        source=baselines, weights=WEIGHTS, budget=BUDGET, max_cycles=MAX_CYCLES,
        rule="person-specific frozen full-feasible-grid min-max; invert battery exposure; no external fit"),
        indent=2), encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
