"""Integer fleet acquisition and per-device daily route schedules."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_array

from lifecycle_economics import read, write


def patterns(hours, shift, demand):
    """Enumerate route counts that one device can complete in a daily shift."""
    def enumerate_from(i, left, prefix):
        if i == len(hours):
            if any(prefix):
                yield tuple(prefix)
            return
        upper = min(demand[i], int((left+1e-9)/hours[i])) if hours[i] else 0
        for n in range(upper+1):
            yield from enumerate_from(i+1,left-n*hours[i],prefix+[n])
    return list(enumerate_from(0,shift,[]))


@dataclass(frozen=True)
class Request:
    name: str
    budget: float
    fill: float
    benefit_mj: float = 0.
    strict: bool = False
    only: str | None = None
    season: str | None = None
    fleet_cap: int | None = None
    objective: str = "profit"


class Deployment:
    def __init__(self, path):
        self.cfg = json.loads((path/"deployment.json").read_text(encoding="utf-8"))
        self.p = json.loads((path/"economics.yaml").read_text(encoding="utf-8"))["scenarios"][self.cfg["economic_scenario"]]
        self.records = {(r["design"],r["route"]):r for r in read(path/"equipment_route_compatibility.csv")}
        self.designs = sorted({d for d,_ in self.records})
        self.routes = self.cfg["routes"]
        self.visitors = [d for d in self.designs if d.startswith("tourist")]
        self.rescue = [d for d in self.designs if d.startswith("rescue")]
        self.buy = {d:self.p["body_CNY"]+self.p["infra_CNY_per_device"]+
                    self.p["battery_CNY_per_Wh"]*float(next(r["nominal_Wh"] for (k,_),r in self.records.items() if k==d))
                    for d in self.designs}
        annuity = sum((1+self.p["discount"])**-y for y in range(1,self.p["years"]+1))
        self.fixed = {d: self.buy[d]/annuity+self.p["staff_CNY_per_device_year"]+
                      self.p["maintenance_CNY_per_year"] for d in self.designs}

    def solve(self, req):
        gate = "certified" if req.strict else "conditional"
        seasons = {s:p for s,p in self.cfg["seasons"].items() if req.season is None or s==req.season}
        variables, value, benefit = list(self.designs), [-self.fixed[d] for d in self.designs], [0.]*len(self.designs)
        upper = [int(req.budget/self.buy[d]) for d in self.designs]
        for d in self.rescue:
            if not all(self.records[d,t][gate]=="True" for t in ("T0-rescue","T4-rescue")):
                upper[self.designs.index(d)] = 0
        for d in self.visitors:
            if req.only is not None and req.only!=d:
                upper[self.designs.index(d)] = 0
                continue
            routes = [self.records[d,r] for r in self.routes]
            hours = [float(r["cycle_h"]) if r[gate]=="True" else 0. for r in routes]
            for season, cfg in seasons.items():
                for mix in patterns(hours,self.p["open_h"],cfg["daily_demand"]):
                    variables.append((d,season,mix))
                    upper.append(int(req.budget/self.buy[d]))
                    value.append(cfg["days"]*sum(n*(self.p["rental_CNY"]-self.p["clean_CNY_per_service"]
                                      -float(r["electric_CNY"]))
                                      for n,r in zip(mix,routes)))
                    benefit.append(cfg["days"]*sum(n*float(r["saved_kJ"] or 0)
                                                   for n,r in zip(mix,routes))/1000)
        wear_start = len(variables)
        for design in self.visitors:
            variables.append(("wear",design))
            upper.append(np.inf)
            value.append(-1.)
            benefit.append(0.)
        matrix, lo, hi = [], [], []

        def constraint(row, low=-np.inf, high=np.inf):
            matrix.append(row); lo.append(low); hi.append(high)

        constraint([self.buy[v] if isinstance(v,str) else 0 for v in variables],high=req.budget)
        for d in self.visitors:
            nominal = float(self.records[d,self.routes[0]]["nominal_Wh"])
            initial_credit = nominal*self.p["battery_CNY_per_Wh"]/self.p["years"]
            wear = []
            for v in variables:
                if v==("wear",d):
                    wear.append(-1.)
                elif v==d:
                    wear.append(-initial_credit)
                elif isinstance(v,tuple) and len(v)==3 and v[0]==d:
                    wear.append(seasons[v[1]]["days"]*sum(n*float(self.records[d,r]["wear_provision_CNY"])
                                                          for n,r in zip(v[2],self.routes)))
                else:
                    wear.append(0.)
            constraint(wear,high=0.)
        constraint([1 if isinstance(v,str) and v in self.rescue else 0 for v in variables],
                   low=self.cfg["minimum_rescue_units"])
        if req.fleet_cap is not None:
            constraint([int(isinstance(v,str)) for v in variables],high=req.fleet_cap)
        for season,cfg in seasons.items():
            for d in self.visitors:
                constraint([-1 if v==d else 1 if isinstance(v,tuple) and v[:2]==(d,season) else 0
                            for v in variables],high=0)
            for i,demand in enumerate(cfg["daily_demand"]):
                constraint([v[2][i] if isinstance(v,tuple) and len(v)==3 and v[1]==season else 0 for v in variables],high=demand)
            constraint([sum(v[2]) if isinstance(v,tuple) and len(v)==3 and v[1]==season else 0 for v in variables],
                       low=req.fill*sum(cfg["daily_demand"]))
        constraint(benefit,low=req.benefit_mj)
        integrality = np.r_[np.ones(wear_start),np.zeros(len(variables)-wear_start)]
        options = {"time_limit":self.cfg["solver_time_limit_s"],"mip_rel_gap":1e-8}
        bounds = Bounds(0,upper)
        def solve_with(coef):
            return milp(-np.asarray(coef),integrality=integrality,bounds=bounds,
                        constraints=LinearConstraint(csc_array(matrix),lo,hi),options=options)
        solve_started = perf_counter()
        answer = solve_with(value if req.objective=="profit" else benefit)
        if req.objective=="benefit" and answer.status==0:
            # At the maximum benefit endpoint maximize profit as a secondary objective.
            constraint(benefit,low=-answer.fun-1e-8)
            answer=solve_with(value)
        out = dict(experiment=req.name,status={0:"optimal",1:"limit",2:"infeasible",3:"unbounded"}.get(answer.status,"error"),
                   budget_CNY=req.budget,minimum_fill=req.fill,minimum_benefit_MJ=req.benefit_mj,
                   strict=req.strict,only_design=req.only,season_scope=req.season,fleet_cap=req.fleet_cap,
                   objective=req.objective,net_CNY=None,benefit_MJ=None,total_units=None,rescue_units=None,
                   annual_service=None,annual_demand=sum(p["days"]*sum(p["daily_demand"]) for p in seasons.values()),
                   certified_safe_services=None,initial_CNY=None,annual_wear_reserve_CNY=None,
                   mip_gap=getattr(answer,"mip_gap",None),solve_elapsed_s=perf_counter()-solve_started,
                   conflict=None)
        if answer.status != 0:
            if req.strict and not any(upper[self.designs.index(d)] for d in self.rescue):
                out["conflict"]="No certified rescue design satisfies the mandatory readiness reserve."
                if req.fill > 0 and not any(self.records[d,r][gate]=="True" for d in self.visitors for r in self.routes):
                    out["conflict"]+=" No certified tourist route supports positive service."
            elif answer.status == 2:
                out["conflict"]="Budget, route capacity, service floor, rescue reserve or benefit floor conflict."
            return out,[],[]
        rounded = np.rint(answer.x[:wear_start])
        assert np.max(np.abs(answer.x[:wear_start]-rounded))<1e-5
        solved=np.r_[rounded, answer.x[wear_start:]]
        actual = np.array(matrix)@solved
        assert np.all(actual>=np.asarray(lo)-1e-6) and np.all(actual<=np.asarray(hi)+1e-6)
        fleet, allocations = [], []
        for v,n in zip(variables,rounded.astype(int)):
            if n==0:
                continue
            if isinstance(v,str):
                fleet.append(dict(experiment=req.name,design=v,units=n,unit_initial_CNY=self.buy[v],
                                  dedicated_rescue=v in self.rescue,joint_status="pass" if req.strict else "pending"))
            else:
                d,s,mix=v
                for i,k in enumerate(mix):
                    if k:
                        r=self.records[d,self.routes[i]]
                        allocations.append(dict(experiment=req.name,season=s,design=d,route=self.routes[i],
                            schedule_key="-".join(map(str,mix)),assigned_devices=n,services_daily=n*k,
                            services_annual=n*k*seasons[s]["days"],cycle_h=r["cycle_h"],
                            saved_kJ_per_service=r["saved_kJ"],joint_status=r["joint_status"]))
        service=sum(r["services_annual"] for r in allocations)
        out.update(net_CNY=float(np.dot(value,solved)),benefit_MJ=float(np.dot(benefit,solved)),
                   annual_wear_reserve_CNY=float(sum(solved[wear_start:])),
                   total_units=sum(r["units"] for r in fleet),rescue_units=sum(r["units"] for r in fleet if r["dedicated_rescue"]),
                   annual_service=service,certified_safe_services=sum(r["services_annual"] for r in allocations if r["joint_status"]=="pass"),
                   initial_CNY=sum(r["units"]*r["unit_initial_CNY"] for r in fleet))
        return out,fleet,allocations


def run(path):
    d=Deployment(path)
    cfg=d.cfg
    b,f=cfg["reference_budget_CNY"],cfg["reference_fill"]
    results, fleets, allocations, curve, tradeoff = [],[],[],[],[]

    def execute(req, target=None):
        row,n,q=d.solve(req)
        results.append(row);fleets.extend(n);allocations.extend(q)
        if target is not None:target.append(row)
        print(req.name,row["status"],row["total_units"],row["net_CNY"],flush=True)
        return row

    execute(Request("certified_admission",b,f,strict=True))
    execute(Request("reference_mix",b,f))
    for design in d.visitors:
        execute(Request(f"single_{design}",b,f,only=design))
    for budget in cfg["budgets_CNY"]:
        for fill in cfg["minimum_fill"]:
            execute(Request(f"budget_{budget}_fill_{fill}",budget,fill),curve)
    for cap in range(1,int(b/min(d.buy.values()))+1):
        execute(Request(f"fleet_cap_{cap}",b,f,fleet_cap=cap),curve)
    for season in cfg["seasons"]:
        execute(Request(f"season_{season}",b,f,season=season))
    endpoint=execute(Request("benefit_endpoint",b,f,objective="benefit"))
    if endpoint["status"]=="optimal":
        for frac in cfg["benefit_epsilon_fractions"]:
            execute(Request(f"epsilon_{frac:g}",b,f,benefit_mj=frac*endpoint["benefit_MJ"]-1e-8),tradeoff)
    write(path/"experiment_status.csv",results)
    write(path/"optimal_fleet_configuration.csv",fleets)
    write(path/"scenario_service_allocation.csv",allocations)
    write(path/"deployment_profit_curve.csv",curve)
    write(path/"deployment_tradeoff.csv",tradeoff)


if __name__=="__main__":
    run(Path(sys.argv[1]))
