"""Figures for the Q4.3 finite-grid comparison."""

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator
import numpy as np

from compare_joint_solvers import read

METHODS = ("S1", "S2", "S3", "S4", "J1")


def tourist_utility_figure(folder):
    """Show the tested grid, method endpoints and aligned search traces."""
    grid = [r for r in read(folder/"utility_surface.csv") if r["person"] == "tourist"]
    path = [r for r in read(folder/"search_path.csv") if r["person"] == "tourist"]
    results = {(r["method"], r["regime"]): r for r in read(folder/"optimization_comparison.csv")
               if r["person"] == "tourist"}
    costs = [r for r in read(folder/"computational_cost.csv") if r["person"] == "tourist"]
    queries = {(r["method"], r["regime"]): int(r["unique_grid_queries"]) for r in costs}
    budgets = {int(r["budget"]) for r in costs if r["regime"] == "equal_budget"}
    if len(budgets) != 1:
        raise ValueError("Expected one common query cap")
    budget = budgets.pop()
    masses = sorted({float(r["mass_kg"]) for r in grid})
    policies = sorted({r["strategy"] for r in grid})
    table = {(float(r["mass_kg"]), r["strategy"]): float(r["J"]) if r["J"] else np.nan for r in grid}
    data = np.array([[table[m, policy] for m in masses] for policy in policies])
    best = float(np.nanmax(data))

    ink, teal, amber, gray = "#213447", "#146F73", "#A45319", "#647383"
    fig = plt.figure(figsize=(12.8, 7.8), facecolor="white")
    outer = fig.add_gridspec(2, 1, left=.081, right=.971, bottom=.145, top=.823,
                            height_ratios=(1.24, 1), hspace=.68)
    header = outer[0].subgridspec(1, 2, width_ratios=(1.22, 1), wspace=.28)
    matrix = fig.add_subplot(header[0])
    scorecard = fig.add_subplot(header[1])
    fig.text(.081, .946, "Tourist utility and search performance",
             fontsize=25, fontweight="bold", color=ink)
    fig.text(.082, .899, f"{data.size} tested settings  ·  {np.isfinite(data).sum()} eligible  ·  "
             f"finite-grid maximum J = {best:.4f}", fontsize=11, color=gray)

    cmap = LinearSegmentedColormap.from_list("utility_teal", ["#F0F8F7", "#8DC3BE", "#145E65"])
    cmap.set_bad("#F1F3F5")
    image = matrix.imshow(data, vmin=0, vmax=1, cmap=cmap, aspect="auto", interpolation="none")
    for (r, c), value in np.ndenumerate(data):
        valid = np.isfinite(value)
        matrix.text(c, r, f"{value:.3f}" if valid else "×", ha="center", va="center",
                    fontsize=10, color=ink if valid else "#89939E")
        if valid and np.isclose(value, best, rtol=0, atol=1e-12):
            matrix.add_patch(Rectangle((c-.46, r-.46), .92, .92, fill=False,
                                       linewidth=2, edgecolor=amber))
    matrix.set(title="A   Utility by tested setting", xlabel="Battery mass setting (kg)",
               xticks=range(len(masses)), xticklabels=[f"{m:g}" for m in masses],
               yticks=range(len(policies)), yticklabels=[s.capitalize() for s in policies])
    matrix.title.set_ha("left")
    matrix.title.set_position((0, 1.03))
    matrix.tick_params(axis="both", length=0, labelsize=10)
    matrix.set_xticks(np.arange(len(masses)+1)-.5, minor=True)
    matrix.set_yticks(np.arange(len(policies)+1)-.5, minor=True)
    matrix.grid(which="minor", color="white", linewidth=2)
    matrix.tick_params(which="minor", bottom=False, left=False)
    for spine in matrix.spines.values():
        spine.set_visible(False)
    colorbar=fig.colorbar(image, ax=matrix, fraction=.042, pad=.025, ticks=(0,.5,1))
    colorbar.set_label("J", rotation=0, labelpad=8)
    colorbar.outline.set_visible(False)

    scorecard.set_axis_off()
    scorecard.set_title("B   Method outcomes", loc="left", pad=12)
    columns = (.04, .43, .69, .94)
    for x, label, color in zip(columns, ("Method", f"J at {budget} queries", "J at finish", "Full queries"),
                               (ink, amber, teal, gray)):
        scorecard.text(x, .91, label, ha="left" if x==columns[0] else "right",
                       va="center", color=color, fontsize=10, fontweight="bold")
    for i, method in enumerate(METHODS):
        y = .76-i*.156
        if i%2 == 0:
            scorecard.add_patch(Rectangle((0,y-.065),1,.13,facecolor="#F3F6F7",edgecolor="none"))
        limited = float(results[method,"equal_budget"]["J"])
        full = float(results[method,"full_search"]["J"])
        scorecard.text(columns[0],y,method,va="center",fontsize=11,color=ink,fontweight="bold")
        scorecard.text(columns[1],y,f"{limited:.4f}",ha="right",va="center",fontsize=11,color=ink, family="monospace")
        scorecard.text(columns[2],y,f"{full:.4f}",ha="right",va="center",fontsize=11,color=teal,
                       fontweight="bold" if np.isclose(full,best,rtol=0,atol=1e-12) else "normal",
                       family="monospace")
        scorecard.text(columns[3],y,str(queries[method,"full_search"]),ha="right",va="center",
                       fontsize=11,color=gray,family="monospace")
    scorecard.set(xlim=(0,1),ylim=(0,1))

    fig.text(.081,.44,"C   Best utility found per method",fontsize=14,fontweight="bold",color=ink)
    faceted = outer[1].subgridspec(1, len(METHODS), wspace=.16)
    longest = max(int(r["step"]) for r in path)
    axes = []
    for i, method in enumerate(METHODS):
        ax = fig.add_subplot(faceted[i], sharey=axes[0] if axes else None)
        axes.append(ax)
        ax.axvspan(budget, longest+.8, color="#F2F6F7", zorder=0)
        ax.axhline(best,color="#8D9BA7",linewidth=1,linestyle=":",zorder=1)
        for regime, color, style, marker in (("full_search",teal,"-","o"),("equal_budget",amber,"--","s")):
            series=sorted((r for r in path if r["regime"]==regime and r["method"]==method),
                          key=lambda r:int(r["step"]))
            x=[int(r["step"]) for r in series]
            y=[float(r["incumbent_utility"]) if r["incumbent_utility"] else np.nan for r in series]
            ax.step(x,y,where="post",color=color,linestyle=style,linewidth=2)
            if y and np.isfinite(y[-1]):
                ax.scatter(x[-1],y[-1],marker=marker,s=27,facecolor="white",edgecolor=color,zorder=5)
        ax.set(title=method,xlim=(.4,longest+.8),ylim=(.07,best+.058),xticks=(1,budget,20,longest),
               yticks=(.1,.3,.5,.65))
        ax.grid(axis="y",color="#E6EBEF",linewidth=.8)
        ax.set_axisbelow(True)
        ax.tick_params(labelleft=i==0,labelsize=9)
    axes[0].set_ylabel("Incumbent J",fontsize=11)
    fig.text(.525,.085,"Distinct grid queries",ha="center",fontsize=11,color=ink)
    fig.legend(handles=[
        Line2D([],[],color=teal,label="Full search"),
        Line2D([],[],color=amber,linestyle="--",label=f"Equal budget ({budget} queries)"),
        Line2D([],[],color="#8D9BA7",linestyle=":",label="Grid maximum"),
    ],loc="lower right",bbox_to_anchor=(.975,.021),ncol=3,fontsize=9,frameon=False)
    fig.text(.081,.033,"×  Excluded setting     Orange outline  Highest grid utility",fontsize=9,color=gray)
    return fig

