"""Q4.6 finite charger/pack dispatch and M0 out-of-grid checks."""

from collections import defaultdict
from heapq import heapreplace
from itertools import product
import json
from math import floor
from pathlib import Path
import sys

from lifecycle_economics import read, write
from simulation import Candidate, runtime, simulate


def dispatch(demand, routes, fleet, spares, chargers, mode, cfg, p):
    if chargers < 1:
        raise ValueError("The dispatch model requires at least one charging station")
    active = floor(fleet*cfg["available_fraction"])
    ready = [0.]*active
    plugs = [0.]*chargers
    packs = [0.]*(active+spares) if mode=="swap" else []
    requests = sorted((i*cfg["dispatch_window_h"]/max(n,1), name)
                      for name,n in demand.items() for i in range(n))
    served, energy, benefit, durations, charge_hours = 0, 0., 0., [], 0.
    comparable, max_simultaneous_charges, charge_events, last_dispatch = 0, 0, [], 0.
    for arrival, name in requests:
        r = routes.get(name)
        if not ready or not r or not r["valid"]:
            continue
        start = max(arrival, ready[0], packs[0] if packs else 0., last_dispatch)
        end = start+r["travel_h"]
        if end>p["open_h"]:
            continue
        plug_start = max(end+p["handling_h"],plugs[0])
        charge = r["electrical_Wh"]/1000/p["charge_efficiency"]/p["charger_kW"]
        plug_end = plug_start+charge
        if plug_end>cfg["reset_h"]:
            continue
        heapreplace(plugs,plug_end)
        charge_events.extend(((plug_start,1),(plug_end,-1)))
        next_device = (end+p["handling_h"]+cfg["swap_h"] if mode=="swap" else plug_end)
        heapreplace(ready,next_device)
        if packs:
            heapreplace(packs,plug_end)
        served+=1
        energy+=r["electrical_Wh"]
        if r["saved_kJ"] is not None:
            benefit+=r["saved_kJ"]
            comparable+=1
        charge_hours+=charge
        durations.append(next_device-start)
        last_dispatch = start
    load = 0
    for _,delta in sorted(charge_events):
        load+=delta
        max_simultaneous_charges=max(load,max_simultaneous_charges)
    assert served<=len(requests) and max_simultaneous_charges<=chargers
    assert not packs or len(packs)==active+spares
    assert not packs or max(packs)<=cfg["reset_h"]
    return dict(demand=len(requests),served=served, unserved=len(requests)-served,
                battery_Wh=energy, benefit_kJ=benefit, comparable_services=comparable, charge_hours=charge_hours,
                mean_turnaround_h=sum(durations)/served if served else None,
                max_concurrent_charges=max_simultaneous_charges,
                packs_at_day_start=active+spares, packs_ready_at_next_start=active+spares,
                charging_complete_h=max(plugs), active_units=active)


def optimize(routes, deployment, cfg, p, mode, label, design, rescue_buy=6950.):
    nominal = next(iter(routes.values()))["nominal_Wh"]
    candidates=[]
    annuity=sum((1+p["discount"])**-year for year in range(1,p["years"]+1))
    for fleet,chargers,spares in product(cfg["fleet_units"],cfg["chargers"],cfg["spares"] if mode=="swap" else [0]):
        initial=fleet*p["body_CNY"]+(fleet+spares)*nominal*p["battery_CNY_per_Wh"]+chargers*cfg["charger_CNY"]+rescue_buy
        if initial>cfg["budget_CNY"]:
            continue
        stats=[]
        for season, s in deployment["seasons"].items():
            demand={route: round(s["daily_demand"][i]*cfg.get("demand_multiplier",1.))
                    for i,route in enumerate(deployment["routes"])}
            stats.append(dict(season=season,days=s["days"],**dispatch(demand,routes,fleet,spares,chargers,mode,cfg,p)))
        total=lambda key:sum(s["days"]*s[key] for s in stats)
        served,wh=total("served"),total("battery_Wh")
        wear=max(0.,wh*p["battery_CNY_per_Wh"]/p["battery_EFC"]-
                 (fleet+spares)*nominal*p["battery_CNY_per_Wh"]/p["years"])
        opex=(fleet+1)*(p["staff_CNY_per_device_year"]+p["maintenance_CNY_per_year"])+chargers*cfg["charger_maintenance_CNY_year"]
        opex+=served*p["clean_CNY_per_service"]+wh/1000/p["charge_efficiency"]*p["tariff_CNY_kWh"]+wear
        cost=initial/annuity+opex
        total_demand=total("demand")
        row=dict(label=label,design=design,mode=mode,tourist_units=fleet,rescue_units=1,chargers=chargers,
                 spares=spares,annual_services=served,annual_demand=total_demand,
                 fill=served/total_demand if total_demand else None,
                 average_daily_services=served/sum(s["days"] for s in stats),
                 annual_opex_CNY=opex,annual_cost_CNY=cost,annual_net_CNY=served*p["rental_CNY"]-cost,
                 annual_benefit_MJ=total("benefit_kJ")/1000,
                 annual_benefit_comparable_services=total("comparable_services"),
                 initial_CNY=initial,certified_services=0)
        candidates.append((row,stats))
    if not candidates:
        return None, []
    return max(candidates,key=lambda x:(x[0]["annual_net_CNY"],-x[0]["initial_CNY"]))


