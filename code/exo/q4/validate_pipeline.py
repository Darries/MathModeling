"""Cross-check exports, constraints and links from a clean integrated run."""

from collections import defaultdict
import json
from math import isclose
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from xml.etree import ElementTree

from lifecycle_economics import read


def same(a,b,tolerance=1e-7):
    assert isclose(float(a),float(b),abs_tol=tolerance,rel_tol=1e-10),(a,b)


def verify(run, destination):
    counts={}
    m0=json.loads((run/"m0/benchmark.json").read_text(encoding="utf-8"))["runs"]
    for row in m0:
        m=row["metrics"]
        same(m["electric_J"],3600*m["electricity_used_Wh"])
        same(m["electricity_used_Wh"]+m["remaining_Wh"],row["nominal_capacity_Wh"])
        same(m["time_s"],60*m["time_min"])
        assert m["remaining_Wh"]>=0
    counts["benchmark_cases"]=len(m0)
    for person in ("tourist","rescue"):
        group=run/"q42"/person
        grid=read(group/"joint_search_results.csv")
        ids=lambda r:(r["mass_kg"],r["strategy"])
        feasible=[r for r in grid if r["conditional_feasible"]=="True"]
        vectors={ids(r):(float(r["height_m"]),float(r["saving_pct"]),-float(r["reserve_exposure"])) for r in feasible}
        for r in grid:
            same(r["height_m"],min(float(r["T0_height_m"]),float(r["T4_height_m"])))
            if r not in feasible:
                assert r["saving_pct"]==""
                continue
            same(r["saving_pct"],min(float(r["T0_saving_pct"]),float(r["T4_saving_pct"])))
            for case in ("T0","T4"):
                assert float(r[f"{case}_arrival_Wh"])+1e-8>=float(r["safety_reserve_Wh"])
                assert float(r[f"{case}_arrival_fatigue"])<=.999+1e-8
                assert float(r[f"{case}_peak_assist_W"])<=23+1e-8
            assert r["certified"]=="False"
        expected={k for k,v in vectors.items() if not any(u!=v and all(a>=b for a,b in zip(u,v)) for u in vectors.values())}
        assert expected=={ids(r) for r in read(group/"pareto_front.csv")}
        assert all(r["conditional_feasible"]=="True" for r in read(group/"representative_designs.csv"))
        counts[person+"_grid"]=len(grid)
    subset=read(run/"q43/utility_weight_sensitivity.csv")
    for person in ("tourist","rescue"):
        for preference in {r["preference"] for r in subset}:
            scores={r["method"]:float(r["J"]) for r in subset
                    if r["person"]==person and r["preference"]==preference and r["J"]}
            same(scores["S4"],scores["J1"])
            assert all(v<=scores["J1"]+1e-12 for v in scores.values())
    for row in read(run/"q43/computational_cost.csv"):
        if row["regime"]=="equal_budget":
            assert int(row["unique_grid_queries"])<=int(row["budget"])
        assert int(row["counterfactual_M0_calls"])==4*int(row["unique_grid_queries"])
    counts["weight_comparisons"]=len(subset)
    economic=read(run/"q44/cost_benefit_comparison.csv")
    ledger=read(run/"q44/life_cycle_costs.csv")
    for row in ledger:
        same(row["annual_total_CNY"],sum(float(v) for k,v in row.items() if k.endswith("_annual_CNY")))
    for row in economic:
        same(row["annual_savings_kJ"],float(row["per_service_savings_kJ"])*int(row["modeled_services"]))
        assert row["certified_safe_services"]=="0"
        if row["annual_net_CNY"]:
            same(row["annual_net_CNY"],float(row["gross_annual_rental_CNY"])-float(row["annual_cost_CNY"]))
    counts["economic_scenarios"]=len(economic)
    fleet=read(run/"q45/optimal_fleet_configuration.csv")
    services=read(run/"q45/scenario_service_allocation.csv")
    configuration=json.loads((run/"q45/deployment.json").read_text(encoding="utf-8"))
    op_econ=json.loads((run/"q45/economics.yaml").read_text(encoding="utf-8"))
    open_hours=op_econ["scenarios"][configuration["economic_scenario"]]["open_h"]
    compat={(r["design"],r["route"]):r for r in read(run/"q45/equipment_route_compatibility.csv")}
    status=read(run/"q45/experiment_status.csv")
    for row in status:
        n={r["design"]:int(r["units"]) for r in fleet if r["experiment"]==row["experiment"]}
        allocation=[r for r in services if r["experiment"]==row["experiment"]]
        if row["status"]!="optimal":
            assert not n and not allocation
            continue
        assert sum(n.values())==int(row["total_units"])
        assert sum(v for d,v in n.items() if d.startswith("rescue"))>=configuration["minimum_rescue_units"]
        assert float(row["initial_CNY"])<=float(row["budget_CNY"])+1e-7
        same(row["annual_service"],sum(int(a["services_annual"]) for a in allocation))
        same(row["benefit_MJ"],sum(int(a["services_annual"])*float(a["saved_kJ_per_service"])/1000 for a in allocation))
        assert float(row["benefit_MJ"])+1e-7>=float(row["minimum_benefit_MJ"])
        for season,p in configuration["seasons"].items():
            if row["season_scope"] and row["season_scope"]!=season:
                continue
            same_day=[a for a in allocation if a["season"]==season]
            assert sum(int(a["services_daily"]) for a in same_day)+1e-7>=float(row["minimum_fill"])*sum(p["daily_demand"])
            for route,demand in zip(configuration["routes"],p["daily_demand"]):
                assert sum(int(a["services_daily"]) for a in same_day if a["route"]==route)<=demand
            for design in {a["design"] for a in same_day}:
                schedules={(a["schedule_key"],int(a["assigned_devices"])) for a in same_day if a["design"]==design}
                assert sum(count for _,count in schedules)<=n[design]
                for mix,_ in schedules:
                    duration=0.
                    for route,count in zip(configuration["routes"],map(int,mix.split("-"))):
                        r=compat[design,route]
                        if count:
                            assert r["certified" if row["strict"]=="True" else "conditional"]=="True"
                        duration+=count*float(r["cycle_h"])
                    assert duration<=open_hours+1e-7
    counts["milp_scenarios"]=len(status)
    inventory=read(run/"q46/battery_inventory_requirements.csv")
    operations=json.loads((run/"q46/operations.json").read_text(encoding="utf-8"))
    for row in inventory:
        assert int(row["packs_at_day_start"])==int(row["packs_ready_at_next_start"])
        assert float(row["charging_complete_h"])<=operations["reset_h"]
        assert int(row["max_concurrent_charges"])<=int(row["chargers"])
        assert int(row["served"])+int(row["unserved"])==int(row["demand"])
    for row in read(run/"q46/maintenance_policy.csv"):
        same(row["margin_Wh"],float(row["available_Wh"])-float(row["forecast_use_Wh"]))
        assert row["automatic_assist_change"]=="False"
    counts["inventory_cases"]=len(inventory)
    figures=list(run.rglob("*.svg"))
    for svg in figures:
        ElementTree.parse(svg)
        assert svg.with_suffix(".pdf").read_bytes()[:4]==b"%PDF"
        assert svg.with_suffix(".png").read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"
    assert figures
    counts["figure_sets"]=len(figures)
    with destination.open("x",encoding="utf-8") as f:
        json.dump(dict(status="passed",**counts),f,indent=2)
    print(counts)


