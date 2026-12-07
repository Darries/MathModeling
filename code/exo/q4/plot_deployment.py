"""Five Q4.5 result figures, with infeasible cases shown explicitly."""

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

from lifecycle_economics import read


def main(path):
    figures=path/"figures"
    figures.mkdir()
    cfg=json.loads((path/"deployment.json").read_text())
    results=read(path/"experiment_status.csv")
    fleet=read(path/"optimal_fleet_configuration.csv")
    allocated=read(path/"scenario_service_allocation.csv")

    def save(fig,name):
        fig.tight_layout()
        for ext in ("svg","pdf","png"):
            fig.savefig(figures/f"{name}.{ext}",dpi=220)
        plt.close(fig)

    def sequence(ax,rows,x,y,label):
        optimal=[r for r in rows if r["status"]=="optimal"]
        bad=[r for r in rows if r["status"]!="optimal"]
        ax.plot([float(r[x]) for r in optimal],[float(r[y]) for r in optimal],"o-",label=label)
        for r in bad:
            ax.annotate("NA",(float(r[x]),.03),xycoords=ax.get_xaxis_transform(),ha="center",fontsize=8)

    fig,ax=plt.subplots(figsize=(7,4))
    curve=[r for r in results if r["experiment"].startswith("fleet_cap_")]
    sequence(ax,curve,"fleet_cap","net_CNY","Conditional optimum")
    ax.set(xlabel="Upper bound on acquired units (including rescue)",ylabel="Annual net benefit (CNY)")
    ax.legend()
    save(fig,"fleet-profit")

    fig,ax=plt.subplots(figsize=(9,4))
    names=["reference_mix","benefit_endpoint"]+[r["experiment"] for r in results
          if r["experiment"].startswith("single_")]
    designs=sorted({r["design"] for r in fleet})
    bottom=np.zeros(len(names))
    for design in designs:
        y=[sum(int(r["units"]) for r in fleet if (r["experiment"],r["design"])==(name,design))
           for name in names]
        ax.bar(range(len(names)),y,bottom=bottom,label=design)
        bottom+=np.array(y)
    ax.set(xticks=range(len(names)),xticklabels=[x.replace("single_tourist-","single ") for x in names],
           ylabel="Acquired units")
    ax.tick_params(axis="x",labelrotation=18)
    ax.legend(fontsize=7,ncol=2)
    save(fig,"fleet-composition")

    fig,ax=plt.subplots(figsize=(7,4))
    for fill in cfg["minimum_fill"]:
        rows=[r for r in results if r["experiment"].startswith("budget_") and float(r["minimum_fill"])==fill]
        sequence(ax,rows,"budget_CNY","annual_service",f"Minimum daily fill {fill:.0%}")
    ax.set(xlabel="Procurement budget (CNY)",ylabel="Conditional services/year")
    ax.legend()
    save(fig,"budget-service")

    fig,ax=plt.subplots(figsize=(7,4))
    epsilon=read(path/"deployment_tradeoff.csv")
    sequence(ax,epsilon,"benefit_MJ","net_CNY","Feasible epsilon solutions")
    ax.set(xlabel="Annual metabolic savings (MJ)",ylabel="Annual net benefit (CNY)")
    ax.legend()
    save(fig,"profit-physical-benefit")

    fig,axes=plt.subplots(1,3,figsize=(12,4),sharey=True)
    for ax,(season,parameters) in zip(axes,cfg["seasons"].items()):
        x=np.arange(len(cfg["routes"]))
        service=[sum(int(r["services_daily"]) for r in allocated
                     if (r["experiment"],r["season"],r["route"])==("reference_mix",season,route))
                 for route in cfg["routes"]]
        ax.bar(x-.17,parameters["daily_demand"],.34,label="Demand")
        ax.bar(x+.17,service,.34,label="Served")
        ax.set(xticks=x,xticklabels=cfg["routes"],title=season.replace("_"," "),ylabel="Daily services")
        ax.tick_params(axis="x",labelrotation=35)
    axes[-1].legend()
    save(fig,"season-route-allocation")


if __name__=="__main__":
    main(Path(sys.argv[1]))
