"""Figures from the Q4.6 exports."""

from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator, PercentFormatter, StrMethodFormatter
import numpy as np
from lifecycle_economics import read


CHARGING_COLORS = {"whole": "#2E5D87", "swap": "#16777B"}
CHARGING_LABELS = {"whole": "Whole-device charging", "swap": "Battery swapping"}


def charging_comparison_figure(rows):
    """Use the same charging-mode colors as the independent holdout figure."""
    designs = sorted({r["design"] for r in rows})
    positions = np.arange(len(designs))
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6), layout="constrained")
    fig.suptitle("Charging and swapping in the reference scenario", fontweight="bold")
    for i, mode in enumerate(("whole", "swap")):
        selected = [next(r for r in rows if r["design"] == d and r["mode"] == mode) for d in designs]
        for ax, key, scale, title, label in zip(
                axes, ("annual_services", "annual_net_CNY"), (1, 1000),
                ("A   Service volume", "B   Net benefit"), ("Services per year", "Thousand CNY per year")):
            values = [float(r[key])/scale for r in selected]
            bars = ax.bar(positions+(i-.5)*.34, values, .31, label=CHARGING_LABELS[mode],
                          color=CHARGING_COLORS[mode], hatch="" if mode=="whole" else "//",
                          edgecolor="#F1F6F7", linewidth=.6)
            ax.bar_label(bars, labels=[f"{v:,.0f}" if scale==1 else f"{v:.1f}" for v in values],
                         padding=3, fontsize=9, color="#213447")
            ax.set(title=title, ylabel=label, xlabel="Battery mass and assist policy",
                   xticks=positions, xticklabels=[d.removeprefix("tourist-").replace("-", " kg · ", 1)
                                                  for d in designs])
            ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
            ax.grid(axis="y", color="#E6EBEF", linewidth=.8)
            ax.set_axisbelow(True)
    for ax in axes:
        ax.set_ylim(0, max(p.get_height() for p in ax.patches)*1.15)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=10, frameon=False)
    fig.get_layout_engine().set(rect=(0,.08,1,.92))
    return fig


def robustness_figure(rows):
    """Compare every tested design without hiding coincident service rates."""
    scenarios = (("lighter_mixed", "Lighter mixed terrain"), ("loaded_steeper", "Loaded, steeper terrain"))
    modes = ("whole", "swap")
    colors = CHARGING_COLORS
    markers = {"whole": "o", "swap": "s"}
    ink, gray = "#213447", "#647383"
    rows_by_key = {(r["label"], r["design"], r["mode"]): r for r in rows}
    designs = sorted({r["design"] for r in rows})
    if len(rows_by_key) != len(rows) or len(rows) != len(scenarios)*len(modes)*len(designs):
        raise ValueError("Expected one result per scenario, design and charging mode")
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5), gridspec_kw={"width_ratios": (1, 1.7)})
    fig.subplots_adjust(left=.105, right=.955, bottom=.17, top=.77, hspace=.64, wspace=.56)
    fig.text(.105,.937,"Robustness under independent holdouts",fontsize=25,fontweight="bold",color=ink)
    fig.text(.105,.89,"Tourist service performance under two simulated terrain and workload scenarios",
             fontsize=11,color=gray)
    fig.text(.105,.817,"A   Demand served",fontsize=14,fontweight="bold",color=ink)
    fig.text(axes[0,1].get_position().x0,.817,"B   Annual net benefit by design",
             fontsize=14,fontweight="bold",color=ink)
    profits = [float(r["annual_net_CNY"])/1000 for r in rows]
    profit_limits = (min(profits)-6, max(profits)+6)
    for index, ((scenario, title), (service, net)) in enumerate(zip(scenarios, axes)):
        selected = [r for r in rows if r["label"] == scenario]
        tasks = {(int(r["completed_tasks"]), int(r["tested_tasks"])) for r in selected}
        if len(tasks) != 1:
            raise ValueError("Scenario task count must be consistent across designs")
        completed, tested = tasks.pop()
        service.set_title(f"{title}  ·  {completed}/{tested} tasks completed", loc="left",
                          color=ink, pad=10, fontsize=11)
        for i, mode in enumerate(modes):
            rates = {float(r["fill"]) for r in selected if r["mode"] == mode}
            if len(rates) != 1:
                raise ValueError("A common service bar requires one rate per mode and scenario")
            rate = 100*rates.pop()
            service.barh(i, rate, height=.46, color=colors[mode])
            service.text(rate-2,i,f"{rate:.1f}%",ha="right",va="center",color="white",
                         fontweight="bold",fontsize=10)
        service.set(xlim=(0,100),ylim=(1.65,-.65),yticks=(0,1),yticklabels=("Whole","Swap"))
        service.xaxis.set_major_locator(MultipleLocator(25))
        service.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        service.tick_params(axis="y",length=0)

        for i, design in enumerate(designs):
            whole, swap = [float(rows_by_key[scenario,design,mode]["annual_net_CNY"])/1000 for mode in modes]
            net.plot([whole,swap],[i,i],color="#AAB7C2",linewidth=1.4,zorder=2)
            for mode, value, shift, align in (("whole",whole,-7,"right"),("swap",swap,7,"left")):
                color=colors[mode]
                net.scatter(value,i,marker=markers[mode],color=color,edgecolor="white",
                            linewidth=.8,s=51,zorder=3)
                net.annotate(f"{value:.2f}",(value,i),xytext=(shift,0),textcoords="offset points",
                             ha=align,va="center",fontsize=9,color=ink)
        net.set(xlim=profit_limits,ylim=(len(designs)-.5,-.5),yticks=range(len(designs)),
                yticklabels=[d.removeprefix("tourist-").replace("-", " kg · ", 1) for d in designs])
        net.xaxis.set_major_locator(MultipleLocator(10))
        net.tick_params(axis="y",length=0)
        if index == len(scenarios)-1:
            service.set_xlabel("Share of demand served")
            net.set_xlabel("Annual net benefit (thousand CNY)")
        for ax in (service,net):
            ax.spines[["left","top","right"]].set_visible(False)
            ax.spines["bottom"].set_color("#AAB7C2")
            ax.grid(axis="x",color="#E6EBEF",linewidth=.8)
            ax.set_axisbelow(True)
    fig.legend(handles=[
        Line2D([],[],marker=markers[mode],color=colors[mode],linestyle="none",markersize=7,label=label)
        for mode,label in CHARGING_LABELS.items()
    ],loc="lower center",bbox_to_anchor=(.53,.061),ncol=2,fontsize=10,frameon=False)
    fig.text(.105,.027,"Task counts describe the simulated holdouts. Joint safety remains pending.",
             color=gray,fontsize=9)
    return fig


