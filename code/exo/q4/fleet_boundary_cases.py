"""Replay constructed boundary cases for the fixed seven-tourist/one-rescue plan."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from joint_optimization import POLICIES, write
from lifecycle_economics import read
from operations import optimize
from simulation import Candidate, runtime, simulate


TOURIST = "tourist-1.6875-early"
RESCUE = "rescue-1-reference"
ALTERNATE = "tourist-1.875-early"
RESCUE_ALTERNATE = "rescue-1-early"
PHYSICAL_CASES = {
    "aligned_reference": {},
    "phase_5pp": {"shift_pp": 5},
    "loaded_steeper": {"load_kg": 3, "ramp_deg": 1, "initial_fatigue": .30},
    # Constructed replacement pack specifications, with nominal and reserve
    # both recalculated. These do not emulate a partly charged original pack.
    "density_120": {"density": 120},
    "density_90": {"density": 90},
}


def route_replay(model, source, scenario):
    person, mass, policy = source["design"].split("-")
    terrain = source["route"].split("-")[0]
    case = deepcopy(model.route.load_case(f"{person}-{terrain}-F0.2"))
    config = case["config"]
    config["person"]["carried_load_kg"] += scenario.get("load_kg", 0)
    config["initial_fatigue"] = scenario.get("initial_fatigue", config["initial_fatigue"])
    for segment in config["route"]:
        if segment.get("slope_deg", 0) > 0:
            segment["slope_deg"] += scenario.get("ramp_deg", 0)
    candidate = Candidate("waist", float(mass), "P2", *POLICIES[policy], 3.)
    target = float(source["target_m"])
    run = simulate(candidate, case, target_m=target, model=model, dt_s=.5,
                   shift_pp=scenario.get("shift_pp", 0), level_W=23, stairs_W=23,
                   energy_density_Wh_kg=scenario.get("density", 180))
    metrics, gate, point = run["metrics"], run["safety"], run["checkpoint"]
    loss = run["risks"]["depletion"] or {}
    branch = loss.get("fine", {}).get("branches", {}).get("powered_off_worn", {})
    end = branch.get("end_state", {})
    valid = (run["target_reached"] and run["savings_pct"] is not None
             and gate["checkpoint_and_reserve"] == "pass" and gate["joint"] != "fail")
    saved = ((run["baseline"]["metabolic_J"] - metrics["metabolic_J"]) / 1000
             if run["savings_pct"] is not None else None)
    return dict(design=source["design"], route=source["route"], target_m=target,
                reached=run["target_reached"], valid=valid, joint=gate["joint"],
                certified=run["certified"], stop=run["stop_reason"],
                powered_distance_m=metrics["distance_m"], travel_h=metrics["time_s"]/3600,
                electrical_Wh=metrics["electricity_used_Wh"], nominal_Wh=run["nominal_capacity_Wh"],
                remaining_Wh=metrics["remaining_Wh"], fatigue=metrics["fatigue"],
                arrival_reserve_margin_Wh=point.get("battery_margin_Wh"),
                arrival_fatigue_margin=point.get("fatigue_margin"), saving_pct=run["savings_pct"],
                saved_kJ=saved, next_platform_distance_m=loss.get("target", {}).get("distance_m"),
                reached_next_platform=loss.get("reached_platform"), passive_distance_m=end.get("distance_m"),
                passive_time_s=end.get("time_s"), passive_terminal_fatigue=end.get("fatigue"),
                passive_stop=branch.get("stop_reason"))


def fleet_rows(routes, deployment, config, economics, floor, rescue_buy, physical_ready,
               label, **settings):
    config = dict(config, **settings)
    fixed = dict(config, fleet_units=[7], chargers=[5], spares=[3])
    # Q4.6 maximizes net benefit over this resource grid. The seasonal floor
    # is checked ex post for each returned configuration, as in the manuscript.
    for mode, grid in (("fixed_swap", fixed), ("reoptimized_swap", config),
                       ("reoptimized_whole", config)):
        row, daily = optimize(routes, deployment, grid, economics,
                              "whole" if mode.endswith("whole") else "swap",
                              label, TOURIST, rescue_buy=rescue_buy)
        seasonal = {s["season"]: s["served"]/s["demand"] for s in daily if s["demand"]}
        floor_pass = all(fill >= floor for fill in seasonal.values()) if row else None
        keys = ("tourist_units", "rescue_units", "chargers", "spares", "annual_services",
                "annual_net_CNY", "initial_CNY", "certified_services")
        yield dict(scenario=label, mode=mode, budget_feasible=row is not None,
                   rescue_all_routes_conditional=physical_ready, seasonal_floor_pass=floor_pass,
                   conditional_accept=(floor_pass and physical_ready) if row else False,
                   **{key: row[key] if row else None for key in keys},
                   **{f"{season}_fill": seasonal.get(season) for season in deployment["seasons"]})


def main(source, output):
    paths = {name: source / name for name in (
        "q45/equipment_route_compatibility.csv", "q45/deployment.json",
        "q45/economics.yaml", "q46/operations.json")}

    def load(name):
        return json.loads(paths[name].read_text(encoding="utf-8"))

    compatibility = read(paths["q45/equipment_route_compatibility.csv"])
    deployment, config = load("q45/deployment.json"), load("q46/operations.json")
    p = load("q45/economics.yaml")["scenarios"]["reference"]
    floor = deployment["reference_fill"]
    rescue_buy = p["body_CNY"] + 500 + 180 * p["battery_CNY_per_Wh"]
    frozen = {r["route"]: dict(valid=r["conditional"] == "True", travel_h=float(r["travel_h"]),
              electrical_Wh=float(r["electrical_Wh"]), nominal_Wh=float(r["nominal_Wh"]),
              saved_kJ=float(r["saved_kJ"]) if r["saved_kJ"] else None)
              for r in compatibility if r["design"] == TOURIST}
    physical, fleet = [], []
    with runtime() as model:
        for name, scenario in PHYSICAL_CASES.items():
            for row in compatibility:
                design, route = row["design"], row["route"]
                if name.startswith("density"):
                    selected = design in (TOURIST, RESCUE) and route.endswith(("-long", "-rescue"))
                else:
                    selected = design in (TOURIST, RESCUE) or (
                        design in (ALTERNATE, RESCUE_ALTERNATE) and route.endswith(("-long", "-rescue")))
                if selected:
                    physical.append(dict(scenario=name, **route_replay(model, row, scenario)))
    base_rescue = all(r["conditional"] == "True" for r in compatibility if r["design"] == RESCUE)
    fleet.extend(fleet_rows(frozen, deployment, config, p, floor, rescue_buy, base_rescue, "frozen_reference"))
    for premium in (400, 494.53, 494.54, 500):
        fleet.extend(fleet_rows(frozen, deployment, config,
                               dict(p, body_CNY=p["body_CNY"] + premium), floor,
                               rescue_buy + premium, base_rescue, f"premium_{premium:g}"))
    for swap_minutes, availability in ((9, 1), (12, 1), (18, 1), (6, .9), (6, .75), (12, .9)):
        fleet.extend(fleet_rows(frozen, deployment, config, p, floor, rescue_buy, base_rescue,
                               f"swap_{swap_minutes}min_availability_{availability:g}",
                               swap_h=swap_minutes/60, available_fraction=availability))
    for label in ("aligned_reference", "phase_5pp", "loaded_steeper"):
        rows = [r for r in physical if r["scenario"] == label]
        tourist = {r["route"]: r for r in rows if r["design"] == TOURIST}
        assert set(tourist) == set(frozen)
        rescue = [r for r in rows if r["design"] == RESCUE]
        assert len(rescue) == 2
        fleet.extend(fleet_rows(tourist, deployment, config, p, floor, rescue_buy,
                               all(r["valid"] for r in rescue), f"physical_{label}"))
    base = fleet[0]
    assert (base["annual_services"], base["initial_CNY"]) == (4920, 61043.75)
    assert round(base["annual_net_CNY"], 2) == 147071.33
    output.mkdir(parents=True, exist_ok=False)
    write(output / "route_boundaries.csv", physical)
    write(output / "fleet_boundaries.csv", fleet)
    (output / "provenance.json").write_text(json.dumps({
        "input_sha256": {name: sha256(path.read_bytes()).hexdigest() for name, path in paths.items()},
        "physical_cases": PHYSICAL_CASES, "dt_s": .5, "dispatch": "reference lexical rule",
        "data_status": "constructed simulation; no field clearance",
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.source, args.output)