if __name__=="__main__":
    from write_experiment_report import render
    from deployment_milp import patterns
    from operations import dispatch, safety_state
    from lifecycle_economics import costs
    run, destination = map(Path,sys.argv[1:3])
    root=Path(__file__).resolve().parents[3]
    for test in ("tests/test_environment.py","code/exo/q3/joint/test_joint_model.py"):
        start=perf_counter()
        subprocess.run([sys.executable,"-B",test,"-v"],cwd=root,check=True)
        print(test,"passed",round(perf_counter()-start,3),flush=True)
    assert set(patterns([2.,3.],6.,[3,2]))=={(a,b) for a in range(4) for b in range(3) if 0<2*a+3*b<=6}
    p=json.loads((run/"q44/economics.yaml").read_text())["scenarios"]["reference"]
    assert costs(dict(p,years=4,battery_EFC=100),100,25,100)["replacement_count"]==0
    assert costs(dict(p,years=4,battery_EFC=100),100,50,100)["replacement_count"]==1
    toy_p=dict(open_h=12,handling_h=0.,charger_kW=.05,charge_efficiency=1.)
    toy_cfg=dict(reset_h=24,dispatch_window_h=0.,available_fraction=1.,swap_h=.1)
    toy_route={"r":dict(valid=True,travel_h=1.,electrical_Wh=150.,saved_kJ=None)}
    no_spare=dispatch({"r":9},toy_route,1,0,1,"swap",toy_cfg,toy_p)
    spare=dispatch({"r":9},toy_route,1,2,1,"swap",toy_cfg,toy_p)
    assert no_spare["served"]==3 and spare["served"]==6 and spare["max_concurrent_charges"]==1
    assert safety_state(30,20,.5,.8,"pass")[0]=="normal"
    assert safety_state(30,20,.5,.8,"pending")[0]=="warning"
    assert safety_state(-1,20,.5,.8,"pass")[0]=="intervention"
    print("Analytic schedule, replacement and dispatch boundary checks passed.")
    verify(run,destination)
    render(run,destination.parent/"EXPERIMENT_REPORT.md",destination)
