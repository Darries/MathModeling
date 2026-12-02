"""Create a fresh deterministic no-device experiment folder and baseline figure.

Requires matplotlib for plotting. Reads own source, reviewed Q2 callback and Git
HEAD. Writes only beneath --output. No network, installers or shell commands.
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
from energy_model import energy_model, MODEL_VERSION, STAIR_W, STAIR_Q
from check_q2_interface import check_interface


def predict(person, terrain, speed):
    return energy_model(person, terrain, dict(value_m_s=speed, convention="path"),
                        dict(mode="none"), dict(mechanical_W=0),
                        dict(feedback="none", state=0))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def plot_rows(rows, output):
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "exo-q1-mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5))
    colors = ("#2E5D87", "#BD6528")
    for index, (name, color) in enumerate(zip(("tourist", "rescuer"), colors)):
        for ax, kind, xfield in zip(axes, ("ramp", "stairs"), ("slope_deg", "speed_m_s")):
            subset = [r for r in rows if r["person"] == name and r["kind"] == kind]
            ax.plot([r[xfield] for r in subset], [r["P_met_W"] for r in subset],
                    color=color, marker="o", linestyle=("-" if index == 0 else "--"),
                    label=("Tourist (65 + 2 kg)" if index == 0 else "Rescuer (75 + 18 kg)"))
            for r in subset:
                flag = {"in_domain": "I", "extrapolation": "E", "assumption_based": "A"}[r["domain_status"]]
                ax.annotate(flag, (r[xfield], r["P_met_W"]), xytext=(5, 6),
                            textcoords="offset points", fontsize=8, color=color)
            ax.set_ylabel("Human metabolic power (W)")
            ax.grid(axis="y", alpha=.2)
    for ax, kind in zip(axes, ("ramp", "stairs")):
        maximum = max(r["P_met_W"] for r in rows if r["kind"] == kind)
        ax.set_ylim(0, maximum * 1.12)
    axes[0].set(title="Pandolf ramp predictions", xlabel="Slope (degrees)")
    axes[1].set(title="Stair interpolation with approved scaling",
                xlabel="Path speed (m/s)")
    axes[1].set_xticks([.25, .30, .40])
    axes[0].legend(frameon=False, loc="upper left", fontsize=9)
    fig.suptitle("No-exoskeleton steady-state baseline", fontsize=15, fontweight="bold")
    fig.text(.06, .04, "Constructed inputs. Ramps: v = 1 m/s, terrain factor = 1. "
             "Stairs: riser = 0.18 m, tread = 0.30 m.", fontsize=9)
    fig.text(.06, .005, "Point flags: I = source comparison; E = extrapolation; A = assumptions. "
             "No individual physiological validation.", fontsize=9)
    fig.tight_layout(rect=(0, .09, 1, .93))
    for suffix in ("png", "pdf"):
        fig.savefig(output / f"baseline.{suffix}", dpi=300)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError("Use a fresh output directory to preserve prior runs")
    people = {"tourist": dict(body_mass_kg=65, carried_load_kg=2),
              "rescuer": dict(body_mass_kg=75, carried_load_kg=18)}
    scenarios = [dict(id=f"ramp-{angle}", terrain=dict(kind="ramp", slope_deg=angle,
                         terrain_factor=1), speed_m_s=1.0) for angle in (5, 10, 20, 30)]
    scenarios += [dict(id=f"stairs-{speed}", terrain=dict(kind="stairs", riser_m=.18,
                          tread_m=.30), speed_m_s=speed) for speed in (.25, .30, .40)]
    rows, detailed = [], []
    for name, person in people.items():
        for scenario in scenarios:
            terrain, speed = scenario["terrain"], scenario["speed_m_s"]
            p = predict(person, terrain, speed)
            if p.P_met_W is None:
                raise ValueError("Selected scenario has unsupported interpolation speed")
            rows.append(dict(person=name, scenario=scenario["id"], kind=terrain["kind"],
                             slope_deg=terrain.get("slope_deg", ""), speed_m_s=speed,
                             P_met_W=p.P_met_W, E_10min_kJ=p.P_met_W*.6,
                             domain_status=p.domain_status))
            detailed.append(dict(person=name, scenario=scenario["id"], **asdict(p)))
    interface = check_interface()
    source_dir = Path(__file__).resolve().parent
    repo = source_dir.parents[2]
    sources = {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(source_dir.glob("*.py"))}
    sources["code/exo/q2/simulator.py"] = hashlib.sha256(
        (repo / "code/exo/q2/simulator.py").read_bytes()).hexdigest()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                          text=True, capture_output=True).stdout.strip()
    config = dict(model_version=MODEL_VERSION, persons=people, scenarios=scenarios,
                  device=dict(mode="none"), assist=dict(mechanical_W=0),
                  fatigue=dict(feedback="none", state=0), random_seed=None,
                  input_status="constructed; not measured route data",
                  energy_duration_s=600)
    report = dict(base_commit=head, source_sha256=sources, config=config,
                  python=platform.python_version(),
                  packages={name: version(name) for name in ("matplotlib", "numpy")},
                  stair_vertical_anchors_m_s=STAIR_W, stair_net_anchors_W_kg=STAIR_Q,
                  outputs=detailed, q2_interface=interface,
                  scientific_validation="not performed")
    output.mkdir(parents=True)
    write_json(output / "config.json", config)
    write_json(output / "report.json", report)
    with (output / "baseline.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    plot_rows(rows, output)
    print(json.dumps(dict(output=str(output), rows=len(rows), model_version=MODEL_VERSION,
                          callback_identical=interface["identical"]), indent=2))


if __name__ == "__main__":
    main()
