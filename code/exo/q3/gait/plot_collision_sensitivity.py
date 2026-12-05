"""Plot the nominal constructed transition-loss curves on the Q2 ramp windows."""

import csv
from pathlib import Path
import sys


def main(directory):
    with (directory / "gait-collision-sensitivity.csv").open(encoding="utf-8", newline="") as file:
        rows = [r for r in csv.DictReader(file) if r["terrain"] == "ramp"
                and "-T0-" in r["case_id"] and r["transfer_fraction"] == "0.1"
                and r["half_leg_angle_deg"] == "15" and r["pulse_width_stride"] == "0.1"]
    scale = max(float(row["additional_collision_J"]) for row in rows) * 1.15
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="380">',
           '<rect width="760" height="380" fill="white"/>',
           '<g font-family="sans-serif" fill="#223044" font-size="14">',
           '<text x="65" y="32" font-size="20">Additional collision loss per transition (J)</text>',
           '<text x="65" y="56">Constructed ramp scenario · tourist blue · rescue orange</text>']
    for k in range(5):
        y = 290-50*k
        svg.append(f'<path d="M65 {y}h625" stroke="#dce3eb"/>')
        svg.append(f'<text x="57" y="{y+4}" text-anchor="end">{scale*k/4:.1f}</text>')
    for phase in (-15,-10,-5,0,5,10,15):
        x = 65+(phase+15)*625/30
        svg.append(f'<text x="{x}" y="317" text-anchor="middle">{phase}</text>')
    svg.append('<text x="378" y="347" text-anchor="middle">Phase difference (percentage points of stride)</text>')
    for person, color in (("tourist","#264876"),("rescue","#bb5919")):
        data = sorted((r for r in rows if r["case_id"].startswith(person)), key=lambda row: float(row["shift_pp"]))
        points = [(65+(float(r["shift_pp"])+15)*625/30,
                   290-200*float(r["additional_collision_J"])/scale) for r in data]
        coords = " ".join(f"{x},{y}" for x,y in points)
        svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2"/>')
        svg.extend(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>' for x,y in points)
    svg.append("</g></svg>")
    (directory / "gait-collision-sensitivity.svg").write_text("\n".join(svg), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
