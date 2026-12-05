"""Plot the best tested ascent at each percentage and absolute reserve level."""

import csv
from pathlib import Path
import sys


def main(directory):
    with (directory / "reserve-envelope-best.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="650">',
           '<rect width="920" height="650" fill="white"/>',
           '<g font-family="sans-serif" font-size="14" fill="#243144">',
           '<text x="70" y="30" font-size="20">Reachable ascent with battery reserve</text>',
           '<text x="70" y="54">Minimum across T0 and T4 · Waist (blue) · Thigh (orange) · Constructed scenarios</text>']
    for index, person in enumerate(("tourist", "rescue")):
        ceiling = max(float(r["worst_ascent_m"]) for r in rows if r["person"] == person) * 1.08
        for column, unit in enumerate(("pct", "Wh")):
            x, y = 88 + column * 450, 94 + index * 275
            values = [r for r in rows if r["person"] == person and r["reserve_unit"] == unit]
            targets = sorted({float(r["reserve_target"]) for r in values})
            scale = targets[-1]
            label = "%" if unit == "pct" else "Wh"
            svg.append(f'<text x="{x}" y="{y}">{person.capitalize()} · ascent (m)</text>')
            for ratio in (0, .25, .5, .75, 1):
                height = y + 200 - 180 * ratio
                svg.append(f'<path d="M{x} {height}h305" stroke="#d9e0e8"/>')
                svg.append(f'<text x="{x-8}" y="{height+4}" text-anchor="end">{ceiling * ratio:.0f}</text>')
            for target in targets:
                px = x + 305 * target / scale
                svg.append(f'<text x="{px}" y="{y+223}" text-anchor="middle">{target:g}</text>')
            svg.append(f'<text x="{x+153}" y="{y+245}" text-anchor="middle">Battery reserve ({label})</text>')
            for location, color in (("waist", "#264876"), ("thigh", "#bb5919")):
                selected = sorted((r for r in values if r["location"] == location),
                                  key=lambda r: float(r["reserve_target"]))
                points = [(x + 305 * float(r["reserve_target"]) / scale,
                           y + 200 - 180 * float(r["worst_ascent_m"]) / ceiling) for r in selected]
                coordinates = " ".join(f"{a},{b}" for a, b in points)
                dash = ' stroke-dasharray="6 4"' if location == "thigh" else ""
                svg.append(f'<polyline points="{coordinates}" fill="none" stroke="{color}" stroke-width="2"{dash}/>')
                svg.extend(f'<circle cx="{a}" cy="{b}" r="3" fill="{color}"/>' for a, b in points)
    svg.append("</g></svg>")
    (directory / "reserve-envelope.svg").write_text("\n".join(svg), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
