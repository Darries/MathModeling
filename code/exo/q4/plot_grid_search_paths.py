"""Plot tourist incumbent paths from a frozen Q4.3 experiment directory."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D


def read_tourist(folder, stem):
    with (folder / f"{stem}.csv").open(newline="", encoding="utf-8-sig") as handle:
        return [row for row in csv.DictReader(handle) if row["person"] == "tourist"]


def setting(row):
    return float(row["mass_kg"]), row["strategy"]


def plot(folder, output):
    surface = read_tourist(folder, "utility_surface")
    scores = {setting(row): float(row["J"]) for row in surface if row["J"]}
    masses = sorted({setting(row)[0] for row in surface})
    policies = ("reference", "moderate", "early", "late")
    columns = {mass: index for index, mass in enumerate(masses)}
    rows = {policy: index for index, policy in enumerate(policies)}
    start = (2.0, "reference")
    methods = ("S1", "S2", "S3", "J1")
    results = {row["method"]: row for row in read_tourist(folder, "optimization_comparison")
               if row["regime"] == "full_search"}
    queries = read_tourist(folder, "search_path")

    def xy(point):
        mass, policy = point
        return columns[mass], rows[policy]

    fig, axes = plt.subplots(2, 2, figsize=(8.1, 4.0), sharex=True, sharey=True)
    fig.subplots_adjust(left=.111, right=.985, top=.93, bottom=.196, wspace=.12, hspace=.50)
    for ax, method in zip(axes.flat, methods):
        trace = sorted((row for row in queries
                        if row["regime"] == "full_search" and row["method"] == method),
                       key=lambda row: int(row["step"]))
        path = [] if method == "J1" else [start]
        for row in trace:
            if row["utility"]:
                point = setting(row)
                if not path or scores[point] > scores[path[-1]]:
                    path.append(point)
        endpoint = path[-1]
        if endpoint != setting(results[method]):
            raise ValueError(f"{method}: path endpoint disagrees with the comparison table")
        if method == "J1" and (len(trace) != len(surface) or scores[endpoint] != max(scores.values())):
            raise ValueError("J1 must cover the grid and recover its maximum")

        color = "#006D70" if method == "J1" else "#A64D20"
        for row in surface:
            point = setting(row)
            eligible = point in scores
            ax.plot(*xy(point), marker="o" if eligible else "x", color="#A5B0BA",
                    alpha=.85 if eligible else .55, markersize=3, linestyle="none")
        for before, after in zip(path, path[1:]):
            ax.annotate("", xy(after), xy(before), arrowprops={
                "arrowstyle": "-|>", "color": color, "linewidth": 1.7,
                "shrinkA": 4, "shrinkB": 5, "mutation_scale": 11,
            })
        for point in path[1:-1]:
            ax.plot(*xy(point), ".", color=color, markersize=6)
        ax.plot(*xy(path[0]), "o", color=color, markerfacecolor="white", markersize=6)
        ax.plot(*xy(endpoint), "*" if method == "J1" else "s", color=color,
                markersize=12 if method == "J1" else 6)
        title = "joint grid maximum" if method == "J1" else "published-start endpoint"
        ax.set_title(f"{method}   {title}  ·  J = {scores[endpoint]:.5f}",
                     loc="left", fontsize=10, fontweight="bold", color=color)
        ax.set(xticks=range(len(masses)), xticklabels=[f"{mass:g}" for mass in masses],
               yticks=range(len(policies)), yticklabels=[p.title() for p in policies],
               xlim=(-.28, len(masses)-.72), ylim=(-.35, len(policies)-.65))
        ax.tick_params(length=0, labelsize=8)
        ax.set_axisbelow(True)
        ax.grid(color="#E5EAEF", linewidth=.6)
        for spine in ax.spines.values():
            spine.set_visible(False)

    fig.supxlabel("Tested battery mass settings (kg)", y=.095, fontsize=10)
    fig.legend(handles=[
        Line2D([], [], marker="o", markerfacecolor="white", color="#394B5B",
               linestyle="none", label="Start / first feasible incumbent"),
        Line2D([], [], marker="x", color="#A5B0BA", linestyle="none", label="Excluded"),
        Line2D([], [], color="#394B5B", label="Incumbent improvement"),
    ], loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.savefig(output)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment_dir", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    plot(arguments.experiment_dir, arguments.output)
