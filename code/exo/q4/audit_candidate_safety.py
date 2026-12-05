"""Check numerical fatigue reserve and candidate-specific Q3 proxy stress cases."""

import argparse
import csv
import json
from hashlib import sha256
from itertools import product
from math import ceil
from pathlib import Path
from runpy import run_path
import sys

from q3_screen import screen_q3_scenario


CALIBRATION = ("candidate-test-round1.csv", "candidate-test-boundary.csv",
               "gait-metabolic-fine-sweep.csv")


def checkpoint_rows(directory, filenames, shortlist):
    for name in filenames:
        with (directory / name).open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                candidate = shortlist[row["candidate_id"]]
                if float(row["checkpoint_fraction"]) == candidate["fine_checkpoint_fraction"]:
                    yield row


def paired_margins(rows):
    pairs = {}
    for row in rows:
        if row["fatigue_margin"]:
            key = row["candidate_id"], row["case_id"], float(row["shift_pp"])
            pairs.setdefault(key, {})[float(row["dt_s"])] = float(row["fatigue_margin"])
    return pairs


def proxy_checks(handoff, shortlist, rules, rows):
    joint_dir = Path(__file__).resolve().parents[1] / "q3/joint"
    sys.path.insert(0, str(joint_dir))
    proxy = run_path(str(joint_dir / "scenario_overload.py"))
    sys.path.pop(0)
    cases = {entry["case"]["case_id"]: entry["case"]["config"] for entry in handoff["cases"]}
    targets = {(r["candidate_id"], r["case_id"]): float(r["checkpoint_m"]) for r in rows}
    details, status = [], {}
    for (candidate_id, case_id), checkpoint in sorted(targets.items()):
        config = cases[case_id]
        mass = (config["person"]["body_mass_kg"] + config["person"]["carried_load_kg"]
                + config["device"]["body_mass_kg"] + shortlist[candidate_id]["parameters"]["mass_kg"])
        streams = {}
        for stream in rules["required_joint_streams"]:
            side, joint, _ = stream.split("_")
            for terrain, (load, arm_scale, assist) in product(
                    proxy["ARMS_M"], product((.75, 1., 1.25), (.75, 1., 1.25), (-10., 0., 10.))):
                arm = proxy["ARMS_M"][terrain][joint] * arm_scale
                _, risk = proxy["evaluate"](mass, arm, load, assist)
                details.append(dict(candidate_id=candidate_id, case_id=case_id,
                                    side=side, stream=stream, terrain=terrain, mass_kg=mass,
                                    source_id=proxy["SOURCE"], load_factor=load, arm_scale=arm_scale,
                                    assumed_assist_Nm=assist, arm_m=arm, peak_abs_Nm=risk["peak_abs_Nm"],
                                    exceeds_limit=risk["exceeds_limit"],
                                    nominal=(load, arm_scale, assist) == (1., 1., 0.)))
            streams[stream] = dict(candidate_id=candidate_id, case_id=case_id,
                                   evidence_kind="constructed_proxy", source_id=proxy["SOURCE"])
        gate = screen_q3_scenario({}, {"joint": {"streams": streams}}, rules,
                                  candidate_id=candidate_id, case_id=case_id, checkpoint_m=checkpoint)
        status[candidate_id, case_id] = gate["joint"]
    return details, status, proxy["write_csv"]


