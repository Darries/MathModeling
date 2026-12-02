"""Three-state constructed experiment, with source/config hashes and plots.

Standard-library computation, local Matplotlib plotting. No network or install.
Reads explicit JSON, own source and Git HEAD; writes only a fresh --output folder
plus Matplotlib's temporary cache. The same public energy_model handles all states.
"""
import argparse
import csv
from dataclasses import asdict
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
from energy_model import energy_model, number, MODEL_VERSION, WEARING_MODEL_VERSION
from run_baseline import write_json

STATES = ("none", "unpowered", "active")


def figures(rows, config, output):
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "exo-q1-mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42})
    colors = ("#7B8794", "#BD6528", "#2E5D87")
    legends = ("No device", "Wearing, zero assist", "Wearing, active assist")
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5), sharey=True)
    count = len(config["scenarios"])
    for axis, person in zip(axes, config["persons"]):
        for index, state in enumerate(STATES):
            subset = [row for row in rows if row["person"] == person and row["state"] == state]
            bars = axis.bar([i+(index-1)*.24 for i in range(count)],
                     [row["P_met_W"] for row in subset], width=.23,
                     color=colors[index], label=legends[index],
                     hatch=("" if index != 1 else "//"), linewidth=.5, edgecolor="white")
            for bar, row in zip(bars, subset):
                flag = {"in_domain": "I", "extrapolation": "E", "assumption_based": "A"}[row["domain_status"]]
                axis.annotate(flag, (bar.get_x()+bar.get_width()/2, bar.get_height()),
                              xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7)
        axis.set_xticks(range(count), [s["label"].replace(" ", "\n", 1)
                                      for s in config["scenarios"]], fontsize=9)
        masses = config["persons"][person]
        axis.set_title(f"{person.title()} ({masses['body_mass_kg']:g} + "
                       f"{masses['carried_load_kg']:g} kg)")
        axis.grid(axis="y", alpha=.18)
        axis.set_axisbelow(True)
    axes[0].set_ylabel("Human gross metabolic power (W)")
    axes[0].set_ylim(0, max(r["P_met_W"] for r in rows)*1.10)
    fig.suptitle("Three-state steady-state energy comparison", fontweight="bold", fontsize=15)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center",
               bbox_to_anchor=(.5, .92), ncol=3, frameon=False)
    device, assist = config["device"], config["assist"]
    total_mass = device["body_mass_kg"] + device["battery_mass_kg"]
    fig.text(.04, .055, f"Constructed scenario: device {total_mass:g} kg; "
             f"positive mechanical assistance {assist['mechanical_W']:g} W; "
             f"mapping {assist['mapping_efficiency']:g}; drive efficiency "
             f"{device['electromechanical_efficiency']:g}; auxiliary {device['auxiliary_W']:g} W.", fontsize=9)
    fig.text(.04, .015, "Ramps at 1 m/s include extrapolation. Stairs: 0.15 m riser / 0.30 m tread. "
             "Flags: I = source comparison; E = extrapolation; A = assumptions.", fontsize=9)
    fig.tight_layout(rect=(0, .10, 1, .85))
    for ext in ("png", "pdf"):
        fig.savefig(output / f"three-states.{ext}", dpi=300)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for name, color, marker in (("tourist", "#2E5D87", "o"), ("rescuer", "#BD6528", "s")):
        active = [r for r in rows if r["person"] == name and r["state"] == "active"]
        axes[0].plot(range(count), [r["break_even_mechanical_W"] for r in active],
                     color=color, marker=marker, linestyle="none", label=name.title())
        for i, row in enumerate(active):
            flag = "E" if row["domain_status"] == "extrapolation" else "A"
            axes[0].annotate(flag, (i, row["break_even_mechanical_W"]),
                             xytext=(5, 3), textcoords="offset points", fontsize=7, color=color)
    axes[0].set_ylim(bottom=0)
    axes[0].axhline(assist["mechanical_W"], color="#343A40", linestyle="--",
                    label=f"Assumed {assist['mechanical_W']:g} W assistance")
    axes[0].set_xticks(range(count), [s["id"] for s in config["scenarios"]], rotation=25)
    axes[0].set_ylabel("Mechanical power (W)")
    axes[0].set_title("Assistance needed to offset wearing cost")
    axes[0].legend(frameon=False, fontsize=8)
    axes[0].grid(axis="y", alpha=.18)
    by_state = [next(r for r in rows if r["state"] == state) for state in STATES]
    axes[1].bar(range(3), [r["P_electric_W"] for r in by_state], color=colors)
    axes[1].set_xticks(range(3), ["No device", "Zero assist\n(on)", "Active"])
    axes[1].set_ylabel("Battery electrical power (W)")
    axes[1].set_title(f"Drive efficiency {device['electromechanical_efficiency']:g} "
                      f"+ auxiliary {device['auxiliary_W']:g} W")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(output / f"threshold-and-electric.{ext}", dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a fresh output directory")
    config_bytes = args.config.read_bytes()
    config = json.loads(config_bytes)
    duration = number(config, "duration_s", positive=True)
    rows, detail = [], []
    for person_name, person in config["persons"].items():
        for scenario in config["scenarios"]:
            values = {}
            for state in STATES:
                device = dict(config["device"], mode=state) if state != "none" else dict(mode="none")
                assist = dict(config["assist"])
                if state != "active":
                    assist["mechanical_W"] = 0
                p = energy_model(person, scenario["terrain"],
                                 dict(value_m_s=scenario["speed_m_s"], convention="path"),
                                 device, assist, config["fatigue"])
                if p.P_met_W is None:
                    raise ValueError(f"Unsupported {person_name}/{scenario['id']}/{state}: {p.reasons}")
                values[state] = p
                detail.append(dict(person=person_name, scenario=scenario["id"], state=state, **asdict(p)))
            cost = values["unpowered"].P_met_W-values["none"].P_met_W
            for state, p in values.items():
                rows.append(dict(person=person_name, scenario=scenario["id"], state=state,
                                 P_met_W=p.P_met_W, P_assist_W=p.P_assist_W,
                                 P_electric_W=p.P_electric_W, E_met_kJ=p.P_met_W*duration/1000,
                                 E_electric_Wh=p.P_electric_W*duration/3600,
                                 net_saving_W=values["none"].P_met_W-p.P_met_W,
                                 wearing_cost_W=cost,
                                 break_even_mechanical_W=cost*config["assist"]["mapping_efficiency"],
                                 domain_status=p.domain_status))
    source_dir = Path(__file__).resolve().parent
    repo = source_dir.parents[2]
    source_files = list(source_dir.glob("*.py"))
    hashes = {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(source_files)}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, text=True,
                          check=True, capture_output=True).stdout.strip()
    args.output.mkdir(parents=True)
    write_json(args.output / "config.json", config)
    report = dict(baseline_version=MODEL_VERSION, wearing_version=WEARING_MODEL_VERSION,
                  base_commit=head, source_sha256=hashes,
                  config_sha256=hashlib.sha256(config_bytes).hexdigest(),
                  python=platform.python_version(),
                  packages={name: version(name) for name in ("matplotlib", "numpy")},
                  random_seed=None, outputs=detail,
                  validation_scope="software and arithmetic only; no target-device calibration",
                  control_assumptions="matched positive average assistance; no net dissipation or additional friction")
    write_json(args.output / "report.json", report)
    with (args.output / "three-states.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    figures(rows, config, args.output)
    snapshots = args.output / "source"
    snapshots.mkdir()
    for path in source_files:
        (snapshots / path.name).write_bytes(path.read_bytes())
    print(json.dumps(dict(rows=len(rows), baseline_version=MODEL_VERSION,
                          wearing_version=WEARING_MODEL_VERSION, source_snapshots=True)))


if __name__ == "__main__":
    main()