def main(folder):
    figures = folder/"figures"
    figures.mkdir()
    for person in ("tourist", "rescue"):
        def load(name):
            return [r for r in read(folder/f"{name}.csv") if r["person"] == person]

        def export(fig, name):
            fig.suptitle(person.title())
            fig.tight_layout()
            for ext in ("svg", "pdf", "png"):
                fig.savefig(figures/f"{person}-{name}.{ext}", dpi=300)
            plt.close(fig)

        comparison = load("optimization_comparison")
        costs = load("computational_cost")
        for rows, field, label, name in (
                (comparison, "J", "Utility J", "performance"),
                (costs, "unique_grid_queries", "Distinct grid queries", "computational-cost")):
            fig, ax = plt.subplots(figsize=(7, 4))
            for index, regime in enumerate(("equal_budget", "full_search")):
                data = {r["method"]: r[field] for r in rows if r["regime"] == regime}
                x = np.arange(len(METHODS))+(index-.5)*.36
                y = [float(data[m]) if data[m] else np.nan for m in METHODS]
                ax.bar(x,y,.34,label=regime.replace("_"," "))
                for xpos, ypos in zip(x,y):
                    if not np.isfinite(ypos):
                        ax.text(xpos, 0., "NA", ha="center", fontsize=8)
            ax.set(xticks=range(len(METHODS)), xticklabels=METHODS, ylabel=label)
            ax.legend()
            export(fig,name)

        if person == "tourist":
            figure = tourist_utility_figure(folder)
            for ext in ("svg", "pdf", "png"):
                figure.savefig(figures/f"{person}-surface-and-search.{ext}", dpi=300)
            plt.close(figure)
        else:
            export(rescue_utility_figure(load),"surface-and-search")

        fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
        initials = load("initialization_sensitivity")
        for ax, regime in zip(axes, ("equal_budget", "full_search")):
            for index, method in enumerate(("S1","S2","S3")):
                data = [r for r in initials if r["regime"]==regime and r["method"]==method]
                selected = [float(r["J"]) for r in data if r["J"]]
                offsets = np.linspace(-.23,.23,len(selected))
                ax.scatter(index+offsets, selected, s=15)
                ax.annotate(f"{len(data)-len(selected)} NA", (index,-.035), ha="center", fontsize=8)
            ax.set(xticks=range(3), xticklabels=("S1","S2","S3"), ylim=(-.06,1.03),
                   title=regime.replace("_"," "), ylabel="Utility J")
        export(fig,"initialization")