def plot_reserve(path, results, threshold):
    from collections import defaultdict

    margins = defaultdict(list)
    for row in results:
        if float(row["dt_s"]) == .25 and row["fatigue_margin"]:
            key = row["candidate_id"], float(row["shift_pp"])
            margins[key].append(float(row["fatigue_margin"]))
    scale = 230 / max(min(values) for values in margins.values() if len(values) == 2)
    y_floor = 290 - threshold * scale
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="770" height="365">',
           '<rect width="770" height="365" fill="white"/>',
           '<g font-family="sans-serif" fill="#23344a">',
           '<text x="70" y="25" font-size="20">Minimum T0/T4 arrival fatigue reserve</text>',
           '<text x="70" y="46" font-size="13">Constructed ramp scenarios · 0.25 s step · points require both arrivals</text>',
           '<path d="M70 58V290H690" fill="none" stroke="#23344a"/>']
    for tick in range(0, 11, 2):
        x = 70 + 62 * tick
        svg.append(f'<text x="{x}" y="308" text-anchor="middle" font-size="12">{tick}</text>')
    max_margin = 230 / scale
    for i in range(1, 5):
        y = 290 - 230 * i / 4
        svg.append(f'<path d="M70 {y}H690" stroke="#d9e1e9"/>')
        svg.append(f'<text x="62" y="{y + 4}" text-anchor="end" font-size="11">{max_margin * i / 4:.4f}</text>')
    svg.append(f'<path d="M70 {y_floor}H690" stroke="#8a3947" stroke-dasharray="5 3"/>')
    svg.append(f'<text x="695" y="{y_floor+4}" font-size="12">{threshold:g} floor</text>')
    for index, (name, color) in enumerate((
            ("tourist_primary", "#285886"), ("tourist_backup", "#9c571e"),
            ("rescue_primary", "#297069"))):
        svg.append(f'<text x="{70+200*index}" y="353" fill="{color}" font-size="13">{name.replace("_", " ")}</text>')
        points = sorted((shift, min(values)) for (candidate, shift), values in margins.items()
                        if candidate == name and len(values) == 2)
        coords = [(70 + 62 * shift, 290 - scale * value) for shift, value in points]
        line = " ".join(f"{x},{y}" for x, y in coords)
        svg.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2"/>')
        svg.extend(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>' for x, y in coords)
    svg.append('<text x="380" y="330" text-anchor="middle" font-size="13">Ramp timing offset (stride percentage points)</text>')
    svg.append("</g></svg>")
    with path.open("x", encoding="utf-8") as file:
        file.write("\n".join(svg))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("q4", type=Path)
    parser.add_argument("q3", type=Path)
    args = parser.parse_args()
    shortlist_file = args.q4 / "Q4-verified-shortlist.json"
    handoff_file = args.q3 / "handoff-replay.json"
    selection = json.loads(shortlist_file.read_text(encoding="utf-8"))
    handoff = json.loads(handoff_file.read_text(encoding="utf-8"))
    assert selection["upstream_commit"] == handoff["simulation_commit"]
    rules = json.loads(Path(__file__).with_name("q3-screen-draft.json").read_text(encoding="utf-8"))
    shortlist = selection["candidates"]
    historical = list(checkpoint_rows(args.q4, CALIBRATION, shortlist))
    refinement = "candidate-fatigue-refinement.csv"
    held_out = list(checkpoint_rows(args.q4, (refinement,), shortlist))
    pairs = paired_margins(historical)
    errors = {key: abs(v[.5] - v[.25]) for key, v in pairs.items() if {.5, .25} <= v.keys()}
    worst_key = max(errors, key=errors.get)
    # Double the largest observed error, rounded up to the next 0.001 fatigue unit.
    floor = ceil(2 * errors[worst_key] * 1000) / 1000
    proxy, joint_status, write_csv = proxy_checks(handoff, shortlist, rules, historical)
    results = []
    for row in historical + held_out:
        candidate_id, case_id = row["candidate_id"], row["case_id"]
        arrival = row["status"] == "reserve_pass_fatigue_limit_not_reached"
        guard = arrival and float(row["fatigue_margin"]) >= floor
        saving = bool(row["saving_pct"]) and float(row["saving_pct"]) > 0
        results.append({**{key: row[key] for key in (
            "candidate_id", "case_id", "shift_pp", "dt_s", "checkpoint_fraction",
            "checkpoint_m", "status", "fatigue_margin", "battery_margin_Wh", "saving_pct")},
            "fatigue_floor": floor, "reserve_pass": guard, "positive_saving": saving,
            "performance_pass": guard and saving,
            "joint_evidence_status": joint_status[candidate_id, case_id],
            "deliverable_status": "pending" if guard and saving else "fail"})
    checks = paired_margins(historical + held_out)
    validation = {key: abs(v[.25] - v[.125]) for key, v in checks.items() if {.25, .125} <= v.keys()}
    outputs = [args.q4 / f"candidate-{suffix}" for suffix in (
        "joint-proxy.csv", "safety-audit.csv", "safety-audit.json", "fatigue-reserve.svg")]
    if any(path.exists() for path in outputs):
        raise FileExistsError("Keep existing outputs. Use a separate run directory.")
    write_csv(outputs[0], proxy)
    write_csv(outputs[1], results)
    plot_reserve(outputs[3], results, floor)
    with outputs[2].open("x", encoding="utf-8") as file:
        sources = [shortlist_file, handoff_file, *(args.q4 / name for name in (*CALIBRATION, refinement))]
        json.dump(dict(fatigue_floor=floor, calibration_pairs=len(errors),
                       max_calibration_error=errors[worst_key], max_calibration_error_case=worst_key,
                       validation_pairs=len(validation), max_validation_error=max(validation.values()),
                       joint_rows=len(proxy), simulation_commit=selection["upstream_commit"],
                       sources_sha256={source.name: sha256(source.read_bytes()).hexdigest() for source in sources}),
                  file, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