def run(path):
    out=path/"figures"
    out.mkdir()
    ref=read(path/"charging_vs_swapping.csv")
    robust=read(path/"robustness_results.csv")

    def save(fig,name):
        if fig.get_layout_engine() is None:
            fig.tight_layout()
        for ext in ("svg","pdf","png"):
            fig.savefig(out/f"{name}.{ext}",dpi=300)
        plt.close(fig)

    save(charging_comparison_figure(ref),"charge-vs-swap")

    fig,axes=plt.subplots(1,2,figsize=(12,5))
    for index,(ax,file,k,title) in enumerate(zip(axes,("physical_sensitivity","economic_sensitivity"),
                            ("arrival_Wh","annual_net_CNY"),("T4 battery at stop (Wh)","Annual net (CNY)"))):
        rows=read(path/f"{file}.csv")
        names=list(dict.fromkeys(r["parameter"] for r in rows if r["parameter"]!="base"))
        for j,name in enumerate(names):
            rs=[r for r in rows if r["parameter"]==name and r[k]!=""]
            values=[float(r[k]) for r in rs]
            if values:
                ax.plot(values,[j]*len(values),"o-")
            if index==0:
                for r,v in zip(rs,values):
                    if r["valid"]!="True":
                        ax.scatter(v,j,marker="x",s=75,color="#a7442c",zorder=5)
        ax.set(yticks=range(len(names)),yticklabels=names,xlabel=title,title="One factor at a time")
    save(fig,"parameter-sensitivity")

    fig,ax=plt.subplots(figsize=(8,3.5))
    names=("reference","lighter_mixed","loaded_steeper")
    for i,name in enumerate(names):
        for j,mode in enumerate(("whole","swap")):
            rows=[r for r in ref+robust if (r["label"],r["mode"])==(name,mode)]
            winner=max(rows,key=lambda r:float(r["annual_net_CNY"]))
            label=winner["design"].removeprefix("tourist-")+"\n"+winner["tourist_units"]+" units"
            ax.text(i,j,label,ha="center",va="center",
                    bbox={"facecolor":"#e5edf4","edgecolor":"none","pad":8})
    ax.set(xlim=(-.5,2.5),ylim=(-.5,1.5),xticks=range(3),xticklabels=names,
           yticks=(0,1),yticklabels=("whole","swap"),title="Best design under each tested operating scenario")
    save(fig,"design-selection")

    fig=robustness_figure(robust)
    for ext in ("svg","pdf","png"):
        fig.savefig(out/f"robustness.{ext}",dpi=300)
    plt.close(fig)


if __name__=="__main__":
    run(Path(sys.argv[1]))
