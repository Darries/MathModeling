"""Draw the fixed-grid search from its exported candidate table."""

import csv
from itertools import product
from pathlib import Path
import sys


def main(directory):
    with (directory / "candidates.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    baseline = dict(reserve=.2, multiplier=.75, fatigue_trigger=.6, ramp_boost_W=3)
    panels = list(product(("tourist", "rescue"), ("waist", "thigh")))
    scores = {}
    for person, location, policy, mass in product(
        ("tourist", "rescue"), ("waist", "thigh"), ("P0", "P1", "P2"), range(1, 5)
    ):
        pair = [r for r in rows if (r["person"], r["location"], r["policy"]) == (person, location, policy)
                and float(r["mass_kg"]) == mass and all(float(r[k]) == v for k, v in baseline.items())]
        if {r["terrain"] for r in pair} != {"T0", "T4"}:
            raise ValueError("Expected both terrains for each grid point")
        scores[person, location, policy, mass] = min(float(r["ascent_m"]) for r in pair)
    upper = max(scores.values()) * 1.1
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="650" viewBox="0 0 900 650">',
           '<rect width="900" height="650" fill="white"/>',
           '<g font-family="sans-serif" font-size="14" fill="#243144">',
           '<text x="70" y="30" font-size="20">Minimum ascent across T0 and T4 (m)</text>',
           '<text x="70" y="54">Constructed scenarios · P0 blue · P1 teal · P2 orange</text>']
    for index, (person, location) in enumerate(panels):
        x = 70 + index % 2 * 425
        y = 90 + index // 2 * 278
        svg.append(f'<text x="{x}" y="{y}">{person.capitalize()} · {location}</text>')
        for fraction in (0, .25, .5, .75, 1):
            height = y + 205 - 180 * fraction
            svg.append(f'<path d="M{x} {height}h315" stroke="#d9e0e8"/>')
            svg.append(f'<text x="{x-8}" y="{height+4}" text-anchor="end">{upper*fraction:.0f}</text>')
        for mass in range(1, 5):
            svg.append(f'<text x="{x+105*(mass-1)}" y="{y+228}" text-anchor="middle">{mass}</text>')
        svg.append(f'<text x="{x+158}" y="{y+251}" text-anchor="middle">Battery mass (kg)</text>')
        for policy, color in (("P0", "#264876"), ("P1", "#168584"), ("P2", "#bb5919")):
            points = [(x+105*(m-1), y+205-180*scores[person, location, policy, m]/upper) for m in range(1, 5)]
            coordinates = " ".join(f"{a},{b}" for a, b in points)
            svg.append(f'<polyline points="{coordinates}" fill="none" stroke="{color}" stroke-width="2"/>')
            svg.extend(f'<circle cx="{a}" cy="{b}" r="3" fill="{color}"/>' for a, b in points)
    svg.append("</g></svg>")
    (directory / "grid-ascent.svg").write_text("\n".join(svg), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
