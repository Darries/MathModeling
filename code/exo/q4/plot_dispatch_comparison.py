"""Render the Q4.6 charging comparison from the frozen dispatch sensitivity CSV."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import StrMethodFormatter


plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 11,
    "axes.labelsize": 10,
    "axes.titlesize": 13,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
})


def plot(source, output):
    with source.open(newline="", encoding="utf-8-sig") as handle:
        rules = list(csv.DictReader(handle))
    reference = next(row for row in rules if row["order"] == "published_lexical")
    services = [int(reference[f"{mode}_services"]) for mode in ("whole", "swap")]
    gains = [float(row["swap_advantage_CNY"]) for row in rules]
    gain = float(reference["swap_advantage_CNY"])
    low, high = min(gains), max(gains)
    teal, slate, slate_edge = "#145E65", "#C9D6E2", "#647B91"
    range_edge, range_fill, ink = "#578983", "#D7EBE8", "#243746"

    fig, (volume, profit) = plt.subplots(1, 2, figsize=(7.5, 2.55))
    fig.subplots_adjust(left=.075, right=.975, top=.82, bottom=.23, wspace=.33)
    volume.set_title("A   Annual services", loc="left", fontweight="bold", color=ink, pad=10)
    positions = [1, 0]
    bars = volume.barh(positions, services, height=.36,
                       color=[slate, teal], edgecolor=[slate_edge, teal], linewidth=1)
    volume.bar_label(bars, labels=[f"{count:,}" for count in services],
                     padding=5, color=ink, fontweight="bold")
    for y, label in zip(positions, ("Whole-device charging", "Battery swapping")):
        volume.text(0, y + .26, label, va="bottom", color=ink)
    volume.set(xlabel="Services per year", xlim=(0, 6150), ylim=(-.39, 1.62),
               xticks=[0, 2000, 4000, 6000], yticks=[])
    volume.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))

    profit.set_title("B   Net benefit gain from swapping",
                     loc="left", fontweight="bold", color=ink, pad=10)
    profit.fill_between([low, high], -.065, .065, color=range_fill)
    profit.hlines(0, low, high, color=range_edge, linewidth=1.5)
    profit.vlines([low, high], -.08, .08, color=range_edge, linewidth=1.5)
    profit.scatter(gain, 0, marker="D", color=teal, edgecolor="white",
                   linewidth=.8, s=70, zorder=4)
    profit.annotate(f"Reference rule\n{gain:,.0f}", (gain, 0), xytext=(0, 10),
                    textcoords="offset points", ha="center", color=teal, fontweight="bold")
    for value in (low, high):
        profit.annotate(f"{value:,.0f}", (value, 0), xytext=(0, -7),
                        textcoords="offset points", va="top", ha="center", color=ink)
    profit.set(xlim=(low - 1450, high + 1550), ylim=(-.65, .83), yticks=[],
               xticks=[12000, 14000, 16000, 18000], xlabel="CNY per year")
    profit.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    for ax in (volume, profit):
        ax.set_axisbelow(True)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color("#A5A5A5")
        ax.tick_params(axis="x", length=3, color="#A5A5A5", labelcolor=ink)
    fig.savefig(output, dpi=300, bbox_inches="tight", pad_inches=.10)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plot(args.source, args.output)
