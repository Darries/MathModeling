"""Q4.4 scenario cash flows and physical benefits from independently replayed M0."""

from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

from simulation import Candidate, runtime, simulate


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def replay(source, q42):
    targets = {r["case_id"]: float(r["distance_m"]) for r in read(source/"common-path-benefit-10pct.csv")
               if float(r["common_prefix_fraction"]) == 1}
    routes = []
    with runtime() as model:
        for person, fraction in (("tourist",1.), ("rescue",.99)):
            seen = {}
            for r in read(q42/person/"representative_designs.csv"):
                if r["conditional_feasible"] != "True":
                    continue
                key = float(r["mass_kg"]), r["strategy"]
                if key in seen:
                    for row in seen[key]:
                        row["roles"] += ";"+r["role"]
                    continue
                seen[key] = []
                choice = Candidate("waist", key[0], "P2", float(r["reserve_trigger"]),
                                   float(r["retained_assist"]), float(r["fatigue_trigger"]), 3.)
                for terrain in ("T0","T4"):
                    case = f"{person}-{terrain}-F0.2"
                    x = simulate(choice, case, model=model, dt_s=.25, target_m=targets[case]*fraction,
                                 level_W=23, stairs_W=23)
                    assert x["target_reached"] and x["safety"]["checkpoint_and_reserve"]=="pass"
                    assert math.isclose(x["savings_pct"], float(r[f"{terrain}_saving_pct"]), abs_tol=1e-8)
                    row = dict(design=f"{person}-{key[0]:g}-{key[1]}", person=person, roles=r["role"],
                               route=terrain, mass_kg=key[0], nominal_Wh=x["nominal_capacity_Wh"],
                               duration_h=x["metrics"]["time_s"]/3600, electrical_Wh=x["metrics"]["electricity_used_Wh"],
                               baseline_J=x["baseline"]["metabolic_J"], assisted_J=x["metrics"]["metabolic_J"],
                               saved_kJ=(x["baseline"]["metabolic_J"]-x["metrics"]["metabolic_J"])/1000,
                               arrival_Wh=x["metrics"]["remaining_Wh"], arrival_fatigue=x["metrics"]["fatigue"],
                               joint_status=x["safety"]["joint"], certified=x["certified"])
                    routes.append(row)
                    seen[key].append(row)
    return routes


def costs(p, nominal, annual_uses, electric_Wh):
    years, discount = p["years"], p["discount"]
    annuity = sum((1+discount)**-y for y in range(1,years+1))
    battery = p["battery_CNY_per_Wh"]*nominal
    annual_EFC = annual_uses*electric_Wh/nominal
    interval = p["battery_EFC"]/annual_EFC if annual_EFC else math.inf
    # Replacement at final retirement is excluded. The initial pack is paid at t=0.
    times = [i*interval for i in range(1, math.ceil(years/interval)) if i*interval < years-1e-10]
    rep_pv = sum(battery/(1+discount)**t for t in times)
    eac = dict(body_annual_CNY=p["body_CNY"]/annuity,
               infrastructure_annual_CNY=p["infra_CNY_per_device"]/annuity,
               initial_battery_annual_CNY=battery/annuity,
               replacement_annual_CNY=rep_pv/annuity,
               electricity_annual_CNY=annual_uses*electric_Wh/1000/p["charge_efficiency"]*p["tariff_CNY_kWh"],
               cleaning_annual_CNY=annual_uses*p["clean_CNY_per_service"],
               maintenance_annual_CNY=p["maintenance_CNY_per_year"],
               staff_annual_CNY=p["staff_CNY_per_device_year"])
    annual = sum(eac.values())
    return dict(**eac, replacement_count=len(times), annual_EFC=annual_EFC,
                lifecycle_pv_CNY=annual*annuity, annual_total_CNY=annual,
                cycle_wear_CNY_per_use=(eac["replacement_annual_CNY"]/annual_uses if annual_uses else 0.))


