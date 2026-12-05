"""Tune common-path savings locally without changing the shared simulator."""

from ast import literal_eval, parse
from dataclasses import replace
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from common_path_benefit import candidate, first_arrival, read_rows
from interface import evaluate_candidate
from rank_common_path import write
from search_candidates import COMMIT, Candidate, assemble
from q3_screen import screen_q3_scenario
import json


def run(directory, load_case, simulate_route, level_sweep=False, joint_sweep=False,
        reserve_refine=False, compare_layers=False, expanded=False, boundary=False):
    catalog = {str(candidate(r)): candidate(r) for r in read_rows(directory / "candidates.csv")}
    original_name = ("joint-tune-best.csv" if reserve_refine else "level-sweep-best.csv" if joint_sweep else "energy-tune-best.csv"
                     if level_sweep else "energy-rank-best-across-routes.csv")
    original = read_rows(directory / original_name)
    checkpoints = {r["case_id"]: r for r in read_rows(directory / "common-path-benefit-10pct.csv")
                   if float(r["common_prefix_fraction"]) == 1}
    evaluations, summary = [], []
    baselines = {}

    def measure(person, choice, level, stairs, step, fraction, label):
        results = []
        for terrain in ("T0", "T4"):
            case_id = f"{person}-{terrain}-F0.2"
            target = float(checkpoints[case_id]["distance_m"]) * fraction
            key = case_id, step, fraction
            if key not in baselines:
                no_device = load_case(case_id)
                no_device["config"].update(device={"mode": "none", "auxiliary_W": 0},
                                           battery_enabled=False, initial_battery_Wh=0)
                baseline = simulate_route(no_device, dt_s=step, assistance_policy=lambda *_: {"mechanical_W": 0})
                baselines[key] = (first_arrival(baseline, target)["metabolic_J"]
                                  if baseline["final_state"].distance_m >= target else None)
            baseline_J = baselines[key]
            case, policy = assemble(load_case(case_id), choice, load_case)
            case["assistance_mechanical_W"].update(level=level, stairs=stairs)
            trace, _ = evaluate_candidate(case=case, simulate_route=simulate_route, dt_s=step,
                                          assess=lambda r: r["summary"], assistance_policy=policy)
            floor = .1 * case["config"]["initial_battery_Wh"]
            row = dict(person=person, case_id=case_id, terrain=terrain, location=choice.location,
                       variant=label, candidate_id=str(choice), mass_kg=choice.mass_kg, level_W=level,
                       stairs_W=stairs, dt_s=step, checkpoint_fraction=fraction, distance_m=target,
                       reserve_floor_Wh=floor, total_saving_pct=None, arrival_battery_Wh=None,
                       arrival_fatigue=None, route_stop_reason=trace["stop_reason"])
            if expanded:
                end = trace["final_state"]
                row.update(first_limit_time_s=end.time_s, first_limit_distance_m=end.distance_m,
                           first_limit_ascent_m=end.ascent_m, first_limit_battery_Wh=end.battery_Wh,
                           first_limit_fatigue=end.fatigue, arrival_time_s=None)
                if boundary:
                    row["mechanical_assist_J"] = sum(
                        x["power"].P_assist_W*(x["end"].time_s-x["start"].time_s)
                        for x in trace["trajectory"])
            if baseline_J is None:
                row["status"] = "baseline_short"
            elif trace["final_state"].distance_m < target:
                row["status"] = "candidate_short"
            else:
                arrival = first_arrival(trace, target)
                row.update(arrival_battery_Wh=arrival["battery_Wh"],
                           arrival_fatigue=arrival["fatigue"],
                           total_saving_pct=100 * (baseline_J-arrival["metabolic_J"]) / baseline_J,
                           status="eligible" if arrival["battery_Wh"] + 1e-8 >= floor else "below_reserve")
                if expanded:
                    row["arrival_time_s"] = arrival["time_s"]
            results.append(row)
        evaluations.extend(results)
        return results

    if compare_layers or expanded:
        compare_battery_strategy(directory, measure, evaluations, expanded, boundary)
        return

    for reference in original:
        if reference["terrain"] != "T0":
            continue
        person = reference["person"]
        if reserve_refine:
            if person != "tourist":
                continue
            expression = parse(reference["candidate_id"], mode="eval").body
            base = Candidate(**{kw.arg: literal_eval(kw.value) for kw in expression.keywords})
        else:
            base = catalog[reference["candidate_id"]]
        next_round = level_sweep or joint_sweep or reserve_refine
        reference_level = float(reference["level_W"]) if next_round else 5
        reference_stairs = float(reference["stairs_W"]) if next_round else 23
        variants = [
            ("reference", base, reference_level, reference_stairs),
            ("level_10W", base, 10, 23),
            ("level_15W", base, 15, 23),
            ("stairs_21W", base, 5, 21),
            ("later_derating", replace(base, reserve=.10, multiplier=.90), 5, 23),
        ]
        always_ramp = replace(base, fatigue_trigger=0, ramp_boost_W=3)
        late_reserve = replace(always_ramp, reserve=.10, multiplier=.9)
        if reserve_refine:
            variants = [variants[0]] + [
                (f"mass_{mass:g}_reserve{reserve:g}_keep{keep:g}",
                 replace(base, mass_kg=mass, reserve=reserve, multiplier=keep), reference_level, reference_stairs)
                for mass in (base.mass_kg-.125, base.mass_kg-.0625, base.mass_kg)
                for reserve, keep in ((.15, .9), (.20, .9), (.25, .9), (.20, .75))
            ]
        elif joint_sweep:
            variants = [variants[0], ("full_ramp", always_ramp, reference_level, 23),
                        ("full_ramp_level23_late", late_reserve, 23, 23)]
            if person == "tourist":
                variants.extend((f"full_ramp_level23_late_{mass:g}kg",
                                 replace(late_reserve, mass_kg=mass), 23, 23)
                                for mass in (1.25, 1.5, 1.75, 2, 2.25) if mass != base.mass_kg)
        elif level_sweep:
            variants = [variants[0]] + [(f"level_{level}W", base, level, reference_stairs)
                                         for level in (15, 17, 19, 21, 23)
                                         if level != reference_level]
        else:
            for mass in (base.mass_kg - .25, base.mass_kg + .25):
                if 1 <= mass <= 4:
                    variants.append((f"mass_{mass:g}kg", replace(base, mass_kg=mass), 5, 23))
        scored = []
        measured = {}
        seen = set()

        def try_variant(name, choice, level, stairs):
            key = choice, level, stairs
            if key in seen:
                return
            seen.add(key)
            rows = measure(person, choice, level, stairs, .5, 1, name)
            measured[name] = rows
            if all(row["status"] == "eligible" for row in rows):
                scored.append((min(row["total_saving_pct"] for row in rows), -choice.mass_kg,
                               name, choice, level, stairs))

        for variant in variants:
            try_variant(*variant)
        if not scored:
            raise RuntimeError(f"No feasible local candidate for {person}/{base.location}")
        if joint_sweep:
            _, _, _, center, center_level, center_stairs = max(scored)
            neighbors = [
                ("local_reserve15", replace(center, reserve=.15), center_level, center_stairs),
                ("local_no_derating_before_floor", replace(center, reserve=.10, multiplier=1),
                 center_level, center_stairs),
            ]
            if person == "tourist":
                neighbors.extend((f"local_mass_{mass:g}", replace(center, mass_kg=mass),
                                  center_level, center_stairs)
                                 for mass in (center.mass_kg-.125, center.mass_kg+.125)
                                 if 1 <= mass <= 4)
                neighbors.append(("local_level21", center, 21, center_stairs))
            for variant in neighbors:
                try_variant(*variant)
        _, _, label, winner, level, stairs = max(scored)
        for name, choice, lp, sp in dict.fromkeys([variants[0], (label, winner, level, stairs)]):
            fine = measure(person, choice, lp, sp, .25, 1, name)
            if any(r["status"] != "eligible" for r in fine):
                measure(person, choice, lp, sp, .25, .99, name)
        summary.extend({**r, "worst_saving_pct": min(x["total_saving_pct"] for x in measured[label])}
                       for r in measured[label])
    prefix = ("reserve-refine" if reserve_refine else "joint-tune" if joint_sweep
              else "level-sweep" if level_sweep else "energy-tune")
    write(directory / f"{prefix}-evaluations.csv", evaluations)
    write(directory / f"{prefix}-best.csv", summary)


