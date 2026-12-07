"""Charts for Q4.4 using exported results only."""

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import StrMethodFormatter

from lifecycle_economics import read


def lifecycle_cost_figure(rows):
    """Show cost components at 75 percent utilization in the reference scenario."""
    lifecycle = [r for r in rows if r["scenario"] == "reference" and float(r["utilization"]) == .75]
    components = (
        ("body", "Device body", "#2E5D87"),
        ("infrastructure", "Infrastructure", "#9DB9D3"),
        ("initial_battery", "Initial battery", "#187D80"),
        ("replacement", "Battery replacements", "#84C7C1"),
        ("electricity", "Electricity", "#CC934D"),
        ("cleaning", "Cleaning", "#BCA5C2"),
        ("maintenance", "Maintenance", "#92759D"),
        ("staff", "Staff", "#61536C"),
    )
    labels = [r["design"].replace("tourist-", "Tourist · ").replace("rescue-", "Rescue · ")
              .replace("-", " kg · ", 1) for r in lifecycle]
    fig, ax = plt.subplots(figsize=(10.3, 5.1), layout="constrained")
    left = [0.] * len(labels)
    for key, label, color in components:
        values = [float(r[f"{key}_annual_CNY"]) for r in lifecycle]
        ax.barh(labels, values, left=left, label=label, color=color, height=.60,
                edgecolor="white", linewidth=.65)
        left = [a+b for a,b in zip(left, values)]
    for y, total in enumerate(left):
        ax.annotate(f"{total:,.0f}", (total,y), xytext=(6,0), textcoords="offset points",
                    va="center", fontsize=10, color="#213447")
    ax.set(xlabel="Equivalent annual cost (CNY/device)", xlim=(0, max(left)*1.14),
           title="Annual cost composition at 75% utilization")
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.invert_yaxis()
    ax.grid(axis="x", color="#E6EBEF", linewidth=.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(.5,-.19), fontsize=9, ncol=4)
    return fig


def main(folder):
    figures = folder/"figures"
    figures.mkdir()

    def save(fig, name):
        if fig.get_layout_engine() is None:
            fig.tight_layout()
        for ext in ("svg","pdf","png"):
            fig.savefig(figures/f"{name}.{ext}",dpi=300)
        plt.close(fig)

    save(lifecycle_cost_figure(read(folder/"life_cycle_costs.csv")),"lifecycle-cost-components")

    comparison = read(folder/"cost_benefit_comparison.csv")
    fig, axes = plt.subplots(1,2,figsize=(11,4))
    for ax,person in zip(axes,("tourist","rescue")):
        rows = [r for r in comparison if r["person"]==person and r["scenario"]=="reference"
                and float(r["utilization_setting"])==.75]
        for row in rows:
            x,y = float(row["annual_cost_CNY"]),float(row["annual_savings_kJ"])/1000
            ax.scatter(x,y,marker="o" if row["cost_benefit_nondominated"]=="True" else "x")
            ax.annotate(row["roles"],(x,y),xytext=(4,5),textcoords="offset points",fontsize=8)
        ax.margins(.2)
        ax.set(title=person.title(),xlabel="Annual cost (CNY/device)",ylabel="Metabolic savings (MJ/year)")
    save(fig,"cost-physical-benefit")

    fig, ax = plt.subplots(figsize=(8,4))
    be = read(folder/"break_even_analysis.csv")
    for design in sorted({r["design"] for r in be if r["price_CNY"] and r["scenario"]=="reference"}):
        rows = [r for r in be if r["design"]==design and r["scenario"]=="reference" and r["price_CNY"]]
        ax.plot([100*float(r["utilization"]) for r in rows],[float(r["price_CNY"]) for r in rows],
                marker="o",label=design)
    ax.set(xlabel="Utilization setting (%)",ylabel="Break-even rent (CNY/service)",title="Tourist rental, reference scenario")
    ax.legend(fontsize=8)
    save(fig,"break-even")

    fig, ax = plt.subplots(figsize=(8,4))
    rows = [r for r in read(folder/"economic_sensitivity.csv") if r["design"]=="tourist-1.6875-early"]
    for label, marker in (("low_cost","o"),("high_cost","s")):
        vals = [r for r in rows if r["scenario"]==label]
        ax.scatter([r["parameter"] for r in vals],[float(r["cost_delta_CNY"]) for r in vals],
                   marker=marker,label=label.replace("_"," "))
    ax.axhline(0,color="#6e7780",linewidth=1)
    ax.set(ylabel="Change in annual cost (CNY/device)",title="Tourist light design, one-at-a-time assumptions")
    ax.legend()
    save(fig,"economic-sensitivity")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
