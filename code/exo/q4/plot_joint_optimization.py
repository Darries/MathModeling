"""Produce Q4.2 figures from its exported files."""

import csv
from collections import defaultdict
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
import numpy as np


def read(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def strategy_response(rows):
    strategies = sorted({r["strategy"] for r in rows})
    masses = np.array(sorted({float(r["mass_kg"]) for r in rows}))
    table = {(r["strategy"], float(r["mass_kg"])): r["saving_pct"] for r in rows}
    data = np.array([[float(table[s, m]) if table[s, m] else np.nan for m in masses] for s in strategies])
    mids = (masses[:-1]+masses[1:])/2
    edges = np.r_[masses[0]-(mids[0]-masses[0]), mids, masses[-1]+(masses[-1]-mids[-1])]
    fig, ax = plt.subplots(figsize=(8, 4))
    cmap = plt.colormaps["viridis"].copy()
    cmap.set_bad("#dce1e5")
    colors = ax.pcolormesh(edges, np.arange(len(strategies)+1)-.5, data, cmap=cmap)
    ax.set(xticks=masses, xticklabels=[f"{m:g}" for m in masses], yticks=range(len(strategies)),
           yticklabels=strategies, xlabel="Tested battery mass (kg)",
           title="Fixed-route savings at discrete settings (gray: excluded)")
    ax.tick_params(axis="x", labelrotation=30)
    ax.invert_yaxis()
    fig.colorbar(colors, ax=ax, label="Minimum savings (%)")
    return fig


def diagnose_front(folder):
    """Show the unchanged grid in two projections and expose coincident outcomes."""
    rows = read(folder/"joint_search_results.csv")
    eligible = [r for r in rows if r["conditional_feasible"] == "True"]
    front = {(r["mass_kg"], r["strategy"]) for r in read(folder/"pareto_front.csv")}
    groups = defaultdict(list)
    for r in eligible:
        key = (round(float(r["height_m"]), 2), round(float(r["saving_pct"]), 4),
               round(float(r["reserve_exposure"]), 6))
        groups[key].append((r["mass_kg"], r["strategy"]))
    with (folder/"pareto_display_groups.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("ascent_m", "saving_pct", "reserve_exposure", "count", "front_count", "designs"))
        for key, designs in sorted(groups.items()):
            writer.writerow((*key, len(designs), sum(k in front for k in designs),
                             "; ".join(f"{m} kg {s}" for m, s in designs)))

    # Team palette blues, with a dark orange outline and gray print-safe exclusions.
    front_blue = "#2E5D87"
    eligible_blue = "#4F93C2"
    other_orange = "#A64A19"
    excluded_fill, excluded_edge = "#EBEFF3", "#687783"
    fig, axes = plt.subplots(1, 3, figsize=(14.6, 5.2), layout="constrained")
    for ax, col, multiplier, title, x_label in (
            (axes[0], 0, 1, "A  Ascent and savings", "Minimum first-limit ascent (m)"),
            (axes[1], 2, 100, "B  Battery use and savings", "Maximum arrival battery used (%)")):
        projected = defaultdict(list)
        for key, designs in groups.items():
            projected[key[col]*multiplier, key[1]].extend(designs)
        for (x, y), designs in sorted(projected.items()):
            front_count = sum(design in front for design in designs)
            if front_count:
                ax.scatter(x, y, s=38, marker="o", facecolors=front_blue, edgecolors="white", linewidths=.7, zorder=4)
            if front_count < len(designs):
                ax.scatter(x, y, s=96 if front_count else 38, marker="s", facecolors="none",
                           edgecolors=other_orange, linewidths=1.3, zorder=5)
            if len(designs) > 1:
                ax.annotate(f"×{len(designs)}", (x, y), xytext=(7, 7),
                            textcoords="offset points", fontsize=9, color="#4D4D4D")
        ax.set(title=title, xlabel=x_label)
        ax.margins(x=.12, y=.12)
        ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}" if col == 0 else "{x:g}"))
        if min(y for _, y in projected) < 0 < max(y for _, y in projected):
            ax.axhline(0, color=excluded_edge, linewidth=.8, linestyle=":", zorder=0)
    axes[0].set_ylabel("Minimum fixed-route savings (%)")
    axes[1].sharey(axes[0])
    masses = sorted({float(r["mass_kg"]) for r in rows})
    totals = [sum(float(r["mass_kg"]) == mass for r in rows) for mass in masses]
    passed = [sum(float(r["mass_kg"]) == mass for r in eligible) for mass in masses]
    positions = np.arange(len(masses))
    axes[2].bar(positions, passed, color=eligible_blue, edgecolor=front_blue, linewidth=.65, width=.62)
    axes[2].bar(positions, np.asarray(totals)-passed, bottom=passed, color=excluded_fill,
                edgecolor=excluded_edge, linewidth=.65, hatch="//", width=.62)
    axes[2].set(title="C  Checkpoint screening", xlabel="Battery mass setting (kg)", ylabel="Design count",
                xticks=positions, xticklabels=[f"{m:g}" for m in masses], ylim=(0, max(totals)+.25))
    axes[2].yaxis.set_major_locator(MaxNLocator(integer=True))
    axes[2].tick_params(axis="x", labelrotation=35)
    for ax in axes:
        ax.grid(axis="y", alpha=.15)
        ax.set_axisbelow(True)
    fig.suptitle(f"{folder.name.title()} conditional Pareto front", x=.02, ha="left", fontweight="bold")
    fig.text(.02,.897,f"{len(rows)} tested  ·  {len(eligible)} eligible for comparison  ·  "
             f"{len(front)} on the three-objective front", color="#4D4D4D", fontsize=11)
    fig.legend(handles=[
        Line2D([], [], marker="o", linestyle="none", color=front_blue, label="Pareto member (A–B)"),
        Line2D([], [], marker="s", linestyle="none", color=other_orange, markerfacecolor="none",
               label="Other eligible design (A–B)"),
        Patch(facecolor=eligible_blue, edgecolor=front_blue, label="Eligible (C)"),
        Patch(facecolor=excluded_fill, edgecolor=excluded_edge, hatch="//", label="Excluded (C)"),
    ], loc="lower center", bbox_to_anchor=(.5,.045), ncol=4, fontsize=10)
    fig.text(.5,.015,"×n counts designs at the same projected coordinates (display precision). "
             "Joint safety is pending.", ha="center", fontsize=10, color="#4D4D4D")
    fig.get_layout_engine().set(rect=(0,.14,1,.74))
    for extension in ("svg", "pdf", "png"):
        target = folder/"figures"/f"pareto-diagnostic.{extension}"
        with target.open("xb") as file:
            fig.savefig(file, format=extension, dpi=300)
    plt.close(fig)


def main(folder):
    rows = read(folder/"joint_search_results.csv")
    pareto = read(folder/"pareto_front.csv")
    progress = read(folder/"optimization_convergence.csv")
    figures = folder/"figures"
    figures.mkdir(exist_ok=False)
    strategies = sorted({r["strategy"] for r in rows})
    masses = sorted({float(r["mass_kg"]) for r in rows})

    def output(fig, name):
        fig.tight_layout()
        for extension in ("svg", "pdf", "png"):
            fig.savefig(figures/f"{name}.{extension}", dpi=240)
        plt.close(fig)

    for field, name, ylabel in (
            ("height_m", "mass-ascent", "Minimum first-limit ascent (m)"),
            ("saving_pct", "mass-savings", "Minimum fixed-route savings (%)")):
        fig, ax = plt.subplots(figsize=(7, 4))
        for strategy in strategies:
            selection = sorted((r for r in rows if r["strategy"] == strategy), key=lambda r: float(r["mass_kg"]))
            ax.plot([float(r["mass_kg"]) for r in selection],
                    [float(r[field]) if r[field] else np.nan for r in selection],
                    marker="o", label=strategy)
        ax.set(xlabel="Battery mass (kg)", ylabel=ylabel, title=folder.name.title())
        ax.legend()
        output(fig, name)

    output(strategy_response(rows), "strategy-response")

    fig, ax = plt.subplots(figsize=(7, 4))
    eligible = [r for r in rows if r["conditional_feasible"] == "True"]
    if eligible:
        plot = ax.scatter([float(r["height_m"]) for r in eligible], [float(r["saving_pct"]) for r in eligible],
                          c=[float(r["reserve_exposure"]) for r in eligible], cmap="viridis")
        fig.colorbar(plot, ax=ax, label="Worst arrival battery fraction used")
        ax.scatter([float(r["height_m"]) for r in pareto], [float(r["saving_pct"]) for r in pareto],
                   s=100, facecolors="none", edgecolors="#b1442e", label="Nondominated")
        ax.legend()
    else:
        ax.text(.5, .5, "No conditionally feasible points", transform=ax.transAxes, ha="center")
    ax.set(xlabel="Minimum first-limit ascent (m)", ylabel="Minimum fixed-route savings (%)",
           title="Conditional Pareto front")
    output(fig, "pareto")

    fig, ax = plt.subplots(figsize=(7, 4))
    for seed in sorted({r["seed"] for r in progress}):
        subset = [r for r in progress if r["seed"] == seed]
        ax.step([int(r["generation"]) for r in subset],
                [float(r["exact_front_recall"]) if r["exact_front_recall"] else np.nan for r in subset],
                where="post", marker="o", label=f"Seed {seed}")
    ax.set(xlabel="Generation", ylabel="Exact-grid Pareto recall", ylim=(-.03, 1.07))
    ax.legend()
    output(fig, "convergence")

    for path in sorted(folder.glob("trace-*.csv")):
        trace = read(path)
        fig, axes = plt.subplots(3, 1, sharex=True, figsize=(8, 7))
        for route in sorted({r["route"] for r in trace}):
            subset = [r for r in trace if r["route"] == route]
            t = [float(r["time_s"])/60 for r in subset]
            for ax, field, label in zip(axes, ("fatigue", "battery_Wh", "assist_W"),
                                        ("Fatigue", "Battery (Wh)", "Assist (W)")):
                ax.plot(t, [float(r[field]) for r in subset], label=route)
                ax.set_ylabel(label)
        axes[0].legend()
        axes[-1].set_xlabel("Time (min)")
        fig.suptitle(path.stem.replace("trace-", "").title() + " design, refined replay")
        output(fig, path.stem)


if __name__ == "__main__":
    if "--diagnostic" in sys.argv[2:]:
        diagnose_front(Path(sys.argv[1]))
    else:
        main(Path(sys.argv[1]))