def compare_battery_strategy(directory, measure, evaluations, expanded=False, boundary=False):
    """Compare a full grid with battery-first and strategy-first searches."""
    masses = (1.6875, 1.75, 2.)
    strategies = {
        "reference": (.30, .75, .4),
        "earlier_ramp": (.20, .75, 0.),
        "later_derating": (.15, .90, 0.),
    }
    if expanded:
        masses = (1., 1.5, 1.6875, 1.75, 2., 3., 4.)
        strategies["moderate_derating"] = (.20, .90, 0.)
        rules = json.loads(Path(__file__).with_name("q3-screen-draft.json").read_text(encoding="utf-8"))
    if boundary:
        masses = (1.5, 1.5625, 1.625, 1.6875, 1.75, 1.8125, 1.875, 2.)
    reference_mass = 2.
    reference_strategy = "reference"
    scored = {}
    ascent = {}

    def run(mass, strategy, step):
        reserve, multiplier, trigger = strategies[strategy]
        choice = Candidate("waist", mass, "P2", reserve, multiplier, trigger, 3.)
        rows = measure("tourist", choice, 23., 23., step, 1., strategy)
        eligible = all(r["status"] == "eligible" and r["arrival_fatigue"] <= .999
                       for r in rows)
        if expanded:
            for row in rows:
                status = {"eligible": "reserve_pass_fatigue_limit_not_reached",
                          "below_reserve": "below_battery_reserve",
                          "candidate_short": "not_reached"}.get(row["status"], "baseline_short")
                if row["status"] == "eligible" and row["arrival_fatigue"] > .999:
                    status = "below_fatigue_reserve"
                gate = screen_q3_scenario({"status": status}, {}, rules, case_id=row["case_id"],
                                          candidate_id=row["candidate_id"], checkpoint_m=row["distance_m"])
                row.update(checkpoint_gate=gate["checkpoint_and_reserve"], joint_gate=gate["joint"],
                           safety_status=gate["status"])
            if step == .5:
                ascent[mass, strategy] = min(r["first_limit_ascent_m"] for r in rows)
        return min(r["total_saving_pct"] for r in rows) if eligible else None

    for mass in masses:
        for strategy in strategies:
            scored[mass, strategy] = run(mass, strategy, .5)

    def best(keys):
        feasible = [key for key in keys if scored[key] is not None]
        return max(feasible, key=lambda key: (scored[key], -key[0])) if feasible else None

    battery = best((m, reference_strategy) for m in masses)
    strategy = best((reference_mass, s) for s in strategies)
    choices = {
        "joint": (best(scored), len(scored)),
        "battery_first": (best((battery[0], s) for s in strategies) if battery else None,
                          len(masses) + (len(strategies)-1 if battery else 0)),
        "strategy_first": (best((m, strategy[1]) for m in masses) if strategy else None,
                           len(strategies) + (len(masses)-1 if strategy else 0)),
    }
    if expanded:
        nested = best(key for mass in masses if (key := best((mass, s) for s in strategies)) is not None)
        assert nested == choices["joint"][0]
        choices["exact_nested"] = (nested, len(scored))
    starts = {}
    if boundary:
        for start in strategies:
            first = best((m, start) for m in masses)
            method = f"battery_first_from_{start}"
            starts[method] = (None, start, first)
            choices[method] = (best((first[0], s) for s in strategies) if first else None,
                               len(masses) + (len(strategies)-1 if first else 0))
        for start in masses:
            first = best((start, s) for s in strategies)
            method = f"strategy_first_from_{start:g}kg"
            starts[method] = (start, None, first)
            choices[method] = (best((m, first[1]) for m in masses) if first else None,
                               len(strategies) + (len(masses)-1 if first else 0))
    fine = {key: run(*key, .25) for key in dict.fromkeys(key for key, _ in choices.values() if key)}
    summary = []
    for method, (key, count) in choices.items():
        summary.append(dict(method=method, grid_evaluations=count, mass_kg=key[0] if key else None,
                            capacity_Wh=180*key[0] if key else None, strategy=key[1] if key else None,
                            worst_saving_pct_0_5s=scored[key] if key else None,
                            worst_saving_pct_0_25s=fine.get(key)))
        if boundary:
            start_mass, start_strategy, first = starts.get(method, (None, None, None))
            joint = choices["joint"][0]
            summary[-1].update(starting_mass_kg=start_mass, starting_strategy=start_strategy,
                               first_stage_mass_kg=first[0] if first else None,
                               first_stage_strategy=first[1] if first else None,
                               coarse_gap_pp=scored[joint]-scored[key] if key else None,
                               fine_gap_pp=(fine[joint]-fine[key]
                                            if key and fine[joint] is not None and fine[key] is not None
                                            else None))
    stem = "battery-strategy-expanded" if expanded else "battery-strategy-comparison"
    if boundary:
        stem = "battery-strategy-boundary"
    write(directory / f"{stem}-evaluations.csv", evaluations)
    write(directory / f"{stem}.csv", summary)
    if expanded:
        feasible = [k for k, v in scored.items() if v is not None]
        assert feasible
        front = [k for k in feasible if not any(
            scored[j] >= scored[k] and ascent[j] >= ascent[k]
            and (scored[j] > scored[k] or ascent[j] > ascent[k]) for j in feasible)]
        write(directory / f"{stem}-pareto.csv", [
            dict(mass_kg=k[0], capacity_Wh=180*k[0], strategy=k[1], worst_saving_pct=scored[k],
                 minimum_first_limit_ascent_m=ascent[k], joint_gate="pending")
            for k in front])


def main():
    directory = Path(sys.argv[1])
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-energy-tune-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import load_case, simulate_route
        run(directory, load_case, simulate_route, level_sweep="--level-sweep" in sys.argv[2:],
            joint_sweep="--joint-sweep" in sys.argv[2:], reserve_refine="--reserve-refine" in sys.argv[2:],
            compare_layers="--compare-layers" in sys.argv[2:],
            expanded=any(opt in sys.argv[2:] for opt in ("--expand-grid", "--boundary-grid")),
            boundary="--boundary-grid" in sys.argv[2:])


if __name__ == "__main__":
    main()
