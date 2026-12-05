"""Plot matched-route savings in the fine-step Q3 phase scenarios."""

import csv
from pathlib import Path
import sys


def main(directory, fine_sweep=False, half_step=False, candidate_test=False, candidate_boundary=False,
         joint_model_check=False, depletion_model_check=False):
    stem = "candidate-test-round1" if candidate_test else "gait-metabolic-sensitivity"
    if joint_model_check:
        stem = "candidate-joint-model-replay"
    if depletion_model_check:
        stem = "candidate-depletion-model-replay"
    with (directory/f"{stem}.csv").open(encoding="utf-8", newline="") as file:
        rows = [row for row in csv.DictReader(file) if float(row["dt_s"]) == .25]
    if candidate_boundary:
        stem = "candidate-test-boundary"
        with (directory/f"{stem}.csv").open(encoding="utf-8", newline="") as file:
            rows.extend(row for row in csv.DictReader(file) if float(row["dt_s"]) == .25)
    if fine_sweep:
        with (directory/"gait-metabolic-fine-sweep.csv").open(encoding="utf-8", newline="") as file:
            rows.extend(row for row in csv.DictReader(file) if float(row["dt_s"]) == .25)
    if half_step:
        with (directory/"gait-metabolic-half-step.csv").open(encoding="utf-8", newline="") as file:
            rows.extend(row for row in csv.DictReader(file) if float(row["dt_s"]) == .25)
    groups = ("tourist_primary", "tourist_backup", "rescue_primary")
    shown = [r for r in rows if float(r["checkpoint_fraction"]) ==
             (.99 if r["candidate_id"] == "rescue_primary" else 1.)]
    bound = max(abs(float(r["saving_pct"])) for r in shown if r["saving_pct"])*1.12
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1110" height="435">',
           '<rect width="1110" height="435" fill="white"/>',
           '<g font-family="sans-serif" font-size="14" fill="#23344a">',
           '<text x="55" y="29" font-size="21">Same-route metabolic savings (%)</text>',
           '<text x="55" y="54">Ramp-only constructed scenarios · T0 blue · T4 orange dashed · ×: savings unavailable</text>']
    for index, name in enumerate(groups):
        x, middle = 65 + 355*index, 227
        svg.append(f'<text x="{x}" y="92">{name.replace("_", " ").capitalize()}</text>')
        marker = "99% checkpoint" if name == "rescue_primary" else "Original checkpoint"
        svg.append(f'<text x="{x}" y="113">{marker}</text>')
        for fraction in (-1,-.5,0,.5,1):
            height = middle-95*fraction
            svg.append(f'<path d="M{x} {height}h275" stroke="#cdd7e1"/>')
            svg.append(f'<text x="{x-7}" y="{height+4}" text-anchor="end">{fraction*bound:.1f}</text>')
        for phase in sorted((0, 5, 6, 8, 8.75) if joint_model_check
                            else (0, 5, 6.5, 8.5, 10) if candidate_boundary
                            else {float(row["shift_pp"]) for row in shown} if candidate_test
                            else (0,5,6,7,8,9,10) if fine_sweep else (0,5,10)):
            xp = x+27.5*phase
            svg.append(f'<text x="{xp}" y="351" text-anchor="middle">{phase:g}</text>')
        svg.append(f'<text x="{x+138}" y="377" text-anchor="middle">Phase error (percentage points)</text>')
        for terrain, color in (("T0","#264876"),("T4","#bb5919")):
            dash = ' stroke-dasharray="6 4"' if terrain == "T4" else ""
            series = sorted((r for r in shown if r["candidate_id"] == name and f"-{terrain}-" in r["case_id"]),
                            key=lambda r: float(r["shift_pp"]))
            points = []
            for row in series:
                xp = x+27.5*float(row["shift_pp"])
                if not row["saving_pct"]:
                    yp = 400 if terrain == "T0" else 420
                    svg.append(f'<text x="{xp}" y="{yp}" text-anchor="middle" fill="{color}">×</text>')
                    if points:
                        coords = " ".join(f"{x},{y}" for x,y in points)
                        svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2"{dash}/>')
                        points = []
                    continue
                yp = middle-95*float(row["saving_pct"])/bound
                points.append((xp,yp))
                style = color if row["status"] == "reserve_pass_fatigue_limit_not_reached" else "white"
                svg.append(f'<circle cx="{xp}" cy="{yp}" r="4" fill="{style}" stroke="{color}"/>')
            coords = " ".join(f"{xp},{yp}" for xp,yp in points)
            if points:
                svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2"{dash}/>')
    svg.append("</g></svg>")
    filename = "gait-metabolic-fine-sweep.svg" if fine_sweep else f"{stem}.svg"
    if half_step:
        filename = "gait-metabolic-half-step.svg"
    mode = "x" if candidate_test or joint_model_check else "w"
    with (directory/filename).open(mode, encoding="utf-8") as file:
        file.write("\n".join(svg))


if __name__ == "__main__":
    half_step = "--half-step" in sys.argv[2:]
    candidate_boundary = "--candidate-boundary" in sys.argv[2:]
    main(Path(sys.argv[1]), fine_sweep=half_step or "--fine-sweep" in sys.argv[2:],
         half_step=half_step, candidate_test=candidate_boundary or "--candidate-test" in sys.argv[2:],
         candidate_boundary=candidate_boundary,
         joint_model_check=any(flag in sys.argv[2:] for flag in ("--joint-model-check", "--depletion-model-check")),
         depletion_model_check="--depletion-model-check" in sys.argv[2:])
