"""Render the ten selected EXO-T1 figures from the frozen delivery CSVs."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np

from plot_deployment import read
from plot_joint_literature_evidence import plot as plot_ankle
from plot_joint_optimization import diagnose_front
from plot_lifecycle_economics import lifecycle_cost_figure, main as plot_economics
from plot_operations import charging_comparison_figure, robustness_figure, run as plot_operations
from plot_solver_comparison import main as plot_solvers
from plot_solver_comparison import tourist_utility_figure


BLUE, RED = "#0F4D92", "#B64342"
FORMATS = ("svg", "pdf", "png")
STYLE = {
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 12,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 1.25,
    "axes.titleweight": "bold",
    "legend.frameon": False,
    "lines.linewidth": 2,
    "svg.fonttype": "none",
    "pdf.fonttype": 42,
    "savefig.facecolor": "white",
}


def export(fig, output, name):
    for ext in FORMATS:
        fig.savefig(output / f"{name}.{ext}", dpi=300)
    plt.close(fig)


def collision(source, output):
    rows = [r for r in read(source) if r["terrain"] == "ramp" and "-T0-" in r["case_id"]
            and r["transfer_fraction"] == "0.1" and r["half_leg_angle_deg"] == "15"
            and r["pulse_width_stride"] == "0.1"]
    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    fig.suptitle("Additional collision loss from gait mistiming", x=.02, ha="left", fontweight="bold")
    for person, color, marker, style in (("Tourist", BLUE, "o", "-"), ("Rescue", RED, "s", "--")):
        series = sorted((r for r in rows if r["case_id"].startswith(person.lower())),
                        key=lambda r: float(r["shift_pp"]))
        ax.plot([float(r["shift_pp"]) for r in series],
                [float(r["additional_collision_J"]) for r in series],
                color=color, marker=marker, linestyle=style, markersize=6)
        last = series[-1]
        ax.annotate(f"{person}  {float(last['additional_collision_J']):.2f} J",
                    (float(last["shift_pp"]), float(last["additional_collision_J"])),
                    xytext=(9, 0), textcoords="offset points", va="center", color=color, fontsize=11)
    ax.set(title="Constructed T0 ramp scenario  ·  Coupling fraction 0.10  ·  Half-leg angle 15°",
           xlabel="Phase offset (percentage points of stride)",
           ylabel="Additional collision loss (J/transition)", xlim=(-16, 24),
           xticks=sorted({float(r["shift_pp"]) for r in rows}), ylim=(-.12, None))
    ax.title.set_fontsize(11)
    ax.title.set_fontweight("normal")
    ax.axvline(0, color="#767676", linewidth=.85, linestyle=":", zorder=0)
    ax.axhline(0, color="#767676", linewidth=0.8, zorder=0)
    ax.annotate("Aligned gait", (0, 0), xytext=(0, 36), textcoords="offset points",
                ha="center", fontsize=10, color="#4D4D4D", bbox={"fc": "white", "ec": "none", "pad": 2})
    export(fig, output, "gait-collision-sensitivity")


def gait_savings(source, output):
    names = ("tourist_primary", "tourist_backup", "rescue_primary")
    rows = [r for r in read(source) if float(r["dt_s"]) == .25
            and float(r["checkpoint_fraction"]) == (.99 if r["candidate_id"] == "rescue_primary" else 1.)]
    fig, (axes, status_axes) = plt.subplots(2, 3, figsize=(13, 5.6), sharex=True,
                                          gridspec_kw={"height_ratios": [7, 1]},
                                          layout="constrained")
    fig.suptitle("Same-route metabolic savings under constructed ramp offsets", x=.02, ha="left")
    fig.supxlabel("Phase offset (percentage points of stride)", y=.058)
    axes[0].set_ylabel("Metabolic savings (%)")
    finite = [float(r["saving_pct"]) for r in rows if r["saving_pct"]]
    margin = .09 * (max(finite) - min(finite))
    for i, (ax, status, name) in enumerate(zip(axes, status_axes, names)):
        checkpoint = "99%" if name == "rescue_primary" else "100%"
        ax.set_title(f"{chr(65+i)}  {name.replace('_', ' ').capitalize()} · {checkpoint} checkpoint")
        ax.set(ylim=(min(finite)-margin, max(finite)+margin), xlim=(-.3, 9.3))
        ax.axhline(0, color="#767676", linewidth=.9)
        ax.grid(axis="y", color="#E5E8EB", linewidth=.7)
        ax.set_axisbelow(True)
        status.set(ylim=(0, 1), yticks=(), xticks=(0, 2, 4, 6, 8))
        status.set_facecolor("#F1F3F5")
        status.spines["left"].set_visible(False)
        missing = any(r["candidate_id"] == name and not r["saving_pct"] for r in rows)
        status.text(.02, .5, "Unavailable" if missing else "All values available", transform=status.transAxes,
                    va="center", color="#4D4D4D", fontsize=9)
        for route, color, marker, style, lane in (("T0", BLUE, "o", "-", .68), ("T4", RED, "s", "--", .30)):
            series = sorted((r for r in rows if r["candidate_id"] == name and f"-{route}-" in r["case_id"]),
                            key=lambda r: float(r["shift_pp"]))
            phase = np.array([float(r["shift_pp"]) for r in series])
            values = np.array([float(r["saving_pct"]) if r["saving_pct"] else np.nan for r in series])
            ax.plot(phase, values, color=color, linestyle=style, label=route)
            opaque = np.array([r["status"] == "reserve_pass_fatigue_limit_not_reached" for r in series])
            for mask, face in ((opaque, color), (~opaque, "white")):
                ax.scatter(phase[mask], values[mask], edgecolors=color, facecolors=face, marker=marker, zorder=3)
            for unavailable in phase[np.isnan(values)]:
                status.scatter(unavailable, lane, color=color, marker="x", zorder=3)
                status.annotate(f"{route} at {unavailable:g}", (unavailable, lane), xytext=(-8, 0),
                                textcoords="offset points", ha="right", va="center", color=color, fontsize=9)
    axes[0].legend(loc="upper right")
    fig.text(.5, .007, "Open symbols: reserve/fatigue check not passed.  Replay step: 0.25 s.",
             ha="center", fontsize=10, color="#4D4D4D")
    fig.get_layout_engine().set(rect=(0, .09, 1, .91))
    export(fig, output, "candidate-depletion-model-replay")


def tradeoff(source, output):
    rows = [r for r in read(source) if r["status"] == "optimal" and r["net_CNY"] and r["benefit_MJ"]]
    points = {}
    for r in rows:
        key = (round(float(r["benefit_MJ"]), 7), round(float(r["net_CNY"]), 5), int(r["annual_service"]))
        points.setdefault(key, []).append(r["experiment"].removeprefix("epsilon_"))
    tested = sorted(points.items())
    if len(tested) != 3:
        raise ValueError("The frozen fleet exhibit expects three distinct outcomes")
    ink, muted = "#213447", "#647383"
    palette = ("#2E5D87", "#16777B", "#A45319")
    titles = ("Highest net benefit", "Intermediate requirement", "Highest metabolic savings")
    fig, (ax, detail) = plt.subplots(1, 2, figsize=(10.9, 5.15), gridspec_kw={"width_ratios": (1.14, 1)})
    fig.subplots_adjust(left=.107, right=.973, top=.762, bottom=.191, wspace=.25)
    fig.text(.107,.932,"Fleet profit and modeled physical benefit",fontsize=21,fontweight="bold",color=ink)
    fig.text(.107,.872,"Five benefit-floor settings return three distinct fleet outcomes",
             fontsize=11,color=muted)
    detail.set_axis_off()
    for i, (((savings, net, services), levels), color, title) in enumerate(zip(tested,palette,titles)):
        letter = "ABC"[i]
        ax.text(savings, net/1000, letter, ha="center", va="center", fontsize=11, fontweight="bold",
                color="white", bbox={"boxstyle":"circle,pad=.34","fc":color,"ec":"white","lw":1.1})
        top=.96-i*.321
        detail.text(.042,top,letter,ha="center",va="top",fontsize=11,fontweight="bold",color=color)
        detail.text(.133,top,title,va="top",fontsize=11,fontweight="bold",color=ink)
        detail.text(.133,top-.091,"α = "+", ".join(levels),va="top",fontsize=10,color=muted)
        detail.text(.133,top-.168,f"{savings:.2f} MJ  ·  CNY {net:,.0f}  ·  {services:,} services",
                    va="top",fontsize=10,color=ink)
        if i<2:
            detail.plot([.04,.94],[top-.24,top-.24],color="#E4EAF0",linewidth=1)
    detail.set(xlim=(0,1),ylim=(0,1))
    ax.set(xlabel="Annual metabolic savings (MJ)",ylabel="Annual net benefit (thousand CNY)")
    ax.set_xlim(min(key[0] for key,_ in tested)-9,max(key[0] for key,_ in tested)+9)
    ax.set_ylim(min(key[1] for key,_ in tested)/1000-5,max(key[1] for key,_ in tested)/1000+5)
    ax.grid(color="#E4EAF0", linewidth=.8)
    ax.set_axisbelow(True)
    (a_savings,a_net,_), (b_savings,b_net,_) = [key for key,_ in tested[:2]]
    fig.text(.107,.072,f"B adds {b_savings-a_savings:.2f} MJ/year with CNY {a_net-b_net:,.2f} less net benefit than A.",
             fontsize=10,color=ink,fontweight="bold")
    fig.text(.107,.033,"α is the tested fraction of maximum modeled savings. Results are conditional on assumed demand and costs.",
             fontsize=9,color=muted)
    export(fig, output, "profit-physical-benefit")


def run(delivery, output, *, gait_only=False, pareto_only=False, utility_only=False, robustness_only=False,
        cost_charging_only=False, tradeoff_only=False):
    results = delivery / "results/exo"
    q4 = results / "q4"
    integrated = q4 / "EXO-Q4-integrated-2026-12-05"
    evidence = q4 / "EXO-Q4-joint-literature-2026-12-05"
    collision_input = (results / "EXO-T1-integrated-delivery-2026-12-04/Q3/gait/data"
                       / "gait-collision-sensitivity.csv")
    gait_input = q4 / "EXO-Q4-001_2026-12-04/candidate-depletion-model-replay.csv"
    ankle_input = evidence / "critical-waveform.csv"
    tradeoff_input = integrated / "q45/deployment_tradeoff.csv"
    output.mkdir(parents=True, exist_ok=False)
    if tradeoff_only:
        with plt.rc_context(STYLE):
            tradeoff(tradeoff_input, output)
        return
    if cost_charging_only:
        with plt.rc_context(STYLE):
            export(lifecycle_cost_figure(read(integrated / "q44/life_cycle_costs.csv")),
                   output, "lifecycle-cost-components")
            export(charging_comparison_figure(read(integrated / "q46/charging_vs_swapping.csv")),
                   output, "charge-vs-swap")
        return
    if robustness_only:
        with plt.rc_context(STYLE):
            rows = read(integrated / "q46/robustness_results.csv")
            export(robustness_figure(rows), output, "robustness")
        return
    if utility_only:
        with plt.rc_context(STYLE):
            export(tourist_utility_figure(integrated / "q43"), output, "tourist-surface-and-search")
        return
    if gait_only:
        with plt.rc_context(STYLE):
            collision(collision_input, output)
            gait_savings(gait_input, output)
        return
    inputs = [collision_input, gait_input, ankle_input, tradeoff_input]
    with plt.rc_context(STYLE), tempfile.TemporaryDirectory(prefix="exo-figures-") as temp:
        temp = Path(temp)
        for sub, renderer, stems in (
            ("q42/tourist", diagnose_front, ("pareto-diagnostic",)),
            ("q42/rescue", diagnose_front, ("pareto-diagnostic",)),
            ("q43", plot_solvers, ("tourist-surface-and-search",)),
            ("q44", plot_economics, ("lifecycle-cost-components",)),
            ("q46", plot_operations, ("charge-vs-swap", "robustness")),
        ):
            if pareto_only and not sub.startswith("q42/"):
                continue
            scratch = temp / sub
            scratch.mkdir(parents=True)
            for source in sorted((integrated / sub).glob("*.csv")):
                if source.name != "pareto_display_groups.csv":
                    shutil.copy2(source, scratch / source.name)
                    inputs.append(source)
            if sub.startswith("q42/"):
                (scratch / "figures").mkdir()
            renderer(scratch)
            for stem in stems:
                name = f"{scratch.name}-{stem}" if sub.startswith("q42/") else stem
                for ext in FORMATS:
                    shutil.copy2(scratch / "figures" / f"{stem}.{ext}", output / f"{name}.{ext}")
        if pareto_only:
            return
        collision(collision_input, output)
        gait_savings(gait_input, output)
        tradeoff(tradeoff_input, output)
        plot_ankle(ankle_input, temp / "ankle")
        for file in (temp / "ankle").iterdir():
            shutil.copy2(file, output / file.name)
    hashes = {p.relative_to(delivery).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (output / "inputs.json").write_text(json.dumps(hashes, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delivery", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--gait-only", action="store_true")
    only.add_argument("--pareto-only", action="store_true")
    only.add_argument("--utility-only", action="store_true")
    only.add_argument("--robustness-only", action="store_true")
    only.add_argument("--cost-charging-only", action="store_true")
    only.add_argument("--tradeoff-only", action="store_true")
    args = parser.parse_args()
    run(args.delivery, args.output, gait_only=args.gait_only,
        pareto_only=args.pareto_only, utility_only=args.utility_only, robustness_only=args.robustness_only,
        cost_charging_only=args.cost_charging_only, tradeoff_only=args.tradeoff_only)
