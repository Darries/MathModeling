"""Produce Q4.5 device–route eligibility, costs and service inputs from M0."""

import csv
import json
from pathlib import Path
import sys

from lifecycle_economics import read, write
from simulation import Candidate, runtime, simulate


def build(config, q42, q44, output, baseline=None):
    settings = json.loads(config.read_text(encoding="utf-8"))
    original = {row["case_id"]: float(row["distance_m"]) for row in read(
        (baseline or q42.parent/"EXO-Q4-001_2026-12-04")/"common-path-benefit-10pct.csv")
        if float(row["common_prefix_fraction"])==1.}
    economy = json.loads((q44/"economics.yaml").read_text(encoding="utf-8"))
    p = economy["scenarios"][settings["economic_scenario"]]
    history = {(r["design"],r["route"]):r for r in read(q44/"m0_route_inputs.csv")}
    rows = []
    with runtime() as model:
        for person in ("tourist","rescue"):
            seen = set()
            for r in read(q42/person/"representative_designs.csv"):
                mass = float(r["mass_kg"])
                design = f'{person}-{mass:g}-{r["strategy"]}'
                if design in seen or r["conditional_feasible"] != "True":
                    continue
                seen.add(design)
                c = Candidate("waist",mass,"P2",float(r["reserve_trigger"]),float(r["retained_assist"]),
                              float(r["fatigue_trigger"]),3.)
                for terrain in ("T0","T4"):
                    tasks = settings["route_prefixes"] if person=="tourist" else {"rescue":.99}
                    case_id = f"{person}-{terrain}-F0.2"
                    for task,fraction in tasks.items():
                        target = original[case_id]*fraction
                        if task in ("long","rescue"):
                            old = history[design,terrain]
                            time, energy, benefit = (float(old[k]) for k in ("duration_h","electrical_Wh","saved_kJ"))
                            status = old["joint_status"]
                            condition = status in {"pass", "pending"}
                            certified = status == "pass" and old["certified"] == "True"
                            fixed_stop = "target_reached"
                            evidence = "Q4.4_M0_replay"
                        else:
                            x = simulate(c,case_id,target_m=target,level_W=23,stairs_W=23,dt_s=.25,model=model)
                            metrics = x.get("metrics",{})
                            time,energy = metrics.get("time_min",0.)/60,metrics.get("electricity_used_Wh",0.)
                            condition = (x.get("target_reached") and x.get("savings_pct") is not None
                                and x["safety"]["checkpoint_and_reserve"]=="pass" and x["safety"]["joint"]!="fail")
                            benefit = ((x["baseline"]["metabolic_J"]-metrics["metabolic_J"])/1000 if condition else None)
                            certified,status,fixed_stop = x["certified"],x.get("safety",{}).get("joint"),x["stop_reason"]
                            evidence = "Q4.5_M0_replay"
                        nominal = mass*180
                        grid_kWh = energy/1000/p["charge_efficiency"]
                        cycle = time+p["handling_h"]+grid_kWh/p["charger_kW"]
                        feasible = bool(condition and cycle <= p["open_h"])
                        rows.append(dict(design=design,person=person,route=f"{terrain}-{task}",target_m=target,
                                         nominal_Wh=nominal,travel_h=time,cycle_h=cycle,electrical_Wh=energy,
                                         saved_kJ=benefit,conditional=feasible,certified=bool(certified and feasible),
                                         joint_status=status,stop_reason=fixed_stop,evidence=evidence,
                                         electric_CNY=grid_kWh*p["tariff_CNY_kWh"],
                                         wear_provision_CNY=energy*p["battery_CNY_per_Wh"]/p["battery_EFC"]))
    output.mkdir(parents=True,exist_ok=False)
    write(output/"equipment_route_compatibility.csv",rows)
    (output/"deployment.json").write_bytes(config.read_bytes())
    (output/"economics.yaml").write_bytes((q44/"economics.yaml").read_bytes())


if __name__ == "__main__":
    build(*map(Path,sys.argv[1:]))
