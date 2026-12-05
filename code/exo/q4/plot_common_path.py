"""Plot same-route metabolic savings from the exported checkpoint table."""

import csv
from pathlib import Path
import sys


def main(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    cases = list(dict.fromkeys(row["case_id"] for row in rows))
    values = [float(row["total_saving_pct"]) for row in rows]
    bound = max(abs(min(values)), abs(max(values))) * 1.12 or 1
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="650">',
           '<rect width="900" height="650" fill="white"/>',
           '<g fill="#223044" font-family="sans-serif" font-size="14">',
           '<text x="65" y="29" font-size="20">Same-route metabolic savings (%)</text>',
           '<text x="65" y="54">Constructed routes · reserve 10% · waist blue · thigh orange dashed</text>']
    for index, case in enumerate(cases):
        x, y = 70 + index % 2 * 440, 95 + index // 2 * 275
        svg.append(f'<text x="{x}" y="{y}">{case}</text>')
        for ratio in (-1, -.5, 0, .5, 1):
            height = y + 105 - 78 * ratio
            stroke = "#687688" if ratio == 0 else "#e0e6ed"
            svg.append(f'<path d="M{x} {height}h315" stroke="{stroke}"/>')
            svg.append(f'<text x="{x-8}" y="{height+4}" text-anchor="end">{bound*ratio:.1f}</text>')
        for share in (.25, .5, .75, 1):
            svg.append(f'<text x="{x+315*share}" y="{y+206}" text-anchor="middle">{share:.0%}</text>')
        svg.append(f'<text x="{x+158}" y="{y+228}" text-anchor="middle">Shared route prefix</text>')
        for location, color in (("waist", "#264876"), ("thigh", "#bb5919")):
            pair = sorted((r for r in rows if r["case_id"] == case and r["location"] == location),
                          key=lambda r: float(r["common_prefix_fraction"]))
            points = [(x + 315 * float(r["common_prefix_fraction"]),
                       y + 105 - 78 * float(r["total_saving_pct"]) / bound) for r in pair]
            coords = " ".join(f"{a},{b}" for a, b in points)
            dash = ' stroke-dasharray="6 4"' if location == "thigh" else ""
            svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2"{dash}/>')
            svg.extend(f'<circle cx="{a}" cy="{b}" r="3" fill="{color}"/>' for a, b in points)
    svg.append("</g></svg>")
    path.with_suffix(".svg").write_text("\n".join(svg), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