def rescue_utility_figure(load):
    data = load("utility_surface")
    masses = sorted({float(r["mass_kg"]) for r in data})
    policies = sorted({r["strategy"] for r in data})
    table = {(float(r["mass_kg"]),r["strategy"]):float(r["J"]) if r["J"] else np.nan for r in data}
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    mesh = np.asarray(masses)
    mids = (mesh[:-1] + mesh[1:]) / 2
    edges = np.r_[mesh[0] - (mids[0] - mesh[0]), mids, mesh[-1] + (mesh[-1] - mids[-1])]
    cmap = plt.colormaps["Blues"].copy()
    cmap.set_bad("#dce1e5")
    image = axes[0].pcolormesh(edges, np.arange(len(policies)+1)-.5,
                               [[table[m,s] for m in masses] for s in policies],
                               vmin=0, vmax=1, cmap=cmap)
    axes[0].set(xticks=masses, xticklabels=[f"{m:g}" for m in masses], yticks=range(len(policies)),
                yticklabels=policies, xlabel="Tested battery mass (kg)", title="Grid utility (gray: excluded)")
    axes[0].tick_params(axis="x", labelrotation=90, labelsize=10)
    fig.colorbar(image, ax=axes[0], label="J")
    path = load("search_path")
    for method in METHODS:
        series = [r for r in path if r["regime"]=="full_search" and r["method"]==method]
        axes[1].step([int(r["step"]) for r in series],
                     [float(r["incumbent_utility"]) if r["incumbent_utility"] else np.nan for r in series],
                     where="post", label=method)
    axes[1].set(xlabel="Distinct grid queries", ylabel="Incumbent J", title="Full-budget search paths")
    axes[1].legend(fontsize=9, ncol=2)
    return fig


if __name__ == "__main__":
    main(Path(sys.argv[1]))