def evaluate(design, routes, p, weights, utilization):
    nominal = routes[0]["nominal_Wh"]
    electric = sum(weights[r["route"]]*r["electrical_Wh"] for r in routes)
    benefit = sum(weights[r["route"]]*r["saved_kJ"] for r in routes)
    # Conservative homogeneous route day capacity using the longest complete cycle.
    cycle_h = max(r["duration_h"] + p["handling_h"] +
                  r["electrical_Wh"]/1000/p["charge_efficiency"]/p["charger_kW"] for r in routes)
    capacity = p["days"]*math.floor(p["open_h"]/cycle_h)
    n = math.floor(capacity*utilization)
    account = costs(p, nominal, n, electric)
    annual = account["annual_total_CNY"]
    rental = p["rental_CNY"] if routes[0]["person"]=="tourist" else None
    certified = sum(weights[r["route"]] for r in routes if r["certified"])
    out = dict(design=design, person=routes[0]["person"], roles=routes[0]["roles"], mass_kg=routes[0]["mass_kg"],
               nominal_Wh=nominal, utilization_setting=utilization, capacity_per_year=capacity,
               actual_utilization=n/capacity if capacity else None, modeled_services=n,
               certified_safe_services=int(n*certified+1e-9), safety_status="pass" if certified==1 else "pending",
               max_complete_cycle_h=cycle_h, per_service_electric_Wh=electric,
               per_service_savings_kJ=benefit, annual_savings_kJ=n*benefit,
               annual_cost_CNY=annual, cost_per_service_CNY=annual/n if n else None,
               benefit_kJ_per_CNY=n*benefit/annual if annual else None,
               rental_CNY_per_service=rental, gross_annual_rental_CNY=n*rental if rental is not None else None,
               annual_net_CNY=n*rental-annual if rental is not None else None)
    break_even_n = None
    if rental is not None:
        # Replacement events can make net revenue nonmonotonic. Check all integer volumes.
        break_even_n = next((i for i in range(1,capacity+1)
                             if rental*i>=costs(p, nominal, i, electric)["annual_total_CNY"]), None)
    return out, account, break_even_n


def run(config, source, q42, output):
    settings = json.loads(config.read_text(encoding="utf-8"))  # JSON syntax is a YAML 1.2 subset.
    weights = settings["route_weights"]
    assert all(v>=0 for v in weights.values()) and math.isclose(sum(weights.values()),1.)
    routes = replay(source,q42)
    groups = defaultdict(list)
    for r in routes:
        groups[r["design"]].append(r)
    equipment, lifecycle, comparison, break_even, sensitivity = [], [], [], [], []
    ref = settings["reference_utilization"]
    scenarios = settings["scenarios"]
    for design, rows in groups.items():
        nominal = rows[0]["nominal_Wh"]
        for name,p in scenarios.items():
            battery = nominal*p["battery_CNY_per_Wh"]
            equipment.append(dict(design=design, scenario=name, nominal_Wh=nominal,
                                  body_without_battery_CNY=p["body_CNY"], initial_battery_CNY=battery,
                                  infrastructure_CNY=p["infra_CNY_per_device"],
                                  initial_total_CNY=battery+p["body_CNY"]+p["infra_CNY_per_device"]))
            for rate in settings["utilizations"]:
                out,account,breakeven = evaluate(design,rows,p,weights,rate)
                comparison.append(dict(scenario=name,**out))
                lifecycle.append(dict(design=design,scenario=name,utilization=rate,**account))
                break_even.append(dict(design=design,scenario=name,utilization=rate,
                                       price_CNY=out["cost_per_service_CNY"] if out["person"]=="tourist" else None,
                                       first_break_even_services=breakeven,
                                       first_break_even_utilization=breakeven/out["capacity_per_year"] if breakeven else None))
        baseline, _, _ = evaluate(design,rows,scenarios["reference"],weights,ref)
        for parameter in ("body_CNY","years","battery_EFC"):
            for name,p in scenarios.items():
                changed = {**scenarios["reference"],parameter:p[parameter]}
                out, account, _ = evaluate(design,rows,changed,weights,ref)
                sensitivity.append(dict(design=design,parameter=parameter,scenario=name,value=p[parameter],
                                        annual_cost_CNY=out["annual_cost_CNY"],
                                        cost_delta_CNY=out["annual_cost_CNY"]-baseline["annual_cost_CNY"],
                                        replacement_count=account["replacement_count"],
                                        annual_net_CNY=out["annual_net_CNY"]))
    for row in comparison:
        peers = [r for r in comparison if all(r[k]==row[k] for k in ("scenario","utilization_setting","person"))]
        x,y = row["annual_cost_CNY"],row["annual_savings_kJ"]
        row["cost_benefit_nondominated"] = not any(r["annual_cost_CNY"]<=x and r["annual_savings_kJ"]>=y
            and (r["annual_cost_CNY"]<x or r["annual_savings_kJ"]>y) for r in peers)
    output.mkdir(parents=True, exist_ok=False)
    for name,rows in (("equipment_costs",equipment),("life_cycle_costs",lifecycle),
                      ("cost_benefit_comparison",comparison),("break_even_analysis",break_even),
                      ("economic_sensitivity",sensitivity),("m0_route_inputs",routes)):
        write(output/f"{name}.csv",rows)
    (output/"economics.yaml").write_bytes(config.read_bytes())
    (output/"provenance.json").write_text(json.dumps(
        {str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in
         (config, source/"common-path-benefit-10pct.csv", q42/"tourist/representative_designs.csv",
          q42/"rescue/representative_designs.csv")},indent=2),encoding="utf-8")


if __name__ == "__main__":
    run(*map(Path,sys.argv[1:5]))
