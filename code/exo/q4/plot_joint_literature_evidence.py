"""Export the critical literature-transferred Q4 stride for the paper."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot(source, output):
    with source.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    case = rows[0]
    phase = 100 * np.array([float(row["phase"]) for row in rows])
    moment = np.array([float(row["human_Nm"]) for row in rows])
    threshold = float(case["threshold_Nm"])
    peak = int(np.argmax(np.abs(moment)))
    if not np.isclose(abs(moment[peak]), float(case["peak_Nm"])):
        raise ValueError("Waveform peak differs from the recorded result")

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 15,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 2,
        "legend.frameon": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
    })
    fig, ax = plt.subplots(figsize=(8.7, 5.3))
    blue, red = "#0F4D92", "#B64342"
    ax.plot(phase, moment, color=blue, linewidth=2.6, label="Net ankle moment")
    ax.axhline(0, color="#CFCECE", linewidth=1, zorder=0)
    ax.axhline(threshold, color=red, linestyle="--", linewidth=1.5,
               label=f"Project reference (±{threshold:g} N·m)")
    ax.axhline(-threshold, color=red, linestyle="--", linewidth=1.5)
    for bound, beyond in ((threshold, moment > threshold), (-threshold, moment < -threshold)):
        ax.fill_between(phase, moment, bound, where=beyond, interpolate=True,
                        color="#F6CFCB", zorder=1)
    ax.scatter(phase[peak], moment[peak], color=blue, s=38, zorder=4)
    ax.annotate(f"Peak magnitude {abs(moment[peak]):.2f} N·m",
                (phase[peak], moment[peak]), xytext=(66, -170), textcoords="data",
                arrowprops={"arrowstyle": "-", "color": blue, "linewidth": 1},
                fontsize=12, color=blue)
    ax.set(xlabel="Stride phase (%)", ylabel="Signed ankle moment (N·m)", xlim=(0, 100))
    limit = max(abs(moment[peak]), threshold)
    ax.set_ylim(-1.12 * limit, 1.12 * limit)
    ax.legend(loc="upper right", fontsize=11)
    ax.set_title(f"Rescue candidate on a {float(case['slope_deg']):g}° ramp",
                 loc="left", fontweight="bold", pad=25)
    ax.text(0, 1.025, f"Left ankle · {float(case['source_setting_low']):g}° literature template"
            " · zero joint assistance",
            transform=ax.transAxes, fontsize=11, color="#4D4D4D")
    fig.tight_layout(pad=1.5)
    output.mkdir(parents=True, exist_ok=False)
    for suffix in ("png", "pdf", "svg"):
        fig.savefig(output / f"critical-ankle-moment.{suffix}", dpi=300, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plot(args.source, args.output)