def physical(model, choice, case_id, target, parameter, value):
    case=model.route.load_case(case_id)
    config=case["config"]
    kwargs={}
    options = parameter if isinstance(parameter, dict) else {parameter:value}
    for name,x in options.items():
        if name in ("energy_density_Wh_kg","reserve_fraction"):
            kwargs[name]=x
        elif name=="efficiency":
            config["device"]["electromechanical_efficiency"]=x
        elif name=="fatigue_rate_multiplier":
            config["accumulation_per_s"]*=x
        elif name=="initial_fatigue":
            config["initial_fatigue"]=x
        elif name=="additional_load_kg":
            config["person"]["carried_load_kg"]+=x
        elif name=="ramp_offset_deg":
            for segment in config["route"]:
                if segment.get("slope_deg",0)>0:
                    segment["slope_deg"]+=x
    run=simulate(choice,case,target_m=target,model=model,dt_s=.5,level_W=23,stairs_W=23,**kwargs)
    metrics=run.get("metrics",{})
    reached=bool(run.get("target_reached"))
    checkpoint=run.get("checkpoint",{})
    okay=reached and run["safety"]["checkpoint_and_reserve"]=="pass" and run["safety"]["joint"]!="fail"
    energy=metrics.get("electricity_used_Wh")
    saved=(run["baseline"]["metabolic_J"]-metrics["metabolic_J"])/1000 if run["savings_pct"] is not None else None
    return dict(reached=reached,valid=okay,joint=run.get("safety",{}).get("joint"),stop=run["stop_reason"],
                distance_m=metrics.get("distance_m"),arrival_Wh=metrics.get("remaining_Wh"),
                fatigue=metrics.get("fatigue"),saved_kJ=saved,travel_h=metrics.get("time_s",0.)/3600,
                electrical_Wh=energy,nominal_Wh=run["nominal_capacity_Wh"],
                physical_violation=checkpoint.get("status") not in ("reserve_pass_fatigue_limit_not_reached",)),run


def safety_state(margin, reserve, current_fatigue, forecast_fatigue, joint):
    if margin < 0 or max(current_fatigue, forecast_fatigue) >= 1 or joint=="fail":
        return "intervention","stop_or_recover_with_staff"
    if margin < reserve or max(current_fatigue, forecast_fatigue) >= .999 or joint!="pass":
        return "warning","hold_dispatch_validate_route_or_swap"
    return "normal","continue_approved_strategy"


def policy_samples(run):
    trace=run["trajectory"]
    terminal=run["final_state"]
    reserve=run["nominal_capacity_Wh"]*run["reserve_fraction"]
    rows=[]
    for available_factor in (1.,.9,.7):
        for fraction in (.0,.25,.50,.75):
            state=min((x["start"] for x in trace),key=lambda s: abs(s.distance_m-fraction*terminal.distance_m))
            # Deterministic reference-trajectory forecast from the matched remaining route.
            remaining_use=state.battery_Wh-terminal.battery_Wh
            margin=available_factor*state.battery_Wh-remaining_use
            final_fatigue=terminal.fatigue
            joint=run["safety"]["joint"]
            level,action=safety_state(margin,reserve,state.fatigue,final_fatigue,joint)
            rows.append(dict(distance_m=state.distance_m,time_s=state.time_s,
                             stress_available_fraction=available_factor,forecast_use_Wh=remaining_use,
                             available_Wh=state.battery_Wh*available_factor,margin_Wh=margin,reserve_Wh=reserve,
                             current_fatigue=state.fatigue,forecast_fatigue=final_fatigue,joint=joint,
                             state=level,recommended_action=action,automatic_assist_change=False))
    return rows


