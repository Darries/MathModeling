"""Deterministic Q4 search using the shared Q2 API from a pinned Git commit."""

import argparse
import csv
from dataclasses import asdict, dataclass, replace
import hashlib
import io
import json
from math import isclose
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from interface import evaluate_candidate

COMMIT = "b0b1aac57f219523f1cf5497f8ac868fae7cf90d"
PEOPLE = ("tourist", "rescue")
TERRAINS = ("T0", "T4")
LOCATIONS = ("waist", "thigh")
FIRST_LIMITS = {"battery_depleted", "fatigue_limit", "simultaneous"}


@dataclass(frozen=True)
class Candidate:
    location: str
    mass_kg: float
    policy: str
    reserve: float = 0.2
    multiplier: float = 0.75
    fatigue_trigger: float = 0.6
    ramp_boost_W: float = 3


def assemble(base_case, candidate, load_case, *, energy_density_Wh_kg=180.):
    case = load_case(base_case["case_id"])
    config = case["config"]
    device = config["device"]
    parts = device["mass_distribution_kg"]
    parts["waist"] -= device["battery_mass_kg"]
    parts[candidate.location] += candidate.mass_kg
    device["battery_mass_kg"] = candidate.mass_kg
    assert isclose(sum(parts.values()), 4.5 + candidate.mass_kg)
    capacity = config["initial_battery_Wh"] = energy_density_Wh_kg * candidate.mass_kg
    baseline = case["assistance_mechanical_W"]

    def policy(state, segment, mode):
        power = 0.0
        if mode == "walk":
            kind = "stairs" if segment.kind == "stairs" else ("ramp" if segment.slope_deg else "level")
            power = baseline[kind]
            if candidate.policy != "P0" and state.battery_Wh <= capacity * candidate.reserve:
                power *= candidate.multiplier
            elif candidate.policy == "P2" and kind == "ramp" and state.fatigue >= candidate.fatigue_trigger:
                power += candidate.ramp_boost_W
        assert 0 <= power <= 23
        return {"mechanical_W": power, "mapping_efficiency": .41}

    return case, None if candidate.policy == "P0" else policy


def search(output, commit, load_case, simulate_route):
    from validation_api import validate_case

    rows, cache, decisions, audits = [], {}, [], []
    paired_baseline = {}
    cases = {(p, t): load_case(f"{p}-{t}-F0.2") for p in PEOPLE for t in TERRAINS}

    def evaluate(person, candidate, step=0.5):
        key = person, candidate, step
        if key not in cache:
            summaries = []
            for terrain in TERRAINS:
                case, policy = assemble(cases[person, terrain], candidate, load_case)
                if candidate == Candidate("waist", 2, "P0"):
                    assert case == cases[person, terrain]
                trace, summary = evaluate_candidate(case=case, simulate_route=simulate_route,
                                                    assess=lambda outcome: outcome["summary"],
                                                    dt_s=step, assistance_policy=policy)
                provenance = sorted({s for step_row in trace["trajectory"] for s in step_row["power"].source_ids})
                domains = sorted({step_row["power"].domain_status for step_row in trace["trajectory"]})
                row = dict(person=person, terrain=terrain, **asdict(candidate), dt_s=step, **summary,
                           initial_battery_Wh=case["config"]["initial_battery_Wh"],
                           mass_distribution_kg=json.dumps(case["config"]["device"]["mass_distribution_kg"], sort_keys=True),
                           source_ids=";".join(provenance), domain_statuses=";".join(domains),
                           case_sha256=hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest(),
                           safety_status="pending")
                rows.append(row)
                summaries.append(row)
            cache[key] = summaries
        return cache[key]

    def score(person, candidate):
        outcomes = evaluate(person, candidate)
        if any(row["stop_reason"] not in FIRST_LIMITS for row in outcomes):
            return (-float("inf"), -candidate.mass_kg)
        return min(row["ascent_m"] for row in outcomes), -candidate.mass_kg

    def best(person, candidates):
        return max(candidates, key=lambda c: score(person, c))

    for person in PEOPLE:
        for location in LOCATIONS:
            paired_baseline[person + "-" + location] = evaluate(person, Candidate(location, 2, "P0"))
            grid = [Candidate(location, m, p) for m in (1, 2, 3, 4) for p in ("P0", "P1", "P2")]
            for candidate in grid:
                evaluate(person, candidate)
            mass_first = best(person, [c for c in grid if c.policy == "P0"]).mass_kg
            sequential = best(person, [c for c in grid if c.mass_kg == mass_first])
            joint_six = best(person, [Candidate(location, m, p) for m, p in
                             ((1, "P0"), (1, "P1"), (2, "P0"), (2, "P2"), (3, "P1"), (4, "P2"))])
            grid_best = best(person, grid)
            pool = list(grid)
            sweep = dict(reserve=(.1, .3), multiplier=(.5, .9),
                         fatigue_trigger=(.4, .8), ramp_boost_W=(1, 2))
            for policy in ("P1", "P2"):
                center = best(person, [c for c in grid if c.policy == policy])
                fields = tuple(sweep) if policy == "P2" else ("reserve", "multiplier")
                for _ in range(2):
                    neighbors = [replace(center, **{field: value}) for field in fields for value in sweep[field]]
                    pool.extend(neighbors)
                    center = best(person, [center, *neighbors])
            center = best(person, pool)
            local = [replace(center, mass_kg=center.mass_kg + delta) for delta in (-.5, .5)
                     if 1 <= center.mass_kg + delta <= 4]
            pool.extend(local)
            selected = best(person, pool)
            for terrain in TERRAINS:
                case, policy = assemble(cases[person, terrain], selected, load_case)
                audits.append(dict(person=person, location=location,
                                   **validate_case(case, assistance_policy=policy)))
            decisions.append(dict(person=person, location=location,
                                  equal_budget_sequential=asdict(sequential),
                                  equal_budget_joint=asdict(joint_six), grid_best=asdict(grid_best),
                                  refined=asdict(selected),
                                  scores_m={name: score(person, item)[0] for name, item in
                                            (("sequential", sequential), ("joint", joint_six),
                                             ("grid", grid_best), ("refined", selected))},
                                  unique_candidates=len(set(pool)), selected_cases=evaluate(person, selected)))
    with (output / "candidates.csv").open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (output / "summary.json").write_text(json.dumps(dict(commit=commit, search_simulations=len(rows),
        audit_simulations=2*len(audits), paired_baseline=paired_baseline, decisions=decisions, audits=audits,
        fitness="maximum worst-case ascent across T0/T4; ties favor lighter battery",
        model_status="constructed scenarios; human and device safety pending"), indent=2, allow_nan=False),
        encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    commit = subprocess.check_output(["git", "rev-parse", COMMIT], text=True).strip()
    archive = subprocess.check_output(["git", "archive", "--format=zip", commit, "code/exo/q1", "code/exo/q2"])
    args.output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="exo-q4-", dir=Path.cwd()) as directory:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(directory)
        sys.path.insert(0, str(Path(directory) / "code/exo/q2"))
        from route_api import load_case, simulate_route
        search(args.output, commit, load_case, simulate_route)


if __name__ == "__main__":
    main()
