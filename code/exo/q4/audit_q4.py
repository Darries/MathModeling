"""Independently verify exported Q4 results and rerun selected physical cases."""

import csv
import json
from math import isclose
from pathlib import Path
import sys

from fleet_economics import calculate
from simulation import Candidate, runtime, simulate


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def near(a, b, tolerance=1e-8):
    return isclose(float(a), float(b), rel_tol=1e-10, abs_tol=tolerance)


def compare(row, model):
    a, b, c = (float(row[k]) for k in ("reserve_trigger", "retained_assist", "fatigue_trigger"))
    choice = Candidate("waist", float(row["mass_kg"]), "P2", a, b, c, 3.)
    return simulate(choice, model=model, level_W=23., stairs_W=23., **row["run"])


def audit(root, output):
    old = root/"EXO-Q4-001_2026-12-04"
    q42 = root/"EXO-Q4.2_2026-12-05"
    q43 = root/"EXO-Q4.3_2026-12-05"
    headers = ("height_m", "saving_pct", "reserve_exposure")
    data = {}
    selection = []
    definitions = json.loads((q43/"normalization.json").read_text(encoding="utf-8"))
    variants = json.loads((old/"candidate-depletion-model-replay.json").read_text(encoding="utf-8"))
    targets = {(r["case_id"], r["checkpoint_fraction"]): r["checkpoint_m"] for r in variants["rows"]}
    for person, keys in (("tourist", [(1.6875, "early"), (1.875, "early"), (2., "late"), (3., "early")]),
                         ("rescue", [(1., "early"), (1.5, "early"), (1.875, "early"), (2., "early")])):
        rows = read(q42/person/"joint_search_results.csv")
        eligible = [r for r in rows if r["conditional_feasible"] == "True"]
        for r in rows:
            assert near(r["height_m"], min(float(r[t+"_height_m"]) for t in ("T0","T4")))
            passed = sum(r[t+"_passed"] == "True" for t in ("T0","T4"))
            assert passed == int(r["passed_routes"])
            if passed == 2:
                assert near(r["saving_pct"], min(float(r[t+"_saving_pct"]) for t in ("T0","T4")))
                assert near(r["reserve_exposure"], max(1-float(r[t+"_arrival_Wh"])/float(r["nominal_Wh"])
                                                       for t in ("T0","T4")))
            else:
                assert not r["saving_pct"]
        vectors = { (r["mass_kg"],r["strategy"]): (float(r["height_m"]),float(r["saving_pct"]),
                    -float(r["reserve_exposure"])) for r in eligible}
        exact = {k for k,v in vectors.items() if not any(u != v and all(a>=b for a,b in zip(u,v))
                                                        for u in vectors.values())}
        assert exact == {(r["mass_kg"], r["strategy"]) for r in read(q42/person/"pareto_front.csv")}
        normalization = definitions["source"][person]["bounds"]
        for field in headers:
            assert normalization[field] == [min(float(r[field]) for r in eligible),
                                             max(float(r[field]) for r in eligible)]
        projections = {}
        for label, exposure in (
                ("published_fraction", lambda r: float(r["reserve_exposure"])),
                ("absolute_Wh_sensitivity", lambda r: float(r["reserve_exposure"])*float(r["nominal_Wh"]))):
            columns = [[float(r["height_m"]) for r in eligible],
                       [float(r["saving_pct"]) for r in eligible],
                       [-exposure(r) for r in eligible]]
            scores = [sum((v-min(col))/(max(col)-min(col)) if max(col)>min(col) else 0.
                          for v,col in zip(values,columns))/3 for values in zip(*columns)]
            r = eligible[max(range(len(scores)), key=scores.__getitem__)]
            projections[label] = dict(mass_kg=r["mass_kg"], strategy=r["strategy"], J=max(scores))
        observed = next(r for r in read(q43/"optimization_comparison.csv")
                        if (r["person"],r["regime"],r["method"]) == (person,"full_search","J1"))
        assert near(observed["J"], projections["published_fraction"]["J"])
        data[person] = dict(grid=len(rows), eligible=len(eligible), front=len(exact),
                            front_vectors=len({vectors[k] for k in exact}), normalization_sensitivity=projections)
        for mass,strategy in keys:
            row = next(r for r in rows if float(r["mass_kg"]) == mass and r["strategy"] == strategy)
            fraction = 1. if person == "tourist" else .99
            case_id = f"{person}-T4-F0.2"
            selection.append(dict(row, run=dict(scenario=case_id, target_m=targets[case_id,fraction], dt_s=.25)))
    scale = read(old/"scale-economics-restart/scenarios.csv")
    inputs = json.loads((old/"scale-economics-restart/inputs.json").read_text(encoding="utf-8"))
    for r in scale:
        e = calculate(int(r["fleet"]), inputs["demand_periods_hours_and_arrivals_h"][r["traffic"]],
                      inputs["baseline_cycle_h"], float(r["event_probability"]), float(r["event_extra_hours"]),
                      float(r["event_cost"]), inputs["price_CNY"], inputs["variable_CNY"], inputs["fixed_CNY_device_day"])
        assert all(near(v,r[k]) for k,v in e.items())
    assert calculate(0, [(8,0)], 2.5, .0325, .4, 25,40,5,12)["break_even_price"] is None
    physical = []
    with runtime() as model:
        for row in selection:
            fixed = compare(row, model)
            duration = compare(dict(row, run=dict(scenario=row["run"]["scenario"], mode="maximum_endurance",
                                                   dt_s=.25)), model)
            assert fixed["safety"]["joint"] == "pending"
            physical.append(dict(person=row["person"], mass_kg=row["mass_kg"], strategy=row["strategy"],
                                 coarse_limit_stop=row["T4_limit_stop"], fine_limit_stop=duration["stop_reason"],
                                 coarse_limit_ascent_m=float(row["T4_height_m"]),
                                 fine_limit_ascent_m=duration["metrics"]["ascent_m"],
                                 fine_limit_battery_Wh=duration["metrics"]["remaining_Wh"],
                                 coarse_saving_pct=float(row["T4_saving_pct"]) if row["T4_saving_pct"] else None,
                                 fine_saving_pct=fixed["savings_pct"],
                                 coarse_T4_passed=row["T4_passed"]=="True",
                                 fine_T4_passed=(fixed["target_reached"] and fixed["savings_pct"] is not None
                                                 and fixed["safety"]["checkpoint_and_reserve"]=="pass")))
    output.mkdir(parents=True, exist_ok=False)
    with (output/"audit.json").open("x",encoding="utf-8") as f:
        json.dump(dict(grid=data, economic_rows=len(scale), physical_replays=physical),f,indent=2)
    with (output/"physical_replays.csv").open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(physical[0]))
        writer.writeheader()
        writer.writerows(physical)


if __name__ == "__main__":
    audit(*map(Path,sys.argv[1:3]))