def run(config,q42,q45,out):
    cfg=json.loads(config.read_text())
    deployment=json.loads((q45/"deployment.json").read_text())
    p=json.loads((q45/"economics.yaml").read_text())["scenarios"]["reference"]
    original={}
    targets={}
    for r in read(q45/"equipment_route_compatibility.csv"):
        if r["person"]!="tourist":
            continue
        d=r["design"]
        original.setdefault(d,{})[r["route"]]=dict(travel_h=float(r["travel_h"]),
            electrical_Wh=float(r["electrical_Wh"]),saved_kJ=float(r["saved_kJ"] or 0),
            nominal_Wh=float(r["nominal_Wh"]),valid=r["conditional"]=="True")
        if r["route"].endswith("-long"):
            targets[r["route"][:2]]=float(r["target_m"])
    modes, inventory, economic, sensitivity, robust, policy = [],[],[],[],[],[]
    for design,r in original.items():
        for mode in ("whole","swap"):
            row,stats=optimize(r,deployment,cfg,p,mode,"reference",design)
            modes.append(row)
            inventory.extend(dict(design=design,mode=mode,tourist_units=row["tourist_units"],spares=row["spares"],
                                  chargers=row["chargers"],**s) for s in stats)
    winner=max(modes,key=lambda r:r["annual_net_CNY"])
    design=winner["design"]
    for key, values in cfg["economic_factors"].items():
        for value in values:
            cp,cfg2=dict(p),dict(cfg)
            if key in ("body_CNY","rental_CNY"):
                cp[key]*=value
            elif key in ("years","battery_EFC"):
                cp[key]=value
            elif key=="charge_time_multiplier":
                cp["charger_kW"]/=value
            else:
                cfg2[key]=value
            row,_=optimize(original[design],deployment,cfg2,cp,winner["mode"],key,design)
            economic.append(dict(parameter=key,test_value=value,**row))
    candidates={}
    for r in read(q42/"tourist/representative_designs.csv"):
        mass=float(r["mass_kg"])
        candidates[f'tourist-{mass:g}-{r["strategy"]}']=Candidate("waist",mass,"P2",float(r["reserve_trigger"]),
            float(r["retained_assist"]),float(r["fatigue_trigger"]),3.)
    with runtime() as model:
        base,_run=physical(model,candidates[design],"tourist-T4-F0.2",targets["T4"],"base",0.)
        policy=policy_samples(_run)
        sensitivity.append(dict(parameter="base",test_value=0.,**base))
        for key,values in cfg["physical"].items():
            for value in values:
                values_,_=physical(model,candidates[design],"tourist-T4-F0.2",targets["T4"],key,value)
                sensitivity.append(dict(parameter=key,test_value=value,**values_))
        layouts={"lighter_mixed":dict(initial_fatigue=.1,additional_load_kg=1,ramp_offset_deg=-1),
                 "loaded_steeper":dict(initial_fatigue=.3,additional_load_kg=3,ramp_offset_deg=1)}
        for label, options in layouts.items():
            for tag,choice in candidates.items():
                routes={k:dict(v) for k,v in original[tag].items()}
                checks=[]
                for terrain in ("T0","T4"):
                    for task,fraction in deployment["route_prefixes"].items():
                        r,_=physical(model,choice,f"tourist-{terrain}-F0.2",targets[terrain]*fraction,options,None)
                        name=f"{terrain}-{task}"
                        routes[name].update(**{k:r[k] for k in ("travel_h","saved_kJ","electrical_Wh","nominal_Wh","valid")})
                        checks.append((terrain,name,r))
                for mode in ("whole","swap"):
                    row,_=optimize(routes,deployment,cfg,p,mode,label,tag)
                    robust.append(dict(**row,completed_tasks=sum(r["reached"] for _,_,r in checks),
                                       tested_tasks=len(checks),physical_constraint_failures=sum(r["physical_violation"] for _,_,r in checks),
                                       joint_pending_tasks=sum(r["joint"]=="pending" for _,_,r in checks),
                                       long_T0_saved_kJ=checks[2][2]["saved_kJ"],long_T4_saved_kJ=checks[5][2]["saved_kJ"]))
    out.mkdir(parents=True,exist_ok=False)
    for name,rows in (("charging_vs_swapping",modes),("battery_inventory_requirements",inventory),
                      ("maintenance_policy",policy),("physical_sensitivity",sensitivity),
                      ("economic_sensitivity",economic),("robustness_results",robust)):
        write(out/f"{name}.csv",rows)
    (out/"operations.json").write_bytes(config.read_bytes())


if __name__ == "__main__":
    run(*map(Path,sys.argv[1:5]))
